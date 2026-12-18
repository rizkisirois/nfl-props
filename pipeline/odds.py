"""FanDuel player-prop lines from The Odds API (free tier: 500 credits a month, reset on the 1st).

Works without a key: it then leaves state/odds.json alone and the app uses estimated lines
plus anything typed in by hand.

A fetch costs one credit for each market FanDuel actually returns; a fetch that comes back empty is free.
Each game goes through up to three steps, paced so the month's credits last until the 1st:

1. Opening lines (lines + Anytime TD, about 5 credits): checked every run from OPEN_HOURS (96 h) before kickoff,
   asking only for markets not bought yet. Checks that find nothing new are free, so real lines show up within
   ~3 h of FanDuel posting them, and a game whose props are posted bit by bit still costs about 5 credits in all.
2. Daily refresh (lines only, about 4 credits): once every 24 h, only while there are spare credits for it.
3. Final refresh (lines only, about 4 credits): in the last FINAL_HOURS (4.5 h) before kickoff, so the app (and the
   picks frozen for the look-back) use the closing lines. If credits run short, finals are spread evenly over
   the remaining games instead of being skipped for whole days.

Usage: python -m pipeline.odds --data data/raw --state state/odds.json [--game GAME_ID] [--force]
Env:   ODDS_API_KEY (required to fetch), ODDS_OPEN_HOURS, ODDS_FINAL_HOURS, ODDS_RESERVE
"""
import argparse
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

import pandas as pd
import requests

API = 'https://api.the-odds-api.com/v4/sports/americanfootball_nfl'
MARKETS = {'player_pass_yds': 'passing_yards', 'player_rush_yds': 'rushing_yards', 'player_reception_yds': 'receiving_yards',
           'player_receptions': 'receptions', 'player_anytime_td': 'anytime', 'player_1st_td': 'first'}
LINE_MARKETS = ['player_pass_yds', 'player_rush_yds', 'player_reception_yds', 'player_receptions']
OPEN_MARKETS = LINE_MARKETS + ['player_anytime_td']   # First TD odds are not shown in the app, so not bought
OPEN_COST, REFRESH_COST = len(OPEN_MARKETS), len(LINE_MARKETS)
PLAN = 500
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




def next_reset(t):
    """The Odds API resets credits on the 1st of each month."""
    return dt.datetime(t.year + (t.month == 12), t.month % 12 + 1, 1, tzinfo=dt.timezone.utc)


def kickoffs(games):
    """game_id -> kickoff (UTC) for unplayed games. nflverse times are US Eastern."""
    et = ZoneInfo('America/New_York')
    out = {}
    for g in games[games.home_score.isna()].itertuples():
        try:
            t = dt.datetime.strptime(f'{g.gameday} {g.gametime}', '%Y-%m-%d %H:%M').replace(tzinfo=et)
        except (TypeError, ValueError):
            continue
        out[g.game_id] = t.astimezone(dt.timezone.utc)
    return out


def plan(gid, hours, prev, state, remaining, upcoming, t, open_hours=96, final_hours=4.5, reserve=25):
    """What to fetch for one game on this run: 'open', 'refresh', 'final' or None.

    upcoming: game_id -> kickoff (UTC) of every unplayed game. Only games before the next credit reset share
    this month's credits. remaining=None means unknown (first run of a month): assume a full plan."""
    if hours < 0 or hours > open_hours:
        return None
    games = state.get('games', {})
    reset = next_reset(t)
    month = [g for g, k in upcoming.items() if t <= k < reset or g == gid]
    opens_left = sum(1 for g in month if not games.get(g, {}).get('opened'))
    finals_left = sum(1 for g in month if not games.get(g, {}).get('final_done'))
    spare = (PLAN if remaining is None else int(remaining)) - reserve
    if not prev.get('opened'):
        # asks only for the markets not bought yet, so looking again is free until FanDuel posts more
        return 'open' if spare >= OPEN_COST else None
    after_opens = spare - OPEN_COST * opens_left
    if hours <= final_hours:
        if prev.get('final_done'):
            return None
        # Share what is left after every game's opening lines evenly among the remaining finals.
        share = after_opens / (REFRESH_COST * max(finals_left, 1))
        credit = state.get('final_credit', 0.0) + max(0.0, min(share, 1.0))
        prev['final_done'] = True  # decided once per game, done or skipped
        if share >= 1 or credit >= 1:
            state['final_credit'] = round(credit - 1 if share < 1 else credit, 3)
            return 'final' if spare >= REFRESH_COST else None
        state['final_credit'] = round(credit, 3)
        return None
    last = dt.datetime.fromisoformat(prev['fetched']) if prev.get('fetched') else None
    if last and (t - last).total_seconds() >= 24 * 3600:
        # Daily refreshes only from credits left after all opening lines and finals, enough for each game this month.
        surplus = after_opens - REFRESH_COST * finals_left
        if surplus >= REFRESH_COST * len(month):
            return 'refresh'
    return None


def merge(prev, props, td):
    """New lines replace old ones; a line FanDuel took down (e.g. injury news) keeps its last value."""
    old = {(p['player'], p['stat']): p for p in prev.get('props', [])}
    old.update({(p['player'], p['stat']): p for p in props})
    tds = {x['player']: x for x in prev.get('td', [])}
    tds.update({x['player']: x for x in td})
    return list(old.values()), list(tds.values())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--state', default='state/odds.json')
    ap.add_argument('--game', help='fetch this game_id now (ignores the schedule)')
    ap.add_argument('--force', action='store_true', help='refresh every game within the opening window now')
    a = ap.parse_args(argv)
    key = os.environ.get('ODDS_API_KEY', '').strip()
    state = load_state(a.state)
    if not key:
        print('No ODDS_API_KEY set: skipping odds (the app uses estimated lines and hand-entered odds).')
        if state.get('enabled'):
            state['enabled'] = False
            save(a.state, state)
        return
    open_hours = float(os.environ.get('ODDS_OPEN_HOURS', 96))
    final_hours = float(os.environ.get('ODDS_FINAL_HOURS', 4.5))
    reserve = int(os.environ.get('ODDS_RESERVE', 25))
    games = pd.read_csv(os.path.join(a.data, 'games.csv'))
    games = games[games.season == games.season.max()]
    upcoming = kickoffs(games)
    t = now()

    r = requests.get(f'{API}/events', params={'apiKey': key}, timeout=30)  # free: does not use credits
    r.raise_for_status()
    events = sorted(r.json(), key=lambda e: e['commence_time'])
    remaining = r.headers.get('x-requests-remaining')
    if remaining is None and state.get('remaining_month') == t.strftime('%Y-%m'):
        remaining = state.get('remaining')  # otherwise a new month started: credits were reset
    state['enabled'] = True
    state.setdefault('games', {})
    if state.get('final_month') != t.strftime('%Y-%m'):
        state['final_credit'], state['final_month'] = 0.0, t.strftime('%Y-%m')
    changed = False
    for ev in events:
        gid = game_id_for(ev, games)
        if not gid:
            continue
        start = dt.datetime.fromisoformat(ev['commence_time'].replace('Z', '+00:00'))
        upcoming[gid] = start
        hours = (start - t).total_seconds() / 3600
        prev = state['games'].get(gid) or {}
        if a.game:
            action = 'open' if gid == a.game else None
        elif a.force and prev.get('opened') and 0 <= hours <= open_hours:
            action = 'refresh'
        else:
            action = plan(gid, hours, prev, state, remaining, upcoming, t, open_hours, final_hours, reserve)
        if not action:
            continue
        have = set(prev.get('have', []))
        markets = [m for m in OPEN_MARKETS if m not in have] if action == 'open' and not a.game else \
            OPEN_MARKETS if action == 'open' else LINE_MARKETS
        if remaining is not None and int(remaining) < reserve + len(markets) and not a.game:
            print(f'Stopping: only {remaining} credits left (reserve {reserve}).')
            break
        rr = requests.get(f"{API}/events/{ev['id']}/odds", timeout=30,
                          params={'apiKey': key, 'bookmakers': 'fanduel', 'markets': ','.join(markets), 'oddsFormat': 'american'})
        if rr.status_code != 200:
            print(f'{gid}: HTTP {rr.status_code} {rr.text[:200]}', file=sys.stderr)
            continue
        remaining = rr.headers.get('x-requests-remaining', remaining)
        cost = rr.headers.get('x-requests-last', '?')
        js = rr.json()
        props, td = parse(js)
        got = {m['key'] for b in js.get('bookmakers', []) if b['key'] == 'fanduel' for m in b.get('markets', []) if m.get('outcomes')}
        if action == 'open' and not props and not td:
            print(f'{gid}: FanDuel has not posted {"more " if have else ""}props yet (free check)')
            continue
        state['games'][gid] = prev
        prev['props'], prev['td'] = merge(prev, props, td)
        prev.update(fetched=t.isoformat(timespec='minutes'), event_id=ev['id'], fetches=prev.get('fetches', 0) + 1)
        prev['have'] = sorted(have | got)
        if action == 'open' and (set(LINE_MARKETS) <= have | got or hours <= 24 or a.game):
            prev['opened'] = True
        if action == 'final':
            prev['closing'] = True
        changed = True
        print(f'{gid} [{action}, {hours:.0f} h to kickoff]: {len(props)} lines, {len(td)} TD prices; cost {cost}, credits left {remaining}')
    # forget games that have been played
    played = set(games[games.home_score.notna()].game_id)
    for gid in [g for g in state['games'] if g in played]:
        del state['games'][gid]
        changed = True
    state['remaining'] = int(remaining) if remaining is not None else None
    state['remaining_month'] = t.strftime('%Y-%m')
    if changed:
        state['updated'] = t.isoformat(timespec='minutes')
    save(a.state, state)


def save(path, state):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w') as f:
        json.dump(state, f, indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
