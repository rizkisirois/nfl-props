"""Kickoff weather for this week's games, from the free Open-Meteo forecast (no key needed).

Runs with every scheduled update (every 3 hours). For each unplayed game that kicks off within FORECAST_DAYS,
it reads the hourly forecast at the stadium for the first three hours of the game and turns it into one of the
app's weather settings:

    rain  - heavy rain or snow: 0.15 in or more of rain over the game window, or 0.4 in or more of snow
    wind  - average wind 15 mph or more, or gusts 30 mph or more
    cold  - 25 F or colder at kickoff
    dome  - indoor stadium, or a retractable roof listed as closed
    clear - none of the above

If more than one applies, the one with the biggest effect on props wins (rain, then wind, then cold).
Anything in config/overrides.json "weather" still wins over the forecast.

The forecast is kept in state/weather.json; when a fetch fails the game keeps its last good forecast.
Games drop out of the file a few hours after kickoff (the look-back uses nflverse's recorded weather instead).

Usage: python -m pipeline.weather --data data/raw --state state/weather.json
"""
import argparse
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

import pandas as pd
import requests

API = 'https://api.open-meteo.com/v1/forecast'
ET = ZoneInfo('America/New_York')
FORECAST_DAYS = 7          # forecasts further out are too rough to act on
GAME_HOURS = 3             # hours of the game window that are averaged
RAIN_IN, SNOW_IN = 0.15, 0.4
WIND_MPH, GUST_MPH = 15, 30
COLD_F = 25
INDOOR = {'dome', 'closed'}

# nflverse stadium_id -> (lat, lon, has a roof that can close)
STADIUMS = {
    'ATL97': (33.7554, -84.4008, True), 'BAL00': (39.2780, -76.6227, False), 'BOS00': (42.0909, -71.2643, False),
    'BUF00': (42.7738, -78.7870, False), 'BUF01': (42.7738, -78.7870, False), 'CAR00': (35.2258, -80.8528, False),
    'CHI98': (41.8623, -87.6167, False), 'CIN00': (39.0955, -84.5161, False), 'CLE00': (41.5061, -81.6995, False),
    'DAL00': (32.7473, -97.0945, True), 'DEN00': (39.7439, -105.0201, False), 'DET00': (42.3400, -83.0456, True),
    'GNB00': (44.5013, -88.0622, False), 'HOU00': (29.6847, -95.4107, True), 'IND00': (39.7601, -86.1639, True),
    'JAX00': (30.3239, -81.6373, False), 'KAN00': (39.0489, -94.4839, False), 'LAX01': (33.9535, -118.3392, True),
    'MIA00': (25.9580, -80.2389, False), 'MIN01': (44.9737, -93.2575, True), 'NAS00': (36.1665, -86.7713, False),
    'NOR00': (29.9511, -90.0812, True), 'NYC01': (40.8135, -74.0745, False), 'PHI00': (39.9008, -75.1675, False),
    'PHO00': (33.5276, -112.2626, True), 'PIT00': (40.4468, -80.0158, False), 'SEA00': (47.5952, -122.3316, False),
    'SFO01': (37.4030, -121.9700, False), 'TAM00': (27.9759, -82.5033, False), 'VEG00': (36.0909, -115.1833, True),
    'WAS00': (38.9077, -76.8645, False),
    # international and neutral sites
    'LON00': (51.5560, -0.2796, False), 'LON01': (51.4561, -0.3415, False), 'LON02': (51.6043, -0.0664, False),
    'GER00': (48.2188, 11.6247, False), 'MUN01': (48.2188, 11.6247, False), 'FRA00': (50.0686, 8.6455, False),
    'MEX00': (19.3029, -99.1505, False), 'SAO00': (-23.5453, -46.4742, False), 'MAD01': (40.4531, -3.6883, True),
    'DUB00': (53.3352, -6.2285, False), 'MEL00': (-37.8200, 144.9834, False), 'PAR00': (48.9245, 2.3602, False),
    'RIO00': (-22.9122, -43.2302, False),
}


def now():
    return dt.datetime.now(dt.timezone.utc)


def kickoff_et(gameday, gametime):
    return dt.datetime.fromisoformat(f'{gameday} {gametime}').replace(tzinfo=ET)


def classify(roof, hours):
    """roof: nflverse roof value. hours: forecast rows for the game window (dicts from the Open-Meteo hourly block).
    Returns (setting, summary dict)."""
    if not hours:
        return None, None
    temp = hours[0].get('temperature_2m')
    feels = hours[0].get('apparent_temperature')
    vals = lambda k: [h[k] for h in hours if h.get(k) is not None]
    wind = vals('wind_speed_10m')
    gust = vals('wind_gusts_10m')
    rain = sum(vals('precipitation'))
    snow = sum(vals('snowfall'))
    prob = max(vals('precipitation_probability'), default=None)
    s = dict(temp=_r(temp), feels=_r(feels), wind=_r(sum(wind) / len(wind)) if wind else None, gust=_r(max(gust)) if gust else None,
             precip=round(rain, 2), snow=round(snow, 2), chance=prob)
    if roof in INDOOR:
        return 'dome', s
    if rain >= RAIN_IN or snow >= SNOW_IN:
        return 'rain', s
    if (s['wind'] or 0) >= WIND_MPH or (s['gust'] or 0) >= GUST_MPH:
        return 'wind', s
    if temp is not None and temp <= COLD_F:
        return 'cold', s
    return 'clear', s


def _r(x):
    return None if x is None else round(float(x))


def forecast(lat, lon, day):
    """Hourly forecast (local stadium time is not needed: everything is asked for in US Eastern time to match nflverse kickoffs)."""
    end = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    r = requests.get(API, params=dict(latitude=lat, longitude=lon, start_date=day, end_date=end, timezone='America/New_York',
                                      hourly='temperature_2m,apparent_temperature,precipitation,precipitation_probability,'
                                             'snowfall,wind_speed_10m,wind_gusts_10m',
                                      temperature_unit='fahrenheit', wind_speed_unit='mph', precipitation_unit='inch'),
                     timeout=30)
    r.raise_for_status()
    h = r.json()['hourly']
    keys = [k for k in h if k != 'time']
    return {t: {k: h[k][i] for k in keys} for i, t in enumerate(h['time'])}


def game_window(hourly, ko):
    start = ko.replace(minute=0)
    return [hourly[t] for t in ((start + dt.timedelta(hours=i)).strftime('%Y-%m-%dT%H:00') for i in range(GAME_HOURS)) if t in hourly]


def upcoming(games, t=None):
    t = t or now()
    g = games[games.home_score.isna() & games.gameday.notna() & games.gametime.notna()].copy()
    g['ko'] = [kickoff_et(d, h) for d, h in zip(g.gameday, g.gametime)]
    soon = (g.ko > t - dt.timedelta(hours=4)) & (g.ko < t + dt.timedelta(days=FORECAST_DAYS))
    return g[soon]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--state', default='state/weather.json')
    a = ap.parse_args(argv)
    st = json.load(open(a.state)) if os.path.exists(a.state) else {}
    old = st.get('games', {})
    games = pd.read_csv(os.path.join(a.data, 'games.csv'), low_memory=False)
    keep, ok, failed = {}, 0, 0
    for g in upcoming(games).itertuples():
        roof = g.roof if isinstance(g.roof, str) else None
        loc = STADIUMS.get(g.stadium_id)
        if roof is None and loc and loc[2]:
            roof = 'closed'  # unknown roof on a stadium that can close: assume it is shut
        if loc is None:
            print('weather: no location for', g.game_id, g.stadium_id, g.stadium, file=sys.stderr)
            if roof in INDOOR:
                keep[g.game_id] = dict(setting='dome', roof=roof, fetched=now().isoformat(timespec='minutes'))
            continue
        try:
            hourly = forecast(loc[0], loc[1], g.gameday)
            setting, s = classify(roof, game_window(hourly, g.ko))
        except (requests.RequestException, KeyError, ValueError) as e:
            print('weather: fetch failed for', g.game_id, e, file=sys.stderr)
            failed += 1
            if g.game_id in old:
                keep[g.game_id] = old[g.game_id]
            continue
        if setting is None:
            continue
        keep[g.game_id] = dict(setting=setting, roof=roof, fetched=now().isoformat(timespec='minutes'), **s)
        ok += 1
        print('weather', g.game_id, setting, s)
    if ok or not old:
        st['updated'] = now().isoformat(timespec='minutes')
    st['games'] = keep
    os.makedirs(os.path.dirname(a.state) or '.', exist_ok=True)
    with open(a.state, 'w') as f:
        json.dump(st, f, indent=1, sort_keys=True)
    print(f'weather: {ok} games updated, {failed} failed')


if __name__ == '__main__':
    main()
