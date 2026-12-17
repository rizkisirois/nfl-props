"""Rebuilt prop engine (dashboard Normal model, SOS model, depth-role defense) from nflverse files."""
import re, numpy as np, pandas as pd
from scipy.stats import norm
DL = '/home/claude/nfl/dl/'
CUR = 2026
POS = ['QB', 'RB', 'WR', 'TE']
STATS = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds']
# Model Settings tab (dashboard): decay, k, prior_w, matchup strength, scale, CV, SD weight, median shift
MS = {'passing_yards': (0.8, 4, 0.5, 0.5, 0.961, 0.35, 0.5, 1.02),
      'rushing_yards': (0.9, 16, 1, 0.25, 0.915, 0.65, 0.25, 0.92),
      'receiving_yards': (0.9, 16, 1, 0.25, 0.903, 0.75, 0.25, 0.88),
      'receptions': (1.0, 16, 0, 0.5, 0.901, 0.7, 0.5, 0.94)}

def norm_name(s):
    s = str(s).lower()
    s = re.sub(r"[\.\-']", '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()

# ---------------- schedule ----------------
G = pd.read_csv(DL + 'games.csv')
G = G[(G.season >= 2025) & (G.game_type == 'REG')].copy()
rows = []
for _, g in G.iterrows():
    played = int(pd.notna(g.home_score))
    sp = g.spread_line if pd.notna(g.spread_line) else 0; tot = g.total_line
    hi = (tot + sp) / 2 if pd.notna(tot) else np.nan; ai = (tot - sp) / 2 if pd.notna(tot) else np.nan
    rows.append(dict(season=g.season, week=g.week, gameday=g.gameday, game_id=g.game_id, team=g.home_team, opp=g.away_team, home_away='Home', team_implied=hi, total=tot, spread=sp, played=played, roof=g.roof, stadium=g.stadium, temp=g.temp, wind=g.wind))
    rows.append(dict(season=g.season, week=g.week, gameday=g.gameday, game_id=g.game_id, team=g.away_team, opp=g.home_team, home_away='Away', team_implied=ai, total=tot, spread=-sp, played=played, roof=g.roof, stadium=g.stadium, temp=g.temp, wind=g.wind))
S = pd.DataFrame(rows)

# ---------------- player data ----------------
frames = []
for yr in (2025, 2026):
    x = pd.read_csv(DL + f'stats_player_week_{yr}.csv', low_memory=False)
    x = x[(x.season_type == 'REG') & x.position.isin(POS)].copy()
    frames.append(x)
X = pd.concat(frames)
X['player'] = X.player_display_name
X['rush_rec_yards'] = X.rushing_yards.fillna(0) + X.receiving_yards.fillna(0)
X['rush_rec_tds'] = X.rushing_tds.fillna(0) + X.receiving_tds.fillna(0)
for c in ['completions', 'attempts', 'passing_yards', 'passing_tds', 'passing_interceptions', 'carries', 'rushing_yards', 'rushing_tds', 'targets', 'receptions', 'receiving_yards', 'receiving_tds']:
    X[c] = X[c].fillna(0)
sn = pd.read_csv(DL + 'snap_counts_2026.csv')
try:
    sn = pd.concat([pd.read_csv(DL + 'snap_counts_2025.csv'), sn])
except Exception:
    pass
sn = sn[sn.game_type == 'REG']
sn['nm'] = sn.player.map(norm_name)
sn = sn.groupby(['game_id', 'team', 'nm']).offense_pct.max().reset_index()
X['nm'] = X.player.map(norm_name)
X = X.merge(sn, on=['game_id', 'team', 'nm'], how='left').rename(columns={'offense_pct': 'snap_pct'})
X = X.merge(S[['game_id', 'team', 'team_implied']], on=['game_id', 'team'], how='left')
D = X.sort_values(['player_id', 'season', 'week']).reset_index(drop=True)
TEAMGAMES = {yr: int(S[(S.season == yr) & (S.played == 1)].shape[0]) for yr in (2025, 2026)}

def next_game(team, week=None):
    s = S[(S.season == CUR) & (S.team == team) & (S.played == 0)]
    if week is not None: s = s[s.week == week]
    return s.sort_values('week').iloc[0]

# ---------------- dashboard matchup ratio ----------------
def _ratio(opp, pos, stat, yr):
    n = S[(S.season == yr) & (S.team == opp) & (S.played == 1)].shape[0]
    if n == 0: return 0, 1.0
    d = D[(D.season == yr) & (D.position == pos)]
    allowed = d[d.opponent_team == opp][stat].sum() / n
    lg = d[stat].sum() / TEAMGAMES[yr]
    return n, (allowed / lg if lg else 1.0)

def dash(player_id, stat, side, line, opp):
    dec, k, pw, ms, sc, cv, sdw, med = MS[stat]
    h = D[D.player_id == player_id]
    last = h.tail(10); v = last[stat].values.astype(float); n = len(v)
    pos = h.position.iloc[-1]
    wts = dec ** np.arange(n - 1, -1, -1)
    base = (v * wts).sum() / wts.sum()
    ax, ay = _ratio(opp, pos, stat, CUR); _, ba = _ratio(opp, pos, stat, CUR - 1)
    bb = max(0.01, (ax * ay + k * (1 + pw * (ba - 1))) / (ax + k)) ** ms
    proj = sc * base * bb
    sd = max(0.5, np.sqrt((sdw * np.std(v, ddof=1) ** 2 if n >= 3 else 0) + (1 - (sdw if n >= 3 else 0)) * (cv * proj) ** 2))
    p_over = 1 - norm.cdf(line, proj * med, sd)
    return dict(proj=proj, sd=sd, p=p_over if side == 'Over' else 1 - p_over, mfac=bb, n10=n)

# ---------------- opponent-adjusted defense factors (2026) ----------------
def build_def_factors(yr=CUR):
    d = D[D.season == yr]
    tp = d.groupby(['game_id', 'team', 'opponent_team', 'position'])[['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds']].sum().reset_index()
    out = []
    for pos in POS:
        t = tp[tp.position == pos]
        for stat in ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions', 'rush_rec_tds']:
            tot = t.groupby('team')[stat].agg(['sum', 'count'])
            for dfn, g in t.groupby('opponent_team'):
                allowed = g[stat].sum(); exp = 0
                for _, r in g.iterrows():
                    s_, c_ = tot.loc[r.team]
                    exp += (s_ - r[stat]) / max(c_ - 1, 1)
                n = len(g); raw = allowed / exp if exp > 0 else 1
                out.append(dict(defense=dfn, position=pos, stat=stat, n=n, allowed_pg=allowed / n, raw=raw, factor=(n * raw + 3) / (n + 3)))
    F = pd.DataFrame(out)
    F['rank_tough'] = F.groupby(['position', 'stat']).factor.rank(method='min')
    return F
DF = build_def_factors()
def dfac(defense, pos, stat):
    r = DF[(DF.defense == defense) & (DF.position == pos) & (DF.stat == stat)]
    return (float(r.factor.iloc[0]), int(r.rank_tough.iloc[0])) if len(r) else (1.0, 16)

def sos(player_id, stat, side, line, opp):
    dec, k, pw, ms, sc, cv, sdw, med = MS[stat]
    h = D[(D.player_id == player_id) & (D.season == CUR)]
    pos = h.position.iloc[-1]
    adj = [r[stat] / dfac(r.opponent_team, pos, stat)[0] for _, r in h.iterrows()]
    f_opp = dfac(opp, pos, stat)[0]
    proj = sc * np.mean(adj) * f_opp
    v = D[D.player_id == player_id].tail(10)[stat].values.astype(float)
    sd = max(0.5, np.sqrt(sdw * np.std(v, ddof=1) ** 2 + (1 - sdw) * (cv * proj) ** 2))
    p_over = 1 - norm.cdf(line, proj * med, sd)
    return dict(proj=proj, p=p_over if side == 'Over' else 1 - p_over)

# ---------------- depth roles ----------------
def build_roles(yr=CUR):
    d = D[D.season == yr].copy()
    d['use'] = np.where(d.position == 'QB', d.attempts, np.where(d.position == 'RB', d.carries + d.targets, d.targets))
    d = d.sort_values(['team', 'week'])
    d['cum_use'] = d.groupby(['team', 'player_id']).use.cumsum()
    d['cum_g'] = d.groupby(['team', 'player_id']).cumcount() + 1
    d['rate'] = 0.5 * d.cum_use / d.cum_g + 0.5 * d.use
    d['rk'] = d.groupby(['game_id', 'team', 'position']).rate.rank(ascending=False, method='first').astype(int)
    d['role'] = d.position + d.rk.astype(str)
    return d
RD = build_roles()
def role_factors():
    d = RD[RD.role.isin(['QB1', 'RB1', 'RB2', 'WR1', 'WR2', 'WR3', 'TE1'])]
    out = []
    for stat in ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']:
        lg = d.groupby('role')[stat].mean()
        for (dfn, role), g in d.groupby(['opponent_team', 'role']):
            out.append(dict(defense=dfn, role=role, stat=stat, allowed_pg=g[stat].mean(), league_pg=lg[role], n=len(g)))
    R = pd.DataFrame(out)
    R = R[R.league_pg > 0].copy()
    R['factor'] = (R.n * R.allowed_pg / R.league_pg + 3) / (R.n + 3)
    R['rank_tough'] = R.groupby(['role', 'stat']).factor.rank(method='min').astype(int)
    return R
RF = role_factors()

def current_role(player_id):
    r = RD[RD.player_id == player_id].sort_values('week')
    return r.role.iloc[-1] if len(r) else ''

def evaluate(player_id, stat, side, line, opp):
    h = D[D.player_id == player_id]; h26 = h[h.season == CUR]
    v26 = h26[stat].values; l10 = h.tail(10)[stat].values
    hit = (lambda v: int(((v > line) if side == 'Over' else (v < line)).sum()))
    dm = dash(player_id, stat, side, line, opp); sm = sos(player_id, stat, side, line, opp)
    pos = h.position.iloc[-1]
    model = 0.35 * dm['p'] + 0.25 * sm['p'] + 0.2 * hit(v26) / len(v26) + 0.2 * hit(l10) / len(l10)
    f, rk = dfac(opp, pos, stat)
    return dict(player_id=player_id, player=h.player.iloc[-1], team=h.team.iloc[-1], pos=pos, stat=stat, side=side, line=line, opp=opp,
                avg=float(np.mean(v26)), games=len(v26), hits=hit(v26), l10_hits=hit(l10), l10_n=len(l10), dash=dm['p'], sos=sm['p'],
                dash_proj=dm['proj'], sos_proj=sm['proj'], model=model, opp_factor=f, opp_rank=rk, role=current_role(player_id),
                weeks=h26.week.tolist(), vals=v26.tolist(), opps=h26.opponent_team.tolist())
