# executed inside build_mnf13.py (uses wb, put, hdr, fonts, fills, WEEKS)
from scipy.stats import poisson as _po, norm as _no
_d = pd.read_pickle('/home/claude/nfl/mnf13_def.pkl'); DEF, LGD = _d['DEF'], _d['L']; PTS, LGP = _d['pts'], _d['lg_pts']
wk_of = lambda gid: int(gid.split('_')[1])
_P = pd.read_csv(DL + 'play_by_play_2026.csv.gz', usecols=['game_id', 'season_type', 'passer_player_name', 'interception'], low_memory=False)
_P = _P[_P.season_type == 'REG']
qbint = {q: _P[_P.passer_player_name == q].groupby('game_id').interception.sum() for q in ('D.Prescott', 'S.Darnold')}
qbint = {q: {wk_of(g): int(v) for g, v in s.items()} for q, s in qbint.items()}
_G = pd.read_csv(DL + 'games.csv'); _G = _G[(_G.season == 2026) & (_G.game_type == 'REG') & _G.result.notna()]
def team_pts(t):
    out = {}
    for _, g in _G.iterrows():
        if g.home_team == t: out[g.week] = int(g.home_score)
        elif g.away_team == t: out[g.week] = int(g.away_score)
    return out
def wkmap(t, key): return {wk_of(g): v for g, v in zip(DEF[t]['gid'], DEF[t][key])}
last4 = lambda t, k: float(np.mean(DEF[t][k][-4:]))

wdl = wb.create_sheet('Defensive Lines', 3)
wdl['A1'] = 'DAL @ SEA: defensive betting lines (team totals, sacks, interceptions, takeaways, D/ST TD, defender props)'; wdl['A1'].font = TITLE
wdl['A2'] = 'Yellow = inputs (lines, odds, model settings). Model P is live: change a line or expectation and it recalculates. Rank 1 = toughest. Weekly results from column Q (green = bet side hit).'; wdl['A2'].font = NOTE
H = ['Market', 'Defense', 'Bet', 'Side', 'Line', 'Model Expectation', 'Dist.', 'Model P(Side)', 'Fair Odds', 'Book Odds', 'Book Implied', 'Edge', 'Verdict', 'Basis', 'Why (for and against)', ''] + [f'Wk {w}' for w in WEEKS]
hdr(wdl, 4, H, [24, 8, 30, 7, 7, 10, 8, 9, 9, 9, 9, 8, 14, 44, 70, 2] + [6] * len(WEEKS)); wdl.row_dimensions[4].height = 40
put(wdl, 3, 14, 'Team-points SD (yellow):', BOLD); put(wdl, 3, 15, 9.5, BLUE, '0.0', YEL, CEN)

proj = lambda off, de: 0.5 * (PTS[off]['scored'] + (PTS[de]['allowed'] - LGP)) + 0.5 * {'SEA': 29.0, 'DAL': 22.5}[off]
lam_sk = {'DAL': (0.4 * DEF['DAL']['sacks'] + 0.2 * last4('DAL', 'sacks_wk') + 0.4 * DEF['DAL']['opp_sk_allowed']) * 1.05,
          'SEA': (0.4 * DEF['SEA']['sacks'] + 0.2 * last4('SEA', 'sacks_wk') + 0.4 * DEF['SEA']['opp_sk_allowed']) * 1.05}
lam_int = {'Darnold': 0.5 * 1.375 * (DEF['DAL']['ints'] / LGD['ints']) ** 0.5 + 0.5 * (1.375 + DEF['DAL']['ints']) / 2,
           'Prescott': 0.5 * 0.583 * (DEF['SEA']['ints'] / LGD['ints']) ** 0.5 + 0.5 * (0.583 + DEF['SEA']['ints']) / 2}
lam_tk = {'SEA': 0.5 * DEF['SEA']['take'] + 0.5 * DEF['SEA']['opp_give'], 'DAL': 0.5 * DEF['DAL']['take'] + 0.5 * DEF['DAL']['opp_give']}
dst = 0.078 * ((DEF['DAL']['opp_give'] / LGD['tk']) * (DEF['DAL']['take'] / LGD['tk'])) ** 0.5 + 0.078 * ((DEF['SEA']['opp_give'] / LGD['tk']) * (DEF['SEA']['take'] / LGD['tk'])) ** 0.5
emp = lambda vals, line, side: ((sum((v > line) if side == 'Over' else (v < line) for v in vals) + 1) / (len(vals) + 2))
dint = list(qbint['S.Darnold'].values()); pint = list(qbint['D.Prescott'].values())
# (market, defense, bet, side, line, expectation, dist, odds, basis, why, weekly dict, blend_emp)
TEAM = [
 ('Team total (pts allowed)', 'SEA', 'DAL team total', 'Over', 22.5, proj('DAL', 'SEA'), 'Normal', None,
  f"50% opponent-adjusted (DAL scores {PTS['DAL']['scored']:.1f}; SEA allows {PTS['SEA']['allowed']:.1f} vs league {LGP:.1f}) + 50% market implied 22.5",
  'FOR: DAL has scored 31.3 a game and Lamb\'s volume is intact. AGAINST: SEA allows only 17.7 (top-5 scoring D) and DAL is missing a TE, two WRs and two guards. Lean only; check your line.', team_pts('DAL'), None),
 ('Team total (pts allowed)', 'DAL', 'SEA team total', 'Under', 29.5, proj('SEA', 'DAL'), 'Normal', 105,
  f"50% opponent-adjusted (SEA scores {PTS['SEA']['scored']:.1f}; DAL allows {PTS['DAL']['allowed']:.1f}) + 50% market implied 29.0",
  'FOR: SEA has scored 30+ in few games (21.8 avg) and has 2 OL starters and RB Price out; the Over -125 is the popular side. AGAINST: DAL allows 38.3 a game over its last stretch and is 31st vs the run. Under price estimated from Over -125: confirm.', team_pts('SEA'), None),
 ('Team sacks', 'DAL', 'DAL defense sacks', 'Over', 2.5, lam_sk['DAL'], 'Poisson', None,
  f"0.4 DAL sacks/g ({DEF['DAL']['sacks']:.2f}) + 0.2 last 4 ({last4('DAL','sacks_wk'):.2f}) + 0.4 SEA sacks allowed/g ({DEF['DAL']['opp_sk_allowed']:.2f}); x1.05 for SEA OL injuries",
  'FOR: 5, 5, 5 sacks in three of the last four games; Quinnen Williams has 9; SEA without RT Lucas and G Bradford and allows 2.8/g. AGAINST: DT Overton out; Darnold can escape (scrambles).', wkmap('DAL', 'sacks_wk'), None),
 ('Team sacks', 'SEA', 'SEA defense sacks', 'Under', 2.5, lam_sk['SEA'], 'Poisson', None,
  f"0.4 SEA sacks/g ({DEF['SEA']['sacks']:.2f}) + 0.2 last 4 ({last4('SEA','sacks_wk'):.2f}) + 0.4 DAL sacks allowed/g ({DEF['SEA']['opp_sk_allowed']:.2f}); x1.05 for DAL G injuries",
  'FOR: Prescott takes only 1.5 sacks a game (quick release); DT Reed out. AGAINST: DAL missing guards Bass and Booker; SEA had 6 in Wk 11; DAL may throw 37+ times trailing.', wkmap('SEA', 'sacks_wk'), None),
 ('Interceptions (QB)', 'DAL', 'Sam Darnold INTs', 'Under', 1.5, lam_int['Darnold'], 'Poisson', 115,
  f"Poisson lambda = blend of Darnold's 1.38 INT/g and DAL's 0.42 INTs/g (league 0.75); final = 60% Poisson + 40% his shrunk hit rate",
  'FOR: DAL has only 5 INTs all season (0.42/g, 3rd fewest); SEA as a favourite should lean on Charbonnet. AGAINST: Darnold has 11 INTs in 8 starts and threw 2 in four of them; SI picks Over 1.5 at -141 (Under price estimated: confirm).', qbint['S.Darnold'], (dint, 'Under')),
 ('Interceptions (QB)', 'SEA', 'Dak Prescott INTs', 'Under', 0.5, lam_int['Prescott'], 'Poisson', 120,
  f"Poisson lambda = blend of Prescott's 0.58 INT/g and SEA's 0.82 INTs/g; final = 60% Poisson + 40% shrunk hit rate",
  'FOR: no INT in 7 of 12 games; book Over 0.5 at -145 overprices it. AGAINST: SEA is a top pass defense and DAL will throw a lot trailing. Under price estimated from Over -145: confirm.', qbint['D.Prescott'], (pint, 'Under')),
 ('Takeaways', 'DAL', 'DAL defense takeaways', 'Under', 1.5, lam_tk['DAL'], 'Poisson', None,
  f"0.5 DAL takeaways/g ({DEF['DAL']['take']:.2f}) + 0.5 SEA giveaways/g ({DEF['DAL']['opp_give']:.2f})",
  'FOR: DAL has 10 takeaways in 12 games. AGAINST: SEA gives it away 1.8 times a game (Darnold).', wkmap('DAL', 'take_wk'), None),
 ('Takeaways', 'SEA', 'SEA defense takeaways', 'Under', 1.5, lam_tk['SEA'], 'Poisson', None,
  f"0.5 SEA takeaways/g ({DEF['SEA']['take']:.2f}) + 0.5 DAL giveaways/g ({DEF['SEA']['opp_give']:.2f})",
  'FOR: DAL has only 12 giveaways all year; SEA had 0 or 1 in 7 of the last 8. AGAINST: SEA had 3 in two early games.', wkmap('SEA', 'take_wk'), None),
 ('Defensive / ST TD', 'Both', 'Any D/ST TD in the game', 'No', 0.5, dst, 'Poisson', None,
  'League 0.078 D/ST TDs per team-game, scaled by each defense\'s takeaway rate and the opposing offense\'s giveaway rate',
  'Neither team has a D/ST TD this year. Yes is usually +500 to +600 (14-17%): model 13% (fair about +670), so Yes is not worth it; No is too short to bet.', {}, None),
]
r = 5
for (mk, dfn, bet, side, line, ex, dist, odds, basis, why, wk, empb) in TEAM:
    put(wdl, r, 1, mk, BOLD); put(wdl, r, 2, dfn, align=CEN); put(wdl, r, 3, bet); put(wdl, r, 4, side, align=CEN)
    put(wdl, r, 5, line, BLUE, '0.0', YEL, CEN); put(wdl, r, 6, round(float(ex), 3), BLUE, '0.00', YEL, CEN); put(wdl, r, 7, dist, align=CEN)
    if dist == 'Normal':
        pov = f'(1-NORMDIST(E{r},F{r},$O$3,TRUE))'
    else:
        pov = f'(1-POISSON(INT(E{r}),F{r},TRUE))'
    if empb:
        vals, s_ = empb; e_over = emp(vals, line, 'Over')
        pov = f'(0.6*{pov}+0.4*{e_over:.4f})'
    put(wdl, r, 8, f'=IF(OR(D{r}="Over",D{r}="Yes"),{pov},1-{pov})', BLACK, '0.0%', align=CEN)
    put(wdl, r, 9, f'=IF(H{r}>=0.5,-100*H{r}/(1-H{r}),100*(1-H{r})/H{r})', BLACK, '+0;-0', align=CEN)
    put(wdl, r, 10, odds, BLUE, '+0;-0', YEL, CEN)
    put(wdl, r, 11, f'=IF(ISNUMBER(J{r}),IF(J{r}>0,100/(J{r}+100),-J{r}/(-J{r}+100)),"")', BLACK, '0.0%', align=CEN)
    put(wdl, r, 12, f'=IF(ISNUMBER(K{r}),H{r}-K{r},"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wdl, r, 13, f'=IF(ISNUMBER(L{r}),IF(L{r}>0.03,"BET",IF(L{r}>0,"LEAN","PASS")),IF(H{r}>=0.6,"Strong (need price)",IF(H{r}>=0.55,"Lean (need price)","PASS")))', BLACK, align=CEN)
    put(wdl, r, 14, basis); put(wdl, r, 15, why)
    for k, w in enumerate(WEEKS):
        v = wk.get(w, '-') if wk else '-'
        put(wdl, r, 17 + k, v, BLUE, '0', align=CEN)
    wdl.row_dimensions[r].height = 75; r += 1
t_last = r - 1
a, b = L(17), L(16 + len(WEEKS))
wdl.conditional_formatting.add(f'{a}5:{b}{t_last}', FormulaRule(formula=[f'AND(ISNUMBER({a}5),IF($D5="Over",{a}5>$E5,{a}5<$E5))'], fill=GF))
wdl.conditional_formatting.add(f'{a}5:{b}{t_last}', FormulaRule(formula=[f'AND(ISNUMBER({a}5),IF($D5="Over",{a}5<$E5,{a}5>$E5))'], fill=RF_))

# ---------------- individual defenders ----------------
r += 1
wdl.cell(row=r, column=1, value='Individual defender props (2026 logs; guardrail lines, enter your book price)').font = BOLD; r += 1
H2 = ['Player', 'Team', 'Prop', 'Side', 'Line', '2026 Avg', 'Games', '2026 Hit', 'Last-6 Hit', 'Base % (shrunk)', 'Matchup Adj', 'Final %', 'Fair Odds', 'Book Odds', 'Edge / Why', ''] + [f'Wk {w}' for w in WEEKS]
for i, h in enumerate(H2, 1):
    c = wdl.cell(row=r, column=i, value=h); c.fill = HF; c.font = HFont; c.alignment = CEN; c.border = BOX
r += 1; d0 = r
S2 = pd.read_csv(DL + 'stats_player_week_2026.csv', low_memory=False); S2 = S2[S2.season_type == 'REG']
S2['tkl'] = S2.def_tackles_solo.fillna(0) + S2.def_tackle_assists.fillna(0); S2['sk'] = S2.def_sacks.fillna(0)
DP = [('Ernest Jones', 'tkl', 'Tackles + Assists', 8.5, 0.0, 'SEA LB, 9.8 a game; DAL throws a lot short to Lamb and the backs. Check the posted line (often 8.5-9.5).'),
      ('Caleb Downs', 'tkl', 'Tackles + Assists', 6.5, 0.02, 'DAL S, team leader (77 total); SEA runs a lot with Charbonnet vs DAL\'s 31st-ranked run D, so the safety cleans up (+0.02).'),
      ('Drake Thomas', 'tkl', 'Tackles + Assists', 5.5, 0.0, 'SEA LB, 6.3 a game in 9 games.'),
      ('Devon Witherspoon', 'tkl', 'Tackles + Assists', 5.5, 0.0, 'SEA CB, 5.8 a game; tackles after catches vs a pass-heavy DAL script.'),
      ('Quinnen Williams', 'sk', 'Sacks', 0.5, 0.03, 'DAL DT, 9 sacks and 13 QB hits; SEA missing RT Lucas and G Bradford (+0.03). Practised fully (ribs/back).'),
      ('Donovan Ezeiruaku', 'sk', 'Sacks', 0.5, 0.02, 'DAL edge, 4 sacks in 10 games; benefits from the SEA OL injuries (+0.02).'),
      ('Rashan Gary', 'sk', 'Sacks', 0.5, 0.02, 'DAL edge, 3 sacks and 10 QB hits.'),
      ('Derick Hall', 'sk', 'Sacks', 0.5, -0.01, 'SEA edge, 5 sacks and 13 QB hits; DAL allows only 1.5 sacks a game (Prescott\'s quick release), partly offset by DAL\'s missing guards.'),
      ('Byron Murphy II', 'sk', 'Sacks', 0.5, 0.0, 'SEA DT, 5 sacks; faces DAL backup guards (Bass out, Booker questionable).'),
      ('Leonard Williams', 'sk', 'Sacks', 0.5, -0.01, 'SEA DL, 3 sacks and 11 QB hits (stinger, full practice).')]
for (nm, key, lab, line, adj, why) in DP:
    h = S2[S2.player_display_name == nm].sort_values('week')
    if not len(h): continue
    v = h[key].values; n = len(v); ov = int((v > line).sum()); l6 = h.tail(6)[key].values; o6 = int((l6 > line).sum())
    side = 'Over' if (ov + 2) / (n + 4) >= 0.5 else 'Under'
    hit = ov if side == 'Over' else n - ov; hit6 = o6 if side == 'Over' else len(l6) - o6
    put(wdl, r, 1, nm); put(wdl, r, 2, h.team.iloc[-1], align=CEN); put(wdl, r, 3, lab); put(wdl, r, 4, side, align=CEN)
    put(wdl, r, 5, line, BLUE, '0.0', YEL, CEN); put(wdl, r, 6, round(float(v.mean()), 2), fmt='0.00', align=CEN); put(wdl, r, 7, n, align=CEN)
    put(wdl, r, 8, hit, align=CEN); put(wdl, r, 9, f'{hit6}/{len(l6)}', align=CEN)
    put(wdl, r, 10, f'=0.5*(H{r}+2)/(G{r}+4)+0.5*({hit6}+2)/({len(l6)}+4)', BLACK, '0.0%', align=CEN)
    a_ = adj if side == 'Over' else -adj
    put(wdl, r, 11, a_, BLUE, '+0.00;-0.00;0.00', YEL, CEN); put(wdl, r, 12, f'=J{r}+K{r}', BLACK, '0.0%', align=CEN)
    put(wdl, r, 13, f'=IF(L{r}>=0.5,-100*L{r}/(1-L{r}),100*(1-L{r})/L{r})', BLACK, '+0;-0', align=CEN)
    put(wdl, r, 14, None, BLUE, '+0;-0', YEL, CEN); put(wdl, r, 15, why)
    wk = dict(zip(h.week, v))
    for k, w in enumerate(WEEKS):
        x = wk.get(w, '-'); put(wdl, r, 17 + k, float(x) if x != '-' else x, BLUE, '0.#', align=CEN)
    wdl.row_dimensions[r].height = 42; r += 1
d1 = r - 1
wdl.conditional_formatting.add(f'{a}{d0}:{b}{d1}', FormulaRule(formula=[f'AND(ISNUMBER({a}{d0}),IF($D{d0}="Over",{a}{d0}>$E{d0},{a}{d0}<$E{d0}))'], fill=GF))
wdl.conditional_formatting.add(f'{a}{d0}:{b}{d1}', FormulaRule(formula=[f'AND(ISNUMBER({a}{d0}),IF($D{d0}="Over",{a}{d0}<$E{d0},{a}{d0}>$E{d0}))'], fill=RF_))
wdl.conditional_formatting.add(f'L5:L{t_last}', CellIsRule(operator='greaterThan', formula=['0'], fill=GF))
wdl.conditional_formatting.add(f'L5:L{t_last}', CellIsRule(operator='lessThan', formula=['0'], fill=RF_))
wdl.cell(row=r + 1, column=1, value='Team weekly columns: points scored by the offense facing this defense (team totals), sacks / takeaways by this defense, INTs thrown by the QB. Sacks lines at most books are 2.5; check yours.').font = NOTE
wdl.freeze_panes = 'D5'
