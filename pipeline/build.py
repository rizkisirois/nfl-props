"""Run every model for the upcoming week and write the JSON files the web app reads.

Usage: python -m pipeline.build --data data/raw --out _site/data [--config config/overrides.json] [--odds state/odds.json]
"""
import argparse
import datetime as dt
import json
import math
import os
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .engine import Engine, PROP_STATS, norm_name
from .learn import linear_part, situation
from .score import proposals
from .quarters import QS, inside10, load_pbp, quarter_splits, team_defense

STAT_LABEL = {'passing_yards': 'Passing Yards', 'rushing_yards': 'Rushing Yards', 'receiving_yards': 'Receiving Yards', 'receptions': 'Receptions'}
Q1_KEY = {'passing_yards': 'pass_yds', 'rushing_yards': 'rush_yds', 'receiving_yards': 'rec_yds', 'receptions': 'rec'}
# Streak ladder (standard alt-line steps) and minimum meaningful lines
LADDER = {'y': [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, 100, 125, 150, 175, 200, 225, 250, 275, 300, 325, 350],
          'r': [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]}
STREAK_MIN = {'passing_yards': 150, 'rushing_yards': 20, 'receiving_yards': 20, 'receptions': 2}
# Which props each position gets, with the minimum recent average to be worth listing
PROPS_BY_POS = {'QB': [('passing_yards', 120), ('rushing_yards', 8)],
                'RB': [('rushing_yards', 15), ('receiving_yards', 8), ('receptions', 1.2)],
                'WR': [('receiving_yards', 12), ('receptions', 1.2)],
                'TE': [('receiving_yards', 10), ('receptions', 1.2)]}
USAGE = {'QB': 'attempts', 'RB': None, 'WR': 'targets', 'TE': 'targets'}


def r(x, n=3):
    if x is None:
        return None
    try:
        if isinstance(x, (float, np.floating)) and (math.isnan(x) or math.isinf(x)):
            return None
    except TypeError:
        pass
    return round(float(x), n)


def ints(v):
    return [int(round(float(x))) for x in v]


# Lowest line a book normally posts for each prop (keeps estimated lines realistic)
MIN_LINE = {'passing_yards': 149.5, 'rushing_yards': 9.5, 'receiving_yards': 9.5, 'receptions': 1.5}


def est_line(vals, stat=None):
    """Estimated line when no book line is loaded: the last-10 median, as a half-point line."""
    m = float(np.median(vals))
    line = math.floor(m) + 0.5
    if m == math.floor(m) and m > 0:
        line = m - 0.5
    return max(MIN_LINE.get(stat, 0.5), line)


def usage(h):
    pos = h.position.iloc[-1]
    if pos == 'RB':
        return (h.carries + h.targets).values
    return h[USAGE[pos]].values


def role_adj(rank, side):
    """Matchup adjustment conventions from depth-role rank (1 = toughest defense)."""
    if rank is None:
        return 0.0
    a = 0.0
    if rank <= 5:
        a = -0.03
    elif rank <= 10:
        a = -0.015
    elif 28 <= rank:
        a = 0.03
    elif 23 <= rank:
        a = 0.015
    return a if side == 'Over' else -a


class Builder:
    def __init__(self, data, out, config=None, odds=None, through_week=None, pbp=None, weather=None):
        """through_week: replay a past week for the look-back (models see only games up to that week).
        pbp: play-by-play already loaded by the caller, so a replay of many weeks reads it once."""
        self.data, self.out = data, out
        self.beta = None  # look-back learning coefficients, set by run() when switched on
        self.cfg = json.load(open(config)) if config and os.path.exists(config) else {}
        self.odds = json.load(open(odds)) if odds and os.path.exists(odds) else {}
        self.wx = json.load(open(weather)) if weather and os.path.exists(weather) else {}
        self.E = Engine(data, through_week=through_week)
        E = self.E
        P = pbp if pbp is not None else load_pbp(data, (E.PREV, E.CUR))
        if P is not None and through_week is not None:
            P = P[~((P.season == E.CUR) & (P.week > through_week))]
        replay = through_week is not None
        self.Q = quarter_splits(P, E.D) if P is not None and not replay else None
        self.I10 = inside10(P, E.CUR) if P is not None else {'car': {}, 'tgt': {}}
        self.TD = team_defense(P, E.CUR) if P is not None and not replay else None
        self.week_games, self.week = E.next_games()
        self.inj = self._injuries()
        self.manual_out = {norm_name(n) for n in self.cfg.get('out', [])}
        self.last_played_week = int(E.S[(E.S.season == E.CUR) & (E.S.played == 1)].week.max())

    # ---------------- inputs ----------------
    def _injuries(self):
        f = os.path.join(self.data, f'injuries_{self.E.CUR}.csv')
        if not os.path.exists(f) or self.week is None:
            return pd.DataFrame(columns=['team', 'gsis_id', 'full_name', 'position', 'report_status', 'practice_status'])
        i = pd.read_csv(f, low_memory=False)
        i = i[(i.season == self.E.CUR) & (i.week == self.week)].copy()
        return i

    def status(self, pid, name):
        if norm_name(name) in self.manual_out:
            return 'Out'
        s = self.inj[self.inj.gsis_id == pid]
        if s.empty:
            return None
        st = s.report_status.iloc[-1]
        return st if isinstance(st, str) else None

    def team_players(self, team, min_games=3):
        E = self.E
        d = E.D[(E.D.season == E.CUR) & (E.D.team == team)]
        tw = E.S[(E.S.season == E.CUR) & (E.S.team == team) & (E.S.played == 1)].week
        last_team_wk = int(tw.max()) if len(tw) else 0
        out = []
        for pid in d.player_id.unique():
            h = E.hist(pid)
            h26 = h[h.season == E.CUR]
            if h26.team.iloc[-1] != team or len(h26) < min_games:
                continue
            if h26.week.max() < last_team_wk - 2:
                # missed recent games: keep only if on this week's report and not ruled out (returning from injury)
                st = self.status(pid, h.player.iloc[-1])
                if st is None and pid not in set(self.inj.gsis_id) or st == 'Out':
                    continue
            out.append(pid)
        return out

    # ---------------- per prop model row ----------------
    def model_row(self, pid, stat, opp, ctx):
        E = self.E
        h = E.hist(pid)
        h26 = h[h.season == E.CUR]
        pos = h.position.iloc[-1]
        name = h.player.iloc[-1]
        team = h26.team.iloc[-1]
        dp = E.dash_params(pid, stat, opp)
        sp = E.sos_params(pid, stat, opp)
        role = E.current_role(pid)
        rm = E.role_matchup(opp, role, stat) if role else None
        f, rk = E.dfac(opp, pos, stat)
        l10 = h.tail(10)[stat].values
        flags, notes = [], []
        # role-grew guardrail: last two games' usage vs earlier this season
        u = usage(h26)
        if len(u) >= 4:
            before, recent = u[:-2].mean(), u[-2:].mean()
            if before > 0 and recent >= 1.3 * before and recent - before >= 2:
                flags.append('role_grew')
                notes.append(f'Usage up: {recent:.1f} per game in the last 2 vs {before:.1f} before')
        for mate in ctx['out'].get(team, []):
            if mate['pos'] == pos and mate['use'] > u.mean() and mate['pid'] != pid:
                flags.append('teammate_out')
                notes.append(f"{mate['name']} ({pos}) is out: role may grow")
                break
        adj_over, adj_notes = role_adj(rm['rank'] if rm else None, 'Over'), []
        if rm and adj_over:
            adj_notes.append(f"{opp} vs {role}: rank {rm['rank']} ({'+' if adj_over > 0 else ''}{adj_over:.3f} on Over)")
        if ctx['backup_qb'].get(team) and stat in ('receiving_yards', 'receptions'):
            adj_over -= 0.03
            adj_notes.append(f"Backup QB for {team} (-0.03 on Over)")
            flags.append('backup_qb')
        line, src, o_over, o_under = est_line(l10, stat), 'est', None, None
        book = ctx['book'].get((norm_name(name), stat))
        if book:
            line, src, o_over, o_under = book['line'], 'FanDuel', book.get('over'), book.get('under')
        spread, home = ctx['side'].get(team, (None, None))
        sit = situation(stat, rm['rank'] if rm else int(rk), spread, home, ctx.get('total'), flags, self.status(pid, name),
                        len(h26), line, float(h26[stat].mean()))
        return dict(sit=sit, learn=dict(b=r(self.beta[0], 4), z=r(linear_part(sit, self.beta), 4)) if self.beta is not None else None,
                    key=f'{pid}|{stat}', pid=pid, player=name, team=team, opp=opp, pos=pos, role=role, stat=stat,
                    line=line, src=src, over=o_over, under=o_under,
                    dash=[r(dp['mu']), r(dp['sd']), r(dp['proj'], 1)],
                    sos=[r(sp['mu']), r(sp['sd']), r(sp['proj'], 1)] if sp else None,
                    s26=ints(h26[stat].values) if stat != 'receptions' else ints(h26[stat].values),
                    wk=ints(h26.week.values), opps=h26.opponent_team.tolist(), l10=ints(l10),
                    avg=r(h26[stat].mean(), 1), med=r(np.median(h26[stat].values), 1),
                    opp_rank=int(rk), opp_factor=r(f), rm={k: r(v, 2) if isinstance(v, float) else v for k, v in rm.items()} if rm else None,
                    adj=r(adj_over, 3), adj_notes=adj_notes, flags=flags, notes=notes, status=self.status(pid, name))

    # ---------------- per game ----------------
    def game(self, gid):
        E = self.E
        rows = self.week_games[self.week_games.game_id == gid]
        home = rows[rows.home_away == 'Home'].iloc[0]
        teams = {home.team: home.opp, home.opp: home.team}
        implied = {t: r(rows[rows.team == t].team_implied.iloc[0], 2) for t in teams}
        ctx = dict(out={}, backup_qb={}, book=self._book(gid), total=r(home.total, 1),
                   side={x.team: (r(x.spread, 1), x.home_away == 'Home') for x in rows.itertuples()})
        players = {t: self.team_players(t) for t in teams}
        for t in teams:  # always include the starting QB, even with a short sample
            qb1 = self._qb1(t)
            if qb1 and qb1 not in players[t] and self.status(qb1, E.hist(qb1).player.iloc[-1]) != 'Out':
                players[t].append(qb1)
        # injuries / out lists and QB situation
        for t in teams:
            outs = []
            for pid in self.team_players(t, min_games=1):
                h = E.hist(pid)
                h26 = h[h.season == E.CUR]
                st = self.status(pid, h.player.iloc[-1])
                if st == 'Out':
                    outs.append(dict(pid=pid, name=h.player.iloc[-1], pos=h.position.iloc[-1], use=float(usage(h26).mean())))
            ctx['out'][t] = outs
            qb1, qbs = self._qb1(t), self._qb_season(t)
            # backup QB: the season's main passer is out, or someone else started the latest game
            ctx['backup_qb'][t] = bool(qbs and (any(o['pid'] == qbs for o in outs) or (qbs != qb1 and self._starts(t, qb1) < 4)))
        models, props = {}, []
        for t, opp in teams.items():
            for pid in players[t]:
                h = E.hist(pid)
                h26 = h[h.season == E.CUR]
                pos = h.position.iloc[-1]
                if self.status(pid, h.player.iloc[-1]) == 'Out':
                    continue
                for stat, mn in PROPS_BY_POS[pos]:
                    has_book = (norm_name(h.player.iloc[-1]), stat) in ctx['book']
                    is_qb1_pass = pos == 'QB' and stat == 'passing_yards' and pid == self._qb1(t)
                    if not has_book and not is_qb1_pass and h.tail(6)[stat].mean() < mn:
                        continue
                    if pos == 'QB' and pid != self._qb1(t) and not has_book:
                        continue
                    m = self.model_row(pid, stat, opp, ctx)
                    m['main'] = True
                    models[m['key']] = m
                    props.append(m['key'])
        streaks = self.streaks(teams, players, models, ctx)
        td = self.td_model(teams, players, implied, ctx)
        q1 = self.q1_rows(teams, models)
        g = self.week_games[self.week_games.game_id == gid].iloc[0]
        return dict(game_id=gid, week=self.week, away=home.opp, home=home.team, kickoff=f'{g.gameday} {g.gametime}', implied=implied,
                    spread=r(home.spread, 1), total=r(home.total, 1), roof=g.roof if isinstance(g.roof, str) else None,
                    stadium=g.stadium if isinstance(g.stadium, str) else None,
                    **self.weather(gid), note=self.cfg.get('notes', {}).get(gid),
                    models=models, props=props, streaks=streaks, td=td, q1=q1,
                    injuries=self.injury_list(teams), backup_qb=ctx['backup_qb'],
                    odds_fetched=(self.odds.get('games', {}).get(gid) or {}).get('fetched'))

    def weather(self, gid):
        """Weather setting for a game: a hand override in config/overrides.json wins, then the kickoff forecast (pipeline.weather)."""
        fc = self.wx.get('games', {}).get(gid)
        hand = self.cfg.get('weather', {}).get(gid)
        if hand:
            return dict(weather=hand, wx_source='hand', forecast=fc)
        if fc and fc.get('setting'):
            return dict(weather=fc['setting'], wx_source='forecast', forecast=fc)
        return dict(weather=None, wx_source=None, forecast=None)

    def _qb1(self, team):
        """The QB who started the team's latest game (most attempts in it)."""
        rd = self.E.RD
        q = rd[(rd.team == team) & (rd.position == 'QB')]
        if q.empty:
            return None
        last = q[q.week == q.week.max()]
        return last.sort_values('attempts').player_id.iloc[-1]

    def _starts(self, team, pid):
        rd = self.E.RD
        q = rd[(rd.team == team) & (rd.position == 'QB')]
        lead = q.sort_values('attempts').groupby('game_id').player_id.last()
        return int((lead == pid).sum())

    def _qb_season(self, team):
        rd = self.E.RD
        q = rd[(rd.team == team) & (rd.position == 'QB')]
        return q.groupby('player_id').attempts.sum().idxmax() if len(q) else None

    def _book(self, gid):
        g = (self.odds.get('games') or {}).get(gid) or {}
        out = {}
        for p in g.get('props', []):
            out[(norm_name(p['player']), p['stat'])] = p
        return out

    def injury_list(self, teams):
        i = self.inj[self.inj.team.isin(list(teams))]
        out = []
        for _, x in i.iterrows():
            st = x.report_status if isinstance(x.report_status, str) else ''
            pr = x.practice_status if isinstance(x.practice_status, str) else ''
            inj = x.report_primary_injury if isinstance(x.report_primary_injury, str) else (x.practice_primary_injury if isinstance(x.practice_primary_injury, str) else '')
            out.append(dict(team=x.team, player=x.full_name, pos=x.position, injury=inj, status=st, practice=pr, pid=x.gsis_id))
        for n in self.cfg.get('out', []):
            out.append(dict(team='', player=n, pos='', injury='', status='Out (manual)', practice='', pid=None))
        order = {'Out': 0, 'Doubtful': 1, 'Questionable': 2}
        out.sort(key=lambda x: (x['team'], order.get(x['status'], 3), x['player']))
        return out

    def streaks(self, teams, players, models, ctx):
        E = self.E
        out = []
        for t, opp in teams.items():
            for pid in players[t]:
                h = E.hist(pid)
                h26 = h[h.season == E.CUR]
                pos = h.position.iloc[-1]
                if self.status(pid, h.player.iloc[-1]) == 'Out' or len(h26) < 4:
                    continue
                for stat in PROP_STATS:
                    if (stat == 'passing_yards') != (pos == 'QB'):
                        continue
                    v = h26[stat].values
                    best = None
                    for X in LADDER['r' if stat == 'receptions' else 'y']:
                        if X < STREAK_MIN[stat]:
                            continue
                        k = 0
                        for x in v[::-1]:
                            if x >= X:
                                k += 1
                            else:
                                break
                        if k >= 3:
                            best = (X, k)
                    if not best:
                        continue
                    X, k = best
                    key = f'{pid}|{stat}'
                    if key not in models:
                        m = self.model_row(pid, stat, opp, ctx)
                        m['main'] = False
                        models[key] = m
                    out.append(dict(key=key, alt=X, line=X - 0.5, streak=k, vals=ints(v[-k:]), floor=int(v[-k:].min()), avg=r(v[-k:].mean(), 1)))
        return out

    def td_model(self, teams, players, implied, ctx):
        """Anytime / first TD (ported from prep script): lambda from shrunk TD rate and inside-10 usage, calibrated to implied points."""
        E = self.E
        rows = []
        for t, opp in teams.items():
            ti = implied.get(t) or 21.5
            qb1 = self._qb1(t)
            for pid in self.team_players(t, min_games=2):
                h = E.hist(pid)
                h26 = h[h.season == E.CUR]
                n, pos = h.player.iloc[-1], h.position.iloc[-1]
                if self.status(pid, n) == 'Out':
                    continue
                if pos == 'QB' and pid != qb1:
                    continue
                snap2 = h26.snap_pct.tail(2).mean()
                if pos != 'QB' and pd.notna(snap2) and snap2 < 0.2:
                    continue
                l10 = h.tail(10)
                m, nn = l10.rush_rec_tds.mean(), len(l10)
                gs = ti / l10.team_implied.mean() if l10.team_implied.mean() > 0 else 1.0
                f = E.dfac(opp, pos, 'rush_rec_tds')[0]
                car, tgt = self.I10['car'].get(pid, 0), self.I10['tgt'].get(pid, 0)
                lam = (0.5 * 1.05 * (m * nn + 0.2 * 6) / (nn + 6) * gs + 0.5 * (car * 0.30 + tgt * 0.361) / len(h26) * gs) * f ** 0.5
                rows.append(dict(pid=pid, player=n, team=t, pos=pos, g=len(h26), tds=int(h26.rush_rec_tds.sum()), i10c=int(car), i10t=int(tgt),
                                 f=f, lam=lam, snap=r(snap2, 2), wk=ints(h26.week.values), tdw=ints(h26.rush_rec_tds.values)))
        T = pd.DataFrame(rows)
        if T.empty:
            return []
        T['cal'] = T.team.map(lambda t: min(1.4, (implied.get(t) or 21.5) * 0.105 / T[T.team == t].lam.sum()))
        T['lamc'] = T.lam * T.cal
        T['p_any'] = 1 - np.exp(-T.lamc)
        tot = T.lamc.sum()
        T['p_first'] = T.lamc / tot * (1 - np.exp(-tot)) * 0.95
        T = T.sort_values('p_any', ascending=False)
        book = {}
        g = (self.odds.get('games') or {}).get(self._gid_of(teams)) or {}
        for x in g.get('td', []):
            book[norm_name(x['player'])] = x
        out = []
        for _, x in T.iterrows():
            b = book.get(norm_name(x.player), {})
            out.append(dict(pid=x.pid, player=x.player, team=x.team, pos=x.pos, g=int(x.g), tds=int(x.tds), i10c=int(x.i10c), i10t=int(x.i10t),
                            f=r(x.f, 2), lam=r(x.lamc), p_any=r(x.p_any, 4), p_first=r(x.p_first, 4), snap=r(x.snap, 2), wk=x.wk, tdw=x.tdw,
                            any_odds=b.get('anytime'), first_odds=b.get('first')))
        return out

    def _gid_of(self, teams):
        t = list(teams)
        w = self.week_games[self.week_games.team.isin(t)]
        return w.game_id.iloc[0] if len(w) else None

    def q1_rows(self, teams, models):
        """1st-quarter props: Q1 values per game for each main prop player, plus opponent Q1 allowed vs league for the position."""
        if self.Q is None:
            return {'rows': [], 'allowed': {}}
        E = self.E
        Q = self.Q
        q26 = Q[Q.season == E.CUR]
        out = []
        seen = set()
        for key, m in models.items():
            if not m.get('main'):
                continue
            stat = m['stat']
            if (m['pid'], stat) in seen:
                continue
            seen.add((m['pid'], stat))
            col = f'{Q1_KEY[stat]}_q1'
            h = Q[Q.player_id == m['pid']]
            h26 = h[h.season == E.CUR]
            if h26.empty:
                continue
            vals = h26[col].values
            l10 = h.tail(10)[col].values
            med = float(np.median(vals))
            if stat != 'receptions' and med < 5 or stat == 'receptions' and med < 1:
                continue
            out.append(dict(key=key, pid=m['pid'], player=m['player'], team=m['team'], opp=m['opp'], pos=m['pos'], stat=stat,
                            line=est_line(l10), s26=ints(vals), wk=ints(h26.week.values), l10=ints(l10)))
        g = q26.groupby(['opponent_team', 'game_id', 'position'])[[f'{k}_q1' for k in Q1_KEY.values()]].sum().reset_index()
        QD = g.groupby(['opponent_team', 'position']).mean(numeric_only=True)
        LG = QD.groupby('position').mean()
        allowed = {}
        for t, opp in teams.items():
            for pos in ['QB', 'RB', 'WR', 'TE']:
                for stat, k in Q1_KEY.items():
                    c = f'{k}_q1'
                    a = QD[c].get((opp, pos), np.nan)
                    allowed[f'{opp}|{pos}|{stat}'] = [r(a, 2), r(LG[c].get(pos, np.nan), 2)]
        return {'rows': out, 'allowed': allowed}

    # ---------------- league-wide outputs ----------------
    def defense(self):
        E = self.E
        out = {}
        DF, RF = E.DF, E.RF
        Q = self.Q
        qd = None
        if Q is not None:
            q26 = Q[Q.season == E.CUR]
            cols = [f'{k}_q{q}' for k in Q1_KEY.values() for q in QS]
            g = q26.groupby(['opponent_team', 'game_id', 'position'])[cols].sum().reset_index()
            qd = g.groupby(['opponent_team', 'position'])[cols].mean()
            qlg = qd.groupby('position').mean()
        td = None
        if self.TD is not None:
            td = self.TD.groupby('defense')[['sacks', 'ints', 'fum', 'takeaways', 'def_td']].mean()
            tdr = td.rank(ascending=False, method='min')
        for team in sorted(DF.defense.unique()):
            d = dict(pos={}, roles={}, quarters={}, team=None)
            for x in DF[DF.defense == team].itertuples():
                d['pos'].setdefault(x.position, {})[x.stat] = dict(allowed=r(x.allowed_pg, 2), factor=r(x.factor), rank=int(x.rank_tough), n=int(x.n))
            for x in RF[RF.defense == team].itertuples():
                d['roles'].setdefault(x.role, {})[x.stat] = dict(allowed=r(x.allowed_pg, 2), league=r(x.league_pg, 2), faced=r(x.faced_pg, 2),
                                                                 factor=r(x.factor), rank=int(x.rank_tough), n=int(x.n))
            if qd is not None:
                for pos in ['QB', 'RB', 'WR', 'TE']:
                    if (team, pos) not in qd.index:
                        continue
                    for stat, k in Q1_KEY.items():
                        d['quarters'].setdefault(pos, {})[stat] = dict(allowed=[r(qd.loc[(team, pos), f'{k}_q{q}'], 2) for q in QS],
                                                                       league=[r(qlg.loc[pos, f'{k}_q{q}'], 2) for q in QS])
            if td is not None and team in td.index:
                d['team'] = {c: dict(pg=r(td.loc[team, c], 2), rank=int(tdr.loc[team, c])) for c in td.columns}
            out[team] = d
        return out

    def team_files(self):
        """Player game logs per team (for player pages), including quarter splits and depth role."""
        E = self.E
        Q = self.Q.set_index(['player_id', 'game_id']) if self.Q is not None else None
        roles = E.RD.set_index(['player_id', 'game_id']).role.to_dict()
        files = {}
        index = []
        D26 = E.D[E.D.season == E.CUR]
        for pid, h26 in D26.groupby('player_id'):
            h = E.hist(pid)
            team = h26.team.iloc[-1]
            name, pos = h.player.iloc[-1], h.position.iloc[-1]
            games = []
            for x in h.itertuples():
                q = None
                if Q is not None and (pid, x.game_id) in Q.index:
                    qq = Q.loc[(pid, x.game_id)]
                    q = {k: ints([qq[f'{k}_q{i}'] for i in QS]) for k in Q1_KEY.values()}
                games.append(dict(s=int(x.season), w=int(x.week), t=x.team, o=x.opponent_team, py=int(x.passing_yards), att=int(x.attempts),
                                  ry=int(x.rushing_yards), car=int(x.carries), rey=int(x.receiving_yards), rec=int(x.receptions),
                                  tgt=int(x.targets), td=int(x.rush_rec_tds), ptd=int(x.passing_tds), snap=r(x.snap_pct, 2),
                                  role=roles.get((pid, x.game_id)), q=q))
            files.setdefault(team, []).append(dict(pid=pid, player=name, pos=pos, role=E.current_role(pid), games=games,
                                                   headshot=h.headshot_url.iloc[-1] if isinstance(h.headshot_url.iloc[-1], str) else None))
            index.append(dict(pid=pid, player=name, team=team, pos=pos, role=E.current_role(pid)))
        return files, index

    def team_dates(self):
        """Game date of every team-week this season, so the app can show dates instead of week numbers."""
        out = {}
        for x in self.E.S.itertuples():
            out.setdefault(str(int(x.season)), {}).setdefault(x.team, {})[int(x.week)] = [x.gameday, x.opp, x.home_away == 'Home']
        return out

    def run(self, learn=None, picks=None):
        """learn: look-back learning file (pipeline.lookback). picks: folder where each game's picks are frozen before kickoff."""
        lf = json.load(open(learn)) if learn and os.path.exists(learn) else {}
        self.beta = lf.get('beta') if lf.get('active') else None
        os.makedirs(os.path.join(self.out, 'game'), exist_ok=True)
        os.makedirs(os.path.join(self.out, 'team'), exist_ok=True)
        E = self.E
        games = []
        if self.week is not None:
            for gid in self.week_games.sort_values(['gameday', 'gametime', 'game_id']).game_id.unique():
                g = self.game(gid)
                write(os.path.join(self.out, 'game', f'{gid}.json'), g)
                if picks:
                    self.save_picks(g, picks)
                games.append({k: g[k] for k in ('game_id', 'week', 'away', 'home', 'kickoff', 'implied', 'spread', 'total', 'roof', 'stadium', 'weather', 'wx_source', 'forecast', 'odds_fetched')}
                             | dict(n_props=len(g['props']), n_streaks=len(g['streaks'])))
                print('game', gid, len(g['props']), 'props', len(g['streaks']), 'streaks', len(g['td']), 'td')
        write(os.path.join(self.out, 'games.json'), games)
        write(os.path.join(self.out, 'defense.json'), self.defense())
        files, index = self.team_files()
        for team, pl in files.items():
            write(os.path.join(self.out, 'team', f'{team}.json'), pl)
        write(os.path.join(self.out, 'players.json'), sorted(index, key=lambda x: x['player']))
        meta = dict(generated=dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes'), season=E.CUR, week=self.week,
                    data_through_week=self.last_played_week, odds_updated=self.odds.get('updated'),
                    odds_remaining=self.odds.get('remaining'), odds_enabled=bool(self.odds.get('enabled')),
                    learning=bool(self.beta is not None), weather_updated=self.wx.get('updated'),
                    dates=self.team_dates())
        write(os.path.join(self.out, 'meta.json'), meta)
        print('done', meta)


    def save_picks(self, g, folder):
        """Freeze what the game page proposes (with the real FanDuel lines) so the look-back can grade it later.
        Rewritten on every run until kickoff, then left alone."""
        if kicked_off(g['kickoff']):
            return
        d = os.path.join(folder, str(self.E.CUR))
        os.makedirs(d, exist_ok=True)
        keep = ('pid', 'player', 'team', 'opp', 'pos', 'role', 'stat', 'side', 'line', 'src', 'odds', 'p', 'p_over', 'learn',
                'dash', 'sos', 'h26', 'n26', 'hl', 'nl', 'avg', 'flags', 'status', 'sit', 'guard', 'top')
        rows = [{k: x[k] for k in keep if k in x} for x in proposals(g)]
        new = dict(game_id=g['game_id'], week=g['week'], kickoff=g['kickoff'], weather=g.get('weather'),
                   props=[x for x in rows if not x['guard']])
        f = os.path.join(d, f"{g['game_id']}.json")
        old = json.load(open(f)) if os.path.exists(f) else None
        if old and {k: v for k, v in old.items() if k != 'saved'} == new:
            return  # unchanged: keep the file (and the repo) as it is
        new['saved'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes')
        with open(f, 'w') as fh:
            json.dump(new, fh, indent=0, separators=(',', ':'), default=_default)


def kicked_off(kickoff, now=None):
    """nflverse kickoff times are US Eastern."""
    try:
        t = dt.datetime.strptime(kickoff, '%Y-%m-%d %H:%M').replace(tzinfo=ZoneInfo('America/New_York'))
    except (TypeError, ValueError):
        return False
    return (now or dt.datetime.now(dt.timezone.utc)) >= t


def write(path, obj):
    with open(path, 'w') as f:
        json.dump(obj, f, separators=(',', ':'), default=_default)


def _default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(type(o))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--out', default='_site/data')
    ap.add_argument('--config', default='config/overrides.json')
    ap.add_argument('--odds', default='state/odds.json')
    ap.add_argument('--weather', default='state/weather.json', help='kickoff forecasts written by pipeline.weather')
    ap.add_argument('--learn', default=None, help='learn.json written by pipeline.lookback')
    ap.add_argument('--picks', default=None, help='folder to freeze each game\'s picks before kickoff, e.g. state/picks')
    a = ap.parse_args(argv)
    Builder(a.data, a.out, a.config, a.odds, weather=a.weather).run(a.learn, a.picks)


if __name__ == '__main__':
    main()
