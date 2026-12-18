"""Look-back: grade what the app proposed in past weeks against what actually happened, explain why, and learn.

For every finished week of the season the models are rebuilt as they stood before that week (no peeking at
later games), the app's picks are recorded exactly as the game page would have shown them, and each pick is
graded against the box score. Three kinds of picks are graded:

- replay: what the app would have proposed (lines are the app's estimates for weeks before FanDuel lines were saved)
- saved: the picks frozen before kickoff with the real FanDuel lines (state/picks, from Week 15 of 2026 on)
- cards: R's hand-built game cards (state/cards)

Usage: python -m pipeline.lookback --data data/raw --out _site/data [--picks state/picks] [--cards state/cards]
"""
import argparse
import glob
import json
import math
import os
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from . import learn as L
from .build import Builder, write
from .engine import Engine, norm_name
from .quarters import load_pbp
from .score import proposals, score, tier

FIRST_WEEK = 4  # earlier weeks have too few games this season for the models
USE = {'passing_yards': ('attempts', 'pass attempts', 'yards per attempt'),
       'rushing_yards': ('carries', 'carries', 'yards per carry'),
       'receiving_yards': ('targets', 'targets', 'yards per target'),
       'receptions': ('targets', 'targets', 'catch rate')}
STAT_NAME = {'passing_yards': 'Passing yards', 'rushing_yards': 'Rushing yards', 'receiving_yards': 'Receiving yards', 'receptions': 'Receptions'}
BUCKETS = [(0.5, 0.55), (0.55, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.75), (0.75, 0.8), (0.8, 1.01)]
TD_BUCKETS = [(0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 1.01)]

REASON_TEXT = {
    'dnp': 'Did not play',
    'snaps': 'Limited snaps (injury, benching or blowout rest)',
    'near': 'Near miss / close call',
    'volume': 'Usage changed (targets, carries or attempts)',
    'efficiency': 'Efficiency changed (yards per touch or catch rate)',
    'script': 'Game script (blowout changed the game plan)',
    'variance': 'Normal game-to-game swing (no single clear cause)',
}


# ---------------------------------------------------------------- replay one week
def replay_week(data, pbp, week, only=None):
    """only: game ids to replay (the finished ones); None replays every game of the week."""
    B = Builder(data, None, through_week=week - 1, pbp=pbp)
    if B.week != week:
        return None
    out = dict(props=[], streaks=[], td=[])
    for gid in B.week_games.sort_values(['gameday', 'gametime', 'game_id']).game_id.unique():
        if only is not None and gid not in only:
            continue
        g = B.game(gid)
        rows = [dict(x, w=week, gid=gid) for x in proposals(g, learn=False)]
        out['props'] += rows
        for st in g['streaks']:
            m = g['models'][st['key']]
            s = score(m, 'Over', st['line'], learn=False)
            out['streaks'].append(dict(w=week, gid=gid, pid=m['pid'], player=m['player'], team=m['team'], stat=m['stat'], alt=st['alt'],
                                       line=st['line'], streak=st['streak'], p=round(s['final'], 4)))
        for i, t in enumerate(g['td']):
            out['td'].append(dict(w=week, gid=gid, pid=t['pid'], player=t['player'], team=t['team'], pos=t['pos'], p=t['p_any'], rank=i + 1))
    return out


# ---------------------------------------------------------------- actual results
class Actuals:
    def __init__(self, E):
        self.E = E
        D = E.D[E.D.season == E.CUR]
        self.by = {(x.player_id, int(x.week)): x for x in D.itertuples()}
        self.hist = {pid: h.sort_values('week') for pid, h in D.groupby('player_id')}
        self.names = defaultdict(list)
        for x in D[['player_id', 'player', 'team']].drop_duplicates().itertuples():
            self.names[norm_name(x.player)].append((x.player_id, x.team))
        G = E.games[E.games.season == E.CUR]
        # a game counts as finished once it has a final score AND nflverse has posted its box scores (usually the
        # morning after); games still to play, or played but not yet in the stats, are left out of the look-back
        posted = set(D.game_id.dropna())
        self.done = {g.game_id for g in G.itertuples() if pd.notna(g.home_score) and g.game_id in posted}
        self.week_games = {int(w): (int(x.game_id.isin(self.done).sum()), len(x)) for w, x in G.groupby('week')}
        self.gid_of = {}
        for g in G.itertuples():
            self.gid_of[(int(g.week), g.home_team)] = self.gid_of[(int(g.week), g.away_team)] = g.game_id
        self.margin, self.wx = {}, {}
        for g in G.itertuples():
            if pd.isna(g.home_score):
                continue
            self.margin[(g.game_id, g.home_team)] = g.home_score - g.away_score
            self.margin[(g.game_id, g.away_team)] = g.away_score - g.home_score
            self.wx[g.game_id] = (g.roof, g.temp, g.wind)
        self.played_weeks = sorted({int(w) for w in G[G.game_id.isin(self.done)].week})
        # players who were on the field but have no stats row (0 catches, 0 carries) still count as played
        sn = pd.read_csv(os.path.join(E.dl, f'snap_counts_{E.CUR}.csv'), low_memory=False)
        sn = sn[(sn.game_type == 'REG') & (sn.offense_snaps > 0)]
        self.snaps = {(norm_name(x.player), x.team, int(x.week)): float(x.offense_pct) for x in sn.itertuples()}
        self.pid_name = {pid: (h.player.iloc[-1], h.team.iloc[-1]) for pid, h in self.hist.items()}

    def row(self, pid, week, team=None):
        """Box-score row of a player-week; a zero row when he played snaps but recorded no stats; None if he did not play."""
        x = self.by.get((pid, week))
        if x is not None or pid not in self.pid_name:
            return x
        name, last_team = self.pid_name[pid]
        sp = self.snaps.get((norm_name(name), team or last_team, week))
        if sp is None:
            return None
        return Zero(sp)

    def find(self, name, team):
        c = self.names.get(norm_name(name), [])
        for pid, t in c:
            if t == team:
                return pid
        return c[0][0] if len(c) == 1 else None

    def value(self, pid, week, stat, team=None):
        x = self.row(pid, week, team)
        return None if x is None else float(getattr(x, stat))

    def why(self, r):
        """Reasons a pick hit or missed, from the box score vs his usual game. Returns (primary code, [sentences])."""
        x = self.row(r['pid'], r['w'], r.get('team'))
        if x is None:
            return 'dnp', ['Did not play (inactive or injured): bet voided at most books']
        stat, side, line = r['stat'], r['side'], r['line']
        val = float(getattr(x, stat))
        hit = r['res'] == 'hit'
        h = self.hist.get(r['pid'])
        prev = h[h.week < r['w']] if h is not None else None
        notes, codes = [], []
        sign = 1 if side == 'Over' else -1
        # snaps
        if prev is not None and prev.snap_pct.notna().sum() >= 2 and pd.notna(x.snap_pct):
            us = prev.snap_pct.dropna().tail(6).mean()
            if us >= 0.35 and x.snap_pct <= 0.65 * us:
                notes.append(f'Played only {x.snap_pct:.0%} of snaps (usually {us:.0%})')
                codes.append('snaps')
        # usage and efficiency
        ucol, uname, ename = USE[stat]
        if prev is not None and len(prev):
            u0 = prev[ucol].tail(6).mean()
            u1 = float(getattr(x, ucol))
            if u0 >= 1:
                ratio = u1 / u0
                if ratio <= 0.75 or ratio >= 1.33:
                    notes.append(f"{'Fewer' if ratio < 1 else 'More'} {uname}: {u1:.0f} vs {u0:.1f} usual")
                    if (ratio - 1) * sign < 0 and not hit or (ratio - 1) * sign > 0 and hit:
                        codes.append('volume')
                e0 = _eff(prev, stat)
                e1 = _eff1(x, stat)
                if e0 and e1 is not None and u1 >= 1:
                    er = e1 / e0 if e0 else 1
                    if er <= 0.7 or er >= 1.4:
                        fmt = (lambda v: f'{v:.0%}') if stat == 'receptions' else (lambda v: f'{v:.1f}')
                        notes.append(f"{'Lower' if er < 1 else 'Higher'} {ename}: {fmt(e1)} vs {fmt(e0)} usual")
                        if (er - 1) * sign < 0 and not hit or (er - 1) * sign > 0 and hit:
                            codes.append('efficiency')
        # game script
        mg = self.margin.get((r.get('gid'), r['team']))
        if mg is not None and abs(mg) >= 17:
            notes.append(f"Blowout: team {'won' if mg > 0 else 'lost'} by {abs(mg):.0f}")
            codes.append('script')
        # weather
        wx = self.wx.get(r.get('gid'))
        if wx and wx[0] in ('outdoors', 'open'):
            if pd.notna(wx[2]) and wx[2] >= 15:
                notes.append(f'Windy: {wx[2]:.0f} mph')
            if pd.notna(wx[1]) and wx[1] <= 32:
                notes.append(f'Cold: {wx[1]:.0f}°F')
        # how close
        gap = abs(val - line)
        close = gap <= (1 if stat == 'receptions' else max(3, 0.1 * line))
        if close:
            notes.insert(0, f"{'Cleared' if hit else 'Missed'} by {gap:g}")
        if not hit:
            order = ['snaps', 'volume', 'efficiency', 'script']
            primary = 'near' if close else next((c for c in order if c in codes), 'variance')
        else:
            primary = next((c for c in ['volume', 'efficiency', 'script'] if c in codes), 'near' if close else 'variance')
        return primary, notes[:4]


class Zero:
    """Stand-in box score for a player who was on the field but recorded nothing."""
    def __init__(self, snap_pct):
        self.snap_pct = snap_pct

    def __getattr__(self, k):
        return 0.0


def _eff(prev, stat):
    p = prev.tail(6)
    if stat == 'receptions':
        t = p.targets.sum()
        return p.receptions.sum() / t if t else None
    ucol = USE[stat][0]
    u = p[ucol].sum()
    return p[stat].sum() / u if u else None


def _eff1(x, stat):
    if stat == 'receptions':
        return x.receptions / x.targets if x.targets else None
    u = getattr(x, USE[stat][0])
    return getattr(x, stat) / u if u else None


def grade(r, A):
    v = A.value(r['pid'], r['w'], r['stat'], r.get('team'))
    r['actual'] = None if v is None else (int(v) if float(v).is_integer() else round(v, 1))
    if v is None:
        r['res'] = 'void'
    elif v == r['line']:
        r['res'] = 'push'
    else:
        r['res'] = 'hit' if (v > r['line']) == (r['side'] == 'Over') else 'miss'
    code, notes = A.why(r)
    r['why'], r['notes'] = code, notes
    return r


# ---------------------------------------------------------------- summaries
def rate(rows):
    g = [x for x in rows if x['res'] in ('hit', 'miss')]
    n = len(g)
    h = sum(1 for x in g if x['res'] == 'hit')
    exp = sum(x['p'] for x in g) / n if n and all(x.get('p') is not None for x in g) else None
    var = sum(x['p'] * (1 - x['p']) for x in g) if exp is not None else 0
    return dict(n=n, hits=h, rate=round(h / n, 4) if n else None, exp=round(exp, 4) if exp is not None else None,
                z=round((h - exp * n) / math.sqrt(var), 2) if var else None,
                void=sum(1 for x in rows if x['res'] == 'void'))


def side_seg(x):
    """Plain-English situations a picked side belongs to (for the 'what worked' table)."""
    s, sit, side = x['stat'], x.get('sit') or {}, x['side']
    pl = f'{side}s'
    out = [f'{STAT_NAME[s]} {pl}', f'All {pl}']
    if sit.get('tough_d'):
        out.append(f'{pl} vs a top-10 defense')
    if sit.get('soft_d'):
        out.append(f'{pl} vs a bottom-10 defense')
    if sit.get('fav'):
        out.append(f'{pl} when his team is favoured by 3+')
    if sit.get('dog'):
        out.append(f'{pl} when his team is an underdog by 3+')
    if sit.get('hi_total'):
        out.append(f'{pl} in high-total games (47+)')
    if sit.get('lo_total'):
        out.append(f'{pl} in low-total games (40 or less)')
    out.append(f"{pl} {'at home' if sit.get('home') else 'on the road'}")
    if sit.get('backup_qb'):
        out.append(f'{pl} with a backup QB')
    if sit.get('questionable'):
        out.append(f'{pl} on questionable players')
    if sit.get('short_sample'):
        out.append(f'{pl} with 5 or fewer games of data')
    if sit.get('line_high'):
        out.append(f'{pl} when the line is above his average')
    if (x['dash'] - 0.5) * (x['sos'] - 0.5) < 0:
        out.append('Picks where the two models disagree')
    if x['h26'] / max(x['n26'], 1) >= 0.7:
        out.append('Picks that hit 70%+ of games this season')
    out.append(f"{x['role'] or x['pos']} {pl}")
    return out


def lessons(rows, min_n=40):
    seg = defaultdict(list)
    for x in rows:
        for s in side_seg(x):
            seg[s].append(x)
    table = []
    for name, rs in seg.items():
        st = rate(rs)
        if st['n'] < min_n or st['exp'] is None:
            continue
        table.append(dict(name=name, **st, diff=round(st['rate'] - st['exp'], 4)))
    table.sort(key=lambda t: -abs(t['z'] or 0))
    out = []
    for t in table:
        if abs(t['diff']) < 0.05 or abs(t['z'] or 0) < 2:
            continue
        better = t['diff'] > 0
        out.append(dict(name=t['name'], n=t['n'], hits=t['hits'], rate=t['rate'], exp=t['exp'], diff=t['diff'],
                        text=f"{t['name']}: the app gave them {t['exp']:.0%} on average and they hit {t['rate']:.0%} "
                             f"({t['hits']} of {t['n']}). {'Stronger than the app thought.' if better else 'Weaker than the app thought: be pickier here.'}"))
    return out[:12], table


def calibration(rows, buckets=BUCKETS, key='p'):
    out = []
    for lo, hi in buckets:
        g = [x for x in rows if lo <= x[key] < hi and x['res'] in ('hit', 'miss')]
        if not g:
            continue
        out.append(dict(lo=lo, hi=min(hi, 1.0), n=len(g), exp=round(sum(x[key] for x in g) / len(g), 4),
                        rate=round(sum(1 for x in g if x['res'] == 'hit') / len(g), 4)))
    return out


def reasons(rows):
    out = {}
    for res in ('miss', 'hit'):
        g = [x for x in rows if x['res'] == res]
        c = Counter(x['why'] for x in g)
        out[res] = [dict(code=k, label=REASON_TEXT[k], n=v, share=round(v / len(g), 4)) for k, v in c.most_common()] if g else []
    return out


def summarize(rows):
    top = [x for x in rows if x.get('top')]
    by_stat = {}
    for s in STAT_NAME:
        by_stat[s] = {side: rate([x for x in rows if x['stat'] == s and x['side'] == side]) for side in ('Over', 'Under')}
        by_stat[s]['top'] = rate([x for x in top if x['stat'] == s])
        by_stat[s]['all'] = rate([x for x in rows if x['stat'] == s])
    by_tier = {t: rate([x for x in rows if tier(x['p']) == t]) for t in ('High', 'Medium', 'Low')}
    by_tier_top = {t: rate([x for x in top if tier(x['p']) == t]) for t in ('High', 'Medium', 'Low')}
    weeks = sorted({x['w'] for x in rows})
    by_week = [dict(w=w, top=rate([x for x in top if x['w'] == w]), all=rate([x for x in rows if x['w'] == w]),
                    high=rate([x for x in rows if x['w'] == w and tier(x['p']) == 'High'])) for w in weeks]
    top5 = [x for x in top if x['top'] <= 5]
    return dict(all=rate(rows), top=rate(top), top5=rate(top5), by_stat=by_stat, by_tier=by_tier, by_tier_top=by_tier_top,
                by_week=by_week, calib=calibration(rows), calib_top=calibration(top), reasons=reasons(rows), reasons_top=reasons(top))


# ---------------------------------------------------------------- learning
def learning(rows):
    """Walk-forward test of the correction, then a final fit on every graded week."""
    ex = [x for x in rows if x['res'] in ('hit', 'miss')]
    weeks = sorted({x['w'] for x in ex})
    tr = lambda rs: [(x['p_over'], x['sit'], int((x['res'] == 'hit') == (x['side'] == 'Over'))) for x in rs]
    raw_b = lrn_b = 0.0
    raw_pick = lrn_pick = 0
    n = 0
    per_week = []
    for w in weeks:
        train = [x for x in ex if x['w'] < w]
        test = [x for x in ex if x['w'] == w]
        if len(train) < 400 or not test:
            continue
        beta = L.fit(tr(train))
        rb = lb = 0.0
        rp = lp = 0
        for x in test:
            y = int((x['res'] == 'hit') == (x['side'] == 'Over'))
            p = x['p_over']
            q = p + L.adjust(p, x['sit'], beta)
            rb += (p - y) ** 2
            lb += (q - y) ** 2
            rp += int((p >= 0.5) == bool(y))
            lp += int((q >= 0.5) == bool(y))
        per_week.append(dict(w=w, n=len(test), brier_raw=round(rb / len(test), 4), brier_learned=round(lb / len(test), 4),
                             pick_raw=round(rp / len(test), 4), pick_learned=round(lp / len(test), 4)))
        raw_b += rb
        lrn_b += lb
        raw_pick += rp
        lrn_pick += lp
        n += len(test)
    beta = L.fit(tr(ex))
    res = dict(n_train=len(ex), n_test=n, weeks_tested=[p['w'] for p in per_week], per_week=per_week,
               beta=[round(float(b), 5) for b in beta], effects=L.describe(beta), slope=round(float(beta[0]), 4), cap=L.CAP)
    if n:
        res.update(brier_raw=round(raw_b / n, 4), brier_learned=round(lrn_b / n, 4),
                   pick_raw=round(raw_pick / n, 4), pick_learned=round(lrn_pick / n, 4))
    res['active'] = bool(n >= 300 and res['brier_learned'] < res['brier_raw'])
    return res


# ---------------------------------------------------------------- saved picks and cards
def load_saved(picks_dir, season, A):
    rows = []
    for f in sorted(glob.glob(os.path.join(picks_dir or '', str(season), '*.json'))):
        g = json.load(open(f))
        if g.get('game_id') not in A.done:
            continue
        for x in g.get('props', []):
            rows.append(dict(x, w=g['week'], gid=g['game_id'], kind='saved', saved_at=g.get('saved')))
    return rows


def load_cards(cards_dir, season, A):
    rows = []
    for f in sorted(glob.glob(os.path.join(cards_dir or '', f'{season}*.json'))):
        for x in json.load(open(f)):
            gid = A.gid_of.get((x['w'], x['team']))
            if gid not in A.done:
                continue
            pid = A.find(x['player'], x['team'])
            if pid is None:
                continue
            rows.append(dict(x, pid=pid, gid=gid, kind='card'))
    return rows


def td_summary(td, A):
    for t in td:
        x = A.row(t['pid'], t['w'], t['team'])
        t['res'] = 'void' if x is None else ('hit' if x.rush_rec_tds > 0 else 'miss')
        t['actual'] = None if x is None else int(x.rush_rec_tds)
    top3 = [t for t in td if t['rank'] <= 3]
    return dict(all=rate(td), top3=rate(top3), calib=calibration(td, TD_BUCKETS))


def streak_summary(st, A):
    for s in st:
        v = A.value(s['pid'], s['w'], s['stat'], s['team'])
        s['actual'] = None if v is None else int(v)
        s['res'] = 'void' if v is None else ('hit' if v >= s['alt'] else 'miss')
    by_len = []
    for lo, hi, lab in [(3, 4, '3 games'), (4, 5, '4 games'), (5, 7, '5-6 games'), (7, 99, '7+ games')]:
        by_len.append(dict(label=lab, **rate([s for s in st if lo <= s['streak'] < hi])))
    by_grade = []
    for lo, hi, lab in [(0.8, 2, 'Strong (80%+)'), (0.7, 0.8, 'Good (70-79%)'), (0.6, 0.7, 'Fair (60-69%)'), (0, 0.6, 'Fade risk (<60%)')]:
        by_grade.append(dict(label=lab, **rate([s for s in st if lo <= s['p'] < hi])))
    return dict(all=rate(st), by_len=by_len, by_grade=by_grade)


# ---------------------------------------------------------------- main
def run(data, out, picks=None, cards=None, weeks=None):
    E = Engine(data)
    A = Actuals(E)
    pbp = load_pbp(data, (E.PREV, E.CUR))
    weeks = weeks or [w for w in A.played_weeks if w >= FIRST_WEEK]
    props, streaks, td = [], [], []
    for w in weeks:
        rp = replay_week(data, pbp, w, only=A.done)  # only games already finished
        if rp is None:
            continue
        props += [grade(dict(x, kind='replay'), A) for x in rp['props']]
        streaks += rp['streaks']
        td += rp['td']
        print('week', w, f'{A.week_games[w][0]} of {A.week_games[w][1]} games', len(rp['props']), 'props', len(rp['streaks']), 'streaks', len(rp['td']), 'td')
    saved = [grade(x, A) for x in load_saved(picks, E.CUR, A)]
    card_rows = [grade(x, A) for x in load_cards(cards, E.CUR, A)]
    shown = [x for x in props if not x['guard'] and x['p'] >= 0.5]  # a side under 50% (guardrail-forced) is not a pick
    lsn, seg_table = lessons(shown)
    lrn = learning(props)
    summary = dict(season=E.CUR, weeks=weeks, generated=pd.Timestamp.now(tz='UTC').isoformat(timespec='minutes'),
                   replay=summarize(shown), saved=summarize(saved) if saved else None, saved_weeks=sorted({x['w'] for x in saved}),
                   cards=dict(all=rate(card_rows), by_stat={s: rate([x for x in card_rows if x['stat'] == s]) for s in STAT_NAME},
                              reasons=reasons(card_rows)) if card_rows else None,
                   lessons=lsn, segments=seg_table[:40], learning=lrn, td=td_summary(td, A), streaks=streak_summary(streaks, A))
    d = os.path.join(out, 'lookback')
    os.makedirs(d, exist_ok=True)
    keep = ['w', 'gid', 'pid', 'player', 'team', 'opp', 'pos', 'role', 'stat', 'side', 'line', 'src', 'p', 'top', 'actual', 'res', 'why', 'notes',
            'h26', 'n26', 'flags', 'status', 'odds', 'game', 'source']
    slim = lambda x: {k: x[k] for k in keep if x.get(k) not in (None, [], '')}
    for w in sorted({x['w'] for x in props + saved + card_rows}):
        write(os.path.join(d, f'week_{w}.json'), dict(
            week=w, props=[slim(x) for x in shown if x['w'] == w],
            saved=[slim(x) for x in saved if x['w'] == w], cards=[slim(x) for x in card_rows if x['w'] == w],
            streaks=[s for s in streaks if s['w'] == w], td=[t for t in td if t['w'] == w and t['rank'] <= 12]))
    summary['week_files'] = sorted({x['w'] for x in props + saved + card_rows})
    # games finished and graded so far in each week, e.g. {"15": [1, 16]} while a week is still being played
    summary['week_games'] = {str(w): list(A.week_games[w]) for w in summary['week_files']}
    write(os.path.join(d, 'summary.json'), summary)
    write(os.path.join(d, 'learn.json'), dict(active=lrn['active'], beta=lrn['beta']))
    print('look-back', summary['replay']['top'], 'learning active' if lrn['active'] else 'learning off',
          lrn.get('brier_raw'), lrn.get('brier_learned'))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--out', default='_site/data')
    ap.add_argument('--picks', default='state/picks')
    ap.add_argument('--cards', default='state/cards')
    ap.add_argument('--weeks', type=int, nargs='*')
    a = ap.parse_args(argv)
    run(a.data, a.out, a.picks, a.cards, a.weeks)


if __name__ == '__main__':
    main()
