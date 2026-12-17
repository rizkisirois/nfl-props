"""FanDuel player-prop lines from The Odds API (free tier: 500 credits a month).

Works without a key: it then leaves state/odds.json alone and the app uses estimated lines
plus anything typed in by hand.

Each game costs (number of markets) credits per fetch. To stay inside the free allowance, a game is
fetched only once it is within ODDS_WINDOW_HOURS of kickoff, and again only after ODDS_REFRESH_HOURS.
Defaults (10 h window, fetch once, 6 markets) use about 100 credits a week.

Usage: python -m pipeline.odds --data data/raw --state state/odds.json [--game GAME_ID] [--force]
Env:   ODDS_API_KEY (required to fetch), ODDS_WINDOW_HOURS, ODDS_REFRESH_HOURS, ODDS_MARKETS, ODDS_RESERVE
"""
import argparse
import datetime as dt
import json
import os
import sys

import pandas as pd
import requests

API = 'https://api.the-odds-api.com/v4/sports/americanfootball_nfl'
MARKETS = {'player_pass_yds': 'passing_yards', 'player_rush_yds': 'rushing_yards', 'player_reception_yds': 'receiving_yards',
           'player_receptions': 'receptions', 'player_anytime_td': 'anytime', 'player_1st_td': 'first'}
TEAMS = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR',
         'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN',
         'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
         'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA',
         'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ',
         'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA',
         'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}


def now():
    return dt.datetime.now(dt.timezone.utc)


def load_state(path):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {'games': {}}


def game_id_for(ev, games):
    h, a = TEAMS.get(ev['home_team']), TEAMS.get(ev['away_team'])
    g = games[(games.home_team == h) & (games.away_team == a) & games.home_score.isna()]
    return g.sort_values('gameday').game_id.iloc[0] if len(g) else None


def parse(event):
    props, td = {}, {}
    for bk in event.get('bookmakers', []):
        if bk['key'] != 'fanduel':
            continue
        for m in bk.get('markets', []):
            kind = MARKETS.get(m['key'])
            for o in m.get('outcomes', []):
                player = o.get('description') or o.get('name')
                if kind in ('anytime', 'first'):
                    if o.get('name') not in ('No', 'Under'):
                        td.setdefault(player, {'player': player})[kind] = o.get('price')
                    continue
                if o.get('point') is None:
                    continue
                p = props.setdefault((player, kind), {'player': player, 'stat': kind, 'line': o['point']})
                side = o.get('name', '').lower()
                if side in ('over', 'under'):
                    # FanDuel can list alternate points; keep the main line (the one with both sides closest to even)
                    if o['point'] != p['line']:
                        continue
                    p[side] = o.get('price')
    return list(props.values()), list(td.values())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--state', default='state/odds.json')
    ap.add_argument('--game', help='fetch this game_id now (ignores the time window)')
    ap.add_argument('--force', action='store_true', help='refetch games inside the window even if fetched recently')
    a = ap.parse_args(argv)
    key = os.environ.get('ODDS_API_KEY', '').strip()
    state = load_state(a.state)
    if not key:
        print('No ODDS_API_KEY set: skipping odds (the app uses estimated lines and hand-entered odds).')
        if state.get('enabled'):
            state['enabled'] = False
            save(a.state, state)
        return
    window = float(os.environ.get('ODDS_WINDOW_HOURS', 10))
    refresh = float(os.environ.get('ODDS_REFRESH_HOURS', 48))
    markets = os.environ.get('ODDS_MARKETS', ','.join(MARKETS)).split(',')
    reserve = int(os.environ.get('ODDS_RESERVE', 25))
    games = pd.read_csv(os.path.join(a.data, 'games.csv'))
    games = games[games.season == games.season.max()]

    r = requests.get(f'{API}/events', params={'apiKey': key}, timeout=30)  # free: does not use credits
    r.raise_for_status()
    events = sorted(r.json(), key=lambda e: e['commence_time'])
    remaining = state.get('remaining')
    state['enabled'] = True
    changed = False
    for ev in events:
        gid = game_id_for(ev, games)
        if not gid:
            continue
        start = dt.datetime.fromisoformat(ev['commence_time'].replace('Z', '+00:00'))
        hours = (start - now()).total_seconds() / 3600
        prev = state['games'].get(gid, {})
        last = dt.datetime.fromisoformat(prev['fetched']) if prev.get('fetched') else None
        if a.game:
            if gid != a.game:
                continue
        else:
            if hours < 0 or hours > window:
                continue
            if last and not a.force and (now() - last).total_seconds() / 3600 < refresh:
                continue
        if remaining is not None and int(remaining) < reserve + len(markets):
            print(f'Stopping: only {remaining} credits left (reserve {reserve}).')
            break
        rr = requests.get(f"{API}/events/{ev['id']}/odds", timeout=30,
                          params={'apiKey': key, 'bookmakers': 'fanduel', 'markets': ','.join(markets), 'oddsFormat': 'american'})
        if rr.status_code != 200:
            print(f'{gid}: HTTP {rr.status_code} {rr.text[:200]}', file=sys.stderr)
            continue
        remaining = rr.headers.get('x-requests-remaining', remaining)
        props, td = parse(rr.json())
        state['games'][gid] = {'fetched': now().isoformat(timespec='minutes'), 'event_id': ev['id'], 'props': props, 'td': td}
        changed = True
        print(f'{gid}: {len(props)} lines, {len(td)} TD prices; credits left {remaining}')
    # forget games that have been played
    played = set(games[games.home_score.notna()].game_id)
    for gid in [g for g in state['games'] if g in played]:
        del state['games'][gid]
        changed = True
    state['remaining'] = int(remaining) if remaining is not None else None
    if changed:
        state['updated'] = now().isoformat(timespec='minutes')
    save(a.state, state)


def save(path, state):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w') as f:
        json.dump(state, f, indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
