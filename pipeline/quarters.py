"""Play-by-play derived tables: quarter splits, inside-10 usage, team defense counting stats.

Ported from q1td.py, generalised to all four quarters.
"""
import os

import pandas as pd

QS = [1, 2, 3, 4]
QSTATS = ['pass_yds', 'rush_yds', 'rec_yds', 'rec']
COLS = ['game_id', 'season', 'week', 'season_type', 'qtr', 'posteam', 'defteam', 'passer_player_id', 'rusher_player_id',
        'receiver_player_id', 'passing_yards', 'rushing_yards', 'receiving_yards', 'complete_pass', 'yardline_100',
        'rush_attempt', 'pass_attempt', 'touchdown', 'td_team', 'two_point_attempt', 'sack', 'interception', 'fumble_lost',
        'return_touchdown']


def load_pbp(dl, seasons):
    P = []
    for yr in seasons:
        f = os.path.join(dl, f'play_by_play_{yr}.csv.gz')
        if not os.path.exists(f):
            continue
        p = pd.read_csv(f, usecols=lambda c: c in COLS, low_memory=False)
        P.append(p[p.season_type == 'REG'])
    return pd.concat(P) if P else None


def quarter_splits(P, D):
    """One row per player-game (every game in the stats file) with Q1..Q4 values of each stat; 0 when no plays."""
    q = P[P.qtr.isin(QS) & (P.two_point_attempt != 1)]
    parts = []
    specs = [('passer_player_id', 'passing_yards', 'pass_yds', None), ('rusher_player_id', 'rushing_yards', 'rush_yds', None),
             ('receiver_player_id', 'receiving_yards', 'rec_yds', None), ('receiver_player_id', 'complete_pass', 'rec', None)]
    for pidcol, src, name, _ in specs:
        s = q[q[pidcol].notna()].groupby(['game_id', pidcol, 'qtr'])[src].sum().unstack('qtr').reindex(columns=QS).fillna(0)
        s.columns = [f'{name}_q{c}' for c in QS]
        s.index.names = ['game_id', 'player_id']
        parts.append(s)
    W = pd.concat(parts, axis=1).fillna(0).reset_index()
    G = D[['player_id', 'game_id', 'season', 'week', 'team', 'opponent_team', 'position', 'player']].merge(W, on=['player_id', 'game_id'], how='left')
    return G.fillna({c: 0 for c in W.columns if c not in ('game_id', 'player_id')}).sort_values(['player_id', 'season', 'week'])


def inside10(P, season):
    p = P[(P.season == season) & (P.yardline_100 <= 10)]
    car = p[p.rush_attempt == 1].groupby('rusher_player_id').size()
    tgt = p[p.pass_attempt == 1].groupby('receiver_player_id').size()
    return dict(car=car.to_dict(), tgt=tgt.to_dict())


def team_defense(P, season):
    """Per-defense per-game sacks, INTs, takeaways and defensive/return TDs, plus points-ish context."""
    p = P[P.season == season]
    g = p.groupby(['defteam', 'game_id', 'week']).agg(sacks=('sack', 'sum'), ints=('interception', 'sum'), fum=('fumble_lost', 'sum')).reset_index()
    rt = p[(p.return_touchdown == 1)]
    rt = rt[rt.td_team == rt.defteam].groupby(['defteam', 'game_id']).size().rename('def_td').reset_index()
    g = g.merge(rt, on=['defteam', 'game_id'], how='left').fillna({'def_td': 0})
    g['takeaways'] = g.ints + g.fum
    return g.rename(columns={'defteam': 'defense'})
