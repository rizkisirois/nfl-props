"""Prop engine: dashboard Normal model, SOS model, defense factors and depth roles.

Ported from the original engine.py (Dec 2026 snapshot). The maths is unchanged; the
module-level globals became an Engine object so the data folder and season are inputs
instead of hard-coded paths.
"""
import os
import re
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.stats import norm

POS = ['QB', 'RB', 'WR', 'TE']
PROP_STATS = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']
ROLES = ['QB1', 'RB1', 'RB2', 'WR1', 'WR2', 'WR3', 'TE1']

# Model Settings tab (dashboard): decay, k, prior_w, matchup strength, scale, CV, SD weight, median shift
MS = {'passing_yards': (0.8, 4, 0.5, 0.5, 0.961, 0.35, 0.5, 1.02),
      'rushing_yards': (0.9, 16, 1, 0.25, 0.915, 0.65, 0.25, 0.92),
      'receiving_yards': (0.9, 16, 1, 0.25, 0.903, 0.75, 0.25, 0.88),
      'receptions': (1.0, 16, 0, 0.5, 0.901, 0.7, 0.5, 0.94)}

# Model Score weights
W_DASH, W_SOS, W_SEASON, W_L10 = 0.35, 0.25, 0.20, 0.20


def norm_name(s):
    s = str(s).lower()
    s = re.sub(r"[\.\-']", '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def _read(path, **kw):
    return pd.read_csv(path, low_memory=False, **kw) if os.path.exists(path) else None


class Engine:
    def __init__(self, dl, cur=None, through_week=None):
        """through_week: rebuild the models as they stood before a past week (look-back). Games and stats of the
        current season after that week are hidden, so nothing from the future leaks into the prediction."""
        self.dl = dl
        self.through_week = through_week
        G = pd.read_csv(os.path.join(dl, 'games.csv'))
        if cur is None:
            yrs = [int(m.group(1)) for f in os.listdir(dl) if (m := re.match(r'stats_player_week_(\d{4})\.csv$', f))]
            cur = max(yrs)
        self.CUR, self.PREV = cur, cur - 1
        self.games = G[(G.season >= self.PREV) & (G.game_type == 'REG')].copy()
        if through_week is not None:
            later = (self.games.season == cur) & (self.games.week > through_week)
            self.games.loc[later, ['home_score', 'away_score']] = np.nan
        self._schedule()
        self._players()
        self.DF = self.build_def_factors()
        self.RD = self.build_roles()
        self.RF = self.role_factors()
        self._dfac = {(r.defense, r.position, r.stat): (float(r.factor), int(r.rank_tough)) for r in self.DF.itertuples()}
        self._role = self.RD.sort_values(['season', 'week']).groupby('player_id').role.last().to_dict()

    # ---------------- schedule ----------------
    def _schedule(self):
        rows = []
        for _, g in self.games.iterrows():
            played = int(pd.notna(g.home_score))
            sp = g.spread_line if pd.notna(g.spread_line) else 0
            tot = g.total_line
            hi = (tot + sp) / 2 if pd.notna(tot) else np.nan
            ai = (tot - sp) / 2 if pd.notna(tot) else np.nan
            common = dict(season=g.season, week=g.week, gameday=g.gameday, gametime=g.gametime, game_id=g.game_id, total=tot,
                          played=played, roof=g.roof, stadium=g.stadium, temp=g.temp, wind=g.wind)
            rows.append(dict(common, team=g.home_team, opp=g.away_team, home_away='Home', team_implied=hi, spread=sp))
            rows.append(dict(common, team=g.away_team, opp=g.home_team, home_away='Away', team_implied=ai, spread=-sp))
        self.S = pd.DataFrame(rows)

    # ---------------- player data ----------------
    def _players(self):
        frames = []
        for yr in (self.PREV, self.CUR):
            x = _read(os.path.join(self.dl, f'stats_player_week_{yr}.csv'))
            if x is None:
                continue
            x = x[(x.season_type == 'REG') & x.position.isin(POS)]
            if self.through_week is not None and yr == self.CUR:
                x = x[x.week <= self.through_week]
            frames.append(x.copy())
        X = pd.concat(frames)
        X['player'] = X.player_display_name
        X['rush_rec_yards'] = X.rushing_yards.fillna(0) + X.receiving_yards.fillna(0)
        X['rush_rec_tds'] = X.rushing_tds.fillna(0) + X.receiving_tds.fillna(0)
        for c in ['completions', 'attempts', 'passing_yards', 'passing_tds', 'passing_interceptions', 'carries', 'rushing_yards',
                  'rushing_tds', 'targets', 'receptions', 'receiving_yards', 'receiving_tds']:
            X[c] = X[c].fillna(0)
        sn = pd.concat([s for yr in (self.PREV, self.CUR) if (s := _read(os.path.join(self.dl, f'snap_counts_{yr}.csv'))) is not None])
        sn = sn[sn.game_type == 'REG'].copy()
        if self.through_week is not None:
            sn = sn[~((sn.season == self.CUR) & (sn.week > self.through_week))]
        sn['nm'] = sn.player.map(norm_name)
        sn = sn.groupby(['game_id', 'team', 'nm']).offense_pct.max().reset_index()
        X['nm'] = X.player.map(norm_name)
        X = X.merge(sn, on=['game_id', 'team', 'nm'], how='left').rename(columns={'offense_pct': 'snap_pct'})
        X = X.merge(self.S[['game_id', 'team', 'team_implied']], on=['game_id', 'team'], how='left')
        self.D = X.sort_values(['player_id', 'season', 'week']).reset_index(drop=True)
        self.TEAMGAMES = {yr: int(self.S[(self.S.season == yr) & (self.S.played == 1)].shape[0]) for yr in (self.PREV, self.CUR)}
        self._hist = {pid: g for pid, g in self.D.groupby('player_id', sort=False)}

    def hist(self, player_id):
        return self._hist[player_id]

    def next_games(self):
        """Unplayed games of the earliest week that still has games left this season."""
        s = self.S[(self.S.season == self.CUR) & (self.S.played == 0)]
        if s.empty:
            return s, None
        wk = int(s.week.min())
        return s[s.week == wk], wk

    # ---------------- dashboard matchup ratio ----------------
    @lru_cache(maxsize=None)
    def _ratio(self, opp, pos, stat, yr):
        S, D = self.S, self.D
        n = S[(S.season == yr) & (S.team == opp) & (S.played == 1)].shape[0]
        if n == 0 or not self.TEAMGAMES.get(yr):
            return 0, 1.0
        d = D[(D.season == yr) & (D.position == pos)]
        allowed = d[d.opponent_team == opp][stat].sum() / n
        lg = d[stat].sum() / self.TEAMGAMES[yr]
        return n, (allowed / lg if lg else 1.0)

    def dash_params(self, player_id, stat, opp):
        """Projection and SD of the dashboard Normal model. P(over L) = 1 - Phi(L; mu, sd), mu = proj x median shift."""
        dec, k, pw, ms, sc, cv, sdw, med = MS[stat]
        h = self.hist(player_id)
        v = h.tail(10)[stat].values.astype(float)
        n = len(v)
        pos = h.position.iloc[-1]
        wts = dec ** np.arange(n - 1, -1, -1)
        base = (v * wts).sum() / wts.sum()
        ax, ay = self._ratio(opp, pos, stat, self.CUR)
        _, ba = self._ratio(opp, pos, stat, self.PREV)
        bb = max(0.01, (ax * ay + k * (1 + pw * (ba - 1))) / (ax + k)) ** ms
        proj = sc * base * bb
        sd = max(0.5, np.sqrt((sdw * np.std(v, ddof=1) ** 2 if n >= 3 else 0) + (1 - (sdw if n >= 3 else 0)) * (cv * proj) ** 2))
        return dict(proj=float(proj), mu=float(proj * med), sd=float(sd), mfac=float(bb), n10=n)

    def dash(self, player_id, stat, side, line, opp):
        p = self.dash_params(player_id, stat, opp)
        p_over = 1 - norm.cdf(line, p['mu'], p['sd'])
        return dict(p, p=p_over if side == 'Over' else 1 - p_over)

    # ---------------- opponent-adjusted defense factors ----------------
    def build_def_factors(self, yr=None):
        yr = yr or self.CUR
        d = self.D[self.D.season == yr]
        cols = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds']
        tp = d.groupby(['game_id', 'team', 'opponent_team', 'position'])[cols].sum().reset_index()
        out = []
        for pos in POS:
            t = tp[tp.position == pos]
            for stat in cols:
                tot = t.groupby('team')[stat].agg(['sum', 'count'])
                for dfn, g in t.groupby('opponent_team'):
                    allowed = g[stat].sum()
                    exp = 0
                    for _, r in g.iterrows():
                        s_, c_ = tot.loc[r.team]
                        exp += (s_ - r[stat]) / max(c_ - 1, 1)
                    n = len(g)
                    raw = allowed / exp if exp > 0 else 1
                    out.append(dict(defense=dfn, position=pos, stat=stat, n=n, allowed_pg=allowed / n, raw=raw, factor=(n * raw + 3) / (n + 3)))
        F = pd.DataFrame(out)
        F['rank_tough'] = F.groupby(['position', 'stat']).factor.rank(method='min')
        return F

    def dfac(self, defense, pos, stat):
        return self._dfac.get((defense, pos, stat), (1.0, 16))

    def sos_params(self, player_id, stat, opp):
        dec, k, pw, ms, sc, cv, sdw, med = MS[stat]
        h = self.hist(player_id)
        h26 = h[h.season == self.CUR]
        if h26.empty:
            return None
        pos = h.position.iloc[-1]
        adj = [r[stat] / self.dfac(r.opponent_team, pos, stat)[0] for _, r in h26.iterrows()]
        f_opp = self.dfac(opp, pos, stat)[0]
        proj = sc * np.mean(adj) * f_opp
        v = h.tail(10)[stat].values.astype(float)
        var = np.std(v, ddof=1) ** 2 if len(v) >= 2 else 0
        sd = max(0.5, np.sqrt(sdw * var + (1 - sdw) * (cv * proj) ** 2))
        return dict(proj=float(proj), mu=float(proj * med), sd=float(sd))

    def sos(self, player_id, stat, side, line, opp):
        p = self.sos_params(player_id, stat, opp)
        p_over = 1 - norm.cdf(line, p['mu'], p['sd'])
        return dict(p, p=p_over if side == 'Over' else 1 - p_over)

    # ---------------- depth roles ----------------
    def build_roles(self, yr=None):
        yr = yr or self.CUR
        d = self.D[self.D.season == yr].copy()
        d['use'] = np.where(d.position == 'QB', d.attempts, np.where(d.position == 'RB', d.carries + d.targets, d.targets))
        d = d.sort_values(['team', 'week'])
        d['cum_use'] = d.groupby(['team', 'player_id']).use.cumsum()
        d['cum_g'] = d.groupby(['team', 'player_id']).cumcount() + 1
        d['rate'] = 0.5 * d.cum_use / d.cum_g + 0.5 * d.use
        d['rk'] = d.groupby(['game_id', 'team', 'position']).rate.rank(ascending=False, method='first').astype(int)
        d['role'] = d.position + d.rk.astype(str)
        return d

    def role_factors(self):
        """What each defense allows to each depth role, vs league and vs what its opponents normally produce."""
        d = self.RD[self.RD.role.isin(ROLES)]
        out = []
        for stat in PROP_STATS:
            lg = d.groupby('role')[stat].mean()
            team_role = d.groupby(['team', 'role'])[stat].mean()
            for (dfn, role), g in d.groupby(['opponent_team', 'role']):
                faced = np.mean([team_role.get((t, role), np.nan) for t in g.team])
                out.append(dict(defense=dfn, role=role, stat=stat, allowed_pg=g[stat].mean(), league_pg=lg[role], faced_pg=faced, n=len(g)))
        R = pd.DataFrame(out)
        R = R[R.league_pg > 0].copy()
        R['factor'] = (R.n * R.allowed_pg / R.league_pg + 3) / (R.n + 3)
        R['rank_tough'] = R.groupby(['role', 'stat']).factor.rank(method='min').astype(int)
        return R

    def current_role(self, player_id):
        return self._role.get(player_id, '')

    def role_matchup(self, opp, role, stat):
        r = self.RF[(self.RF.defense == opp) & (self.RF.role == role) & (self.RF.stat == stat)]
        if r.empty:
            return None
        r = r.iloc[0]
        return dict(rank=int(r.rank_tough), allowed=float(r.allowed_pg), league=float(r.league_pg), faced=float(r.faced_pg), n=int(r.n), factor=float(r.factor))

    def evaluate(self, player_id, stat, side, line, opp):
        h = self.hist(player_id)
        h26 = h[h.season == self.CUR]
        v26 = h26[stat].values
        l10 = h.tail(10)[stat].values
        hit = (lambda v: int(((v > line) if side == 'Over' else (v < line)).sum()))
        dm = self.dash(player_id, stat, side, line, opp)
        sm = self.sos(player_id, stat, side, line, opp)
        pos = h.position.iloc[-1]
        model = W_DASH * dm['p'] + W_SOS * sm['p'] + W_SEASON * hit(v26) / len(v26) + W_L10 * hit(l10) / len(l10)
        f, rk = self.dfac(opp, pos, stat)
        return dict(player_id=player_id, player=h.player.iloc[-1], team=h.team.iloc[-1], pos=pos, stat=stat, side=side, line=line, opp=opp,
                    avg=float(np.mean(v26)), games=len(v26), hits=hit(v26), l10_hits=hit(l10), l10_n=len(l10), dash=dm['p'], sos=sm['p'],
                    dash_proj=dm['proj'], sos_proj=sm['proj'], model=model, opp_factor=f, opp_rank=rk, role=self.current_role(player_id),
                    weeks=h26.week.tolist(), vals=v26.tolist(), opps=h26.opponent_team.tolist())
