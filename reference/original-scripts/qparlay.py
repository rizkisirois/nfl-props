import pandas as pd, numpy as np, pickle
DL = '/home/claude/nfl/dl/'
cols = ['game_id', 'season', 'season_type', 'week', 'qtr', 'posteam', 'defteam', 'rusher_player_id', 'receiver_player_id',
        'rushing_yards', 'receiving_yards', 'complete_pass', 'two_point_attempt']
P = pd.concat([pd.read_csv(DL + f'play_by_play_{y}.csv.gz', usecols=cols, low_memory=False) for y in (2025, 2026)])
P = P[(P.season_type == 'REG') & (P.qtr <= 4) & (P.two_point_attempt != 1)]
S = pd.concat([pd.read_csv(DL + f'stats_player_week_{y}.csv', low_memory=False) for y in (2025, 2026)])
S = S[S.season_type == 'REG']
G = pd.read_csv(DL + 'games.csv'); G = G[G.season.isin([2025, 2026])]

# per player-game-quarter yards
ru = P[P.rusher_player_id.notna()].groupby(['game_id', 'season', 'week', 'posteam', 'defteam', 'rusher_player_id', 'qtr']).rushing_yards.sum()
ru.index.names = ['game_id', 'season', 'week', 'team', 'opp', 'pid', 'qtr']
re = P[P.receiver_player_id.notna() & (P.complete_pass == 1)].groupby(['game_id', 'season', 'week', 'posteam', 'defteam', 'receiver_player_id', 'qtr']).receiving_yards.sum()
re.index.names = ru.index.names
def wide(s, stat):
    w = s.unstack('qtr').reindex(columns=[1, 2, 3, 4]).fillna(0)
    w.columns = ['Q1', 'Q2', 'Q3', 'Q4']; w = w.reset_index(); w['stat'] = stat; return w
Q = pd.concat([wide(ru, 'rushing_yards'), wide(re, 'receiving_yards')])

# lead roles per team-game: RB1 = most carries among RBs, WR1 = most targets among WRs
S['game_key'] = S.season.astype(str) + '_' + S.week.astype(str) + '_' + S.team
rb = S[S.position == 'RB'].sort_values('carries', ascending=False).drop_duplicates('game_key')
wr = S[S.position == 'WR'].sort_values('targets', ascending=False).drop_duplicates('game_key')
Q['game_key'] = Q.season.astype(str) + '_' + Q.week.astype(str) + '_' + Q.team
lead = {'rushing_yards': set(zip(rb.game_key, rb.player_id)), 'receiving_yards': set(zip(wr.game_key, wr.player_id))}
Q['lead'] = [(k, p) in lead[s] for k, p, s in zip(Q.game_key, Q.pid, Q.stat)]
QS = ['Q1', 'Q2', 'Q3', 'Q4']
Q['n10'] = (Q[QS] >= 10).sum(axis=1); Q['all4'] = Q.n10 == 4; Q['total'] = Q[QS].sum(axis=1)

# pregame spread for each team-game (positive = team favoured)
sp = {}
for _, g in G.iterrows():
    sp[(g.game_id, g.home_team)] = g.spread_line; sp[(g.game_id, g.away_team)] = -g.spread_line
Q['team_spread'] = [sp.get((g, t), np.nan) for g, t in zip(Q.game_id, Q.team)]

LEAD = Q[Q.lead]
league = {s: {q: (LEAD[LEAD.stat == s][q] >= 10).mean() for q in QS} for s in lead}
league_all4 = {s: LEAD[LEAD.stat == s].all4.mean() for s in lead}
league_qmean = {s: LEAD[LEAD.stat == s][QS].stack().mean() for s in lead}

# within-player quarter dependence: actual all-4 count / product of own quarter rates
corr = {}
for s in lead:
    act = pred = 0
    for pid, g in LEAD[LEAD.stat == s].groupby('pid'):
        if len(g) < 6: continue
        pr = np.prod([(g[q] >= 10).mean() for q in QS]); pred += pr * len(g); act += g.all4.sum()
    corr[s] = act / pred
# Q4 script effect: lead-role Q4 >=10 rate by pregame spread bucket
def bucket(x): return 'fav 3+' if x >= 3 else ('dog 3+' if x <= -3 else 'close')
LEAD = LEAD.assign(bk=LEAD.team_spread.map(lambda x: bucket(x) if pd.notna(x) else 'close'))
q4script = {s: (LEAD[LEAD.stat == s].groupby('bk').Q4.apply(lambda v: (v >= 10).mean()) / league[s]['Q4']).to_dict() for s in lead}
# opponent pair dependence: both lead players in the same game (opposite teams) hitting all 4
pair = {}
for s in lead:
    L = LEAD[LEAD.stat == s][['game_id', 'team', 'all4']]
    m = L.merge(L, on='game_id'); m = m[m.team_x < m.team_y]
    obs = (m.all4_x & m.all4_y).sum(); exp = m.all4_x.mean() * m.all4_y.mean() * len(m)
    pair[s] = (obs + 5) / (exp + 5); pair[s + '_n'] = len(m); pair[s + '_obs'] = int(obs); pair[s + '_exp'] = exp; pair[s + '_raw'] = obs / exp
# defense: per-quarter yards allowed to opposing lead role vs league, 2026 only, shrunk
D26 = LEAD[LEAD.season == 2026]
deff = {}
for s in lead:
    lm = D26[D26.stat == s][QS].stack().mean()
    for d, g in D26[D26.stat == s].groupby('opp'):
        n = len(g); raw = g[QS].stack().mean() / lm
        deff[(d, s)] = dict(n=n, raw=raw, f=(n * raw + 3) / (n + 3), rate=(g[QS] >= 10).stack().mean(),
                            q=[(g[q] >= 10).mean() for q in QS], qy=[g[q].mean() for q in QS], all4=g.all4.mean())
    deff[('LEAGUE', s)] = dict(rate=(D26[D26.stat == s][QS] >= 10).stack().mean(), q=[(D26[D26.stat == s][q] >= 10).mean() for q in QS],
                               qy=[D26[D26.stat == s][q].mean() for q in QS], all4=D26[D26.stat == s].all4.mean())

LEGS = [('Bucky Irving & Omarion Hampton: each 10+ rushing yds in each quarter', 'rushing_yards', 900, 'LAC @ TB', 'Sun 1:00 PM',
         [('Bucky Irving', '00-0039361', 'TB', 'LAC', 6.0), ('Omarion Hampton', '00-0040666', 'LAC', 'TB', -6.0)]),
        ('Bijan Robinson & Jahmyr Gibbs: each 10+ rushing yds in each quarter', 'rushing_yards', 430, 'DET @ ATL', 'Sun 1:00 PM',
         [('Bijan Robinson', '00-0038542', 'ATL', 'DET', -4.5), ('Jahmyr Gibbs', '00-0039139', 'DET', 'ATL', 4.5)]),
        ('CeeDee Lamb & Jaxon Smith-Njigba: each 10+ receiving yds in each quarter', 'receiving_yards', 800, 'DAL @ SEA', 'Mon 8:15 PM',
         [('CeeDee Lamb', '00-0036358', 'DAL', 'SEA', -6.5), ('Jaxon Smith-Njigba', '00-0038543', 'SEA', 'DAL', 6.5)])]

PL = {}
for leg, stat, odds, game, kick, players in LEGS:
    for name, pid, team, opp, spread in players:
        g = Q[(Q.pid == pid) & (Q.stat == stat)].sort_values(['season', 'week'])
        # include games the player appeared in with 0 in the stat (stats file)
        apps = S[(S.player_id == pid)][['season', 'week', 'opponent_team', 'team']]
        g = apps.merge(g, on=['season', 'week'], how='left', suffixes=('', '_q'))
        g[QS] = g[QS].fillna(0); g['opp'] = g.opponent_team; g['n10'] = (g[QS] >= 10).sum(axis=1); g['all4'] = g.n10 == 4; g['total'] = g[QS].sum(axis=1)
        g26 = g[g.season == 2026]
        f = deff[(opp, stat)]['f']
        bk = bucket(spread); sc4 = q4script[stat].get(bk, 1.0)
        pq = []
        for i, q in enumerate(QS):
            v = g26[q].values; n = len(v)
            hits = (v * f >= 10).sum()            # matchup-scaled hit count
            p = (hits + 4 * league[stat][q]) / (n + 4)   # shrink toward league lead-role rate
            if q == 'Q4': p = min(0.97, p * sc4)
            pq.append(p)
        p_model = min(0.95, np.prod(pq) * corr[stat])
        emp26 = g26.all4.mean(); emp_all = g.all4.mean(); l10 = g.tail(10).all4.mean()
        p_emp = (g26.all4.sum() + 4 * league_all4[stat]) / (len(g26) + 4)
        p_final = 0.5 * p_model + 0.5 * p_emp
        PL[name] = dict(name=name, pid=pid, team=team, opp=opp, stat=stat, spread=spread, games26=len(g26), games_all=len(g),
                        q_raw=[(g26[q] >= 10).mean() for q in QS], q_avg=[g26[q].mean() for q in QS], q_med=[g26[q].median() for q in QS],
                        pq=pq, f=f, sc4=sc4, bk=bk, p_model=p_model, emp26=emp26, emp_all=emp_all, l10=l10, p_emp=p_emp, p=p_final,
                        n10_dist=g26.n10.value_counts().reindex(range(5), fill_value=0).tolist(), log=g)
LEGP = []
for leg, stat, odds, game, kick, players in LEGS:
    a, b = [PL[x[0]] for x in players]
    p = a['p'] * b['p'] * pair[stat]
    LEGP.append(dict(leg=leg, stat=stat, odds=odds, game=game, kick=kick, a=a['name'], b=b['name'], pa=a['p'], pb=b['p'], pair=pair[stat], p=p))
pickle.dump(dict(PL=PL, LEGP=LEGP, league=league, league_all4=league_all4, corr=corr, q4script=q4script, pair=pair, deff=deff,
                 league_qmean=league_qmean), open('/home/claude/nfl/qparlay.pkl', 'wb'))
print('corr', corr); print('pair', pair); print('q4script', q4script); print('league', league, league_all4)
for n, x in PL.items():
    print(f"{n:20s} g26={x['games26']} raw={np.round(x['q_raw'],2)} avg={np.round(x['q_avg'],1)} f={x['f']:.2f} {x['bk']} sc4={x['sc4']:.2f} pq={np.round(x['pq'],2)} model={x['p_model']:.3f} emp26={x['emp26']:.2f} empAll={x['emp_all']:.2f} l10={x['l10']:.2f} pemp={x['p_emp']:.3f} P={x['p']:.3f} dist={x['n10_dist']}")
tot = 1
for l in LEGP:
    tot *= l['p']; print(l['a'], l['b'], round(l['p'], 4), 'book', round(100 / (l['odds'] + 100), 4))
print('parlay', tot, 'book', 100 / 47700)
