import sys; sys.path.insert(0, '/home/claude/nfl')
from engine import *
from picks_mnf14 import PICKS, Q1, WEATHER, INJ, PAR, SOURCES, TDPRICE, SADJ, SWHY
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule
from openpyxl.utils import get_column_letter as L
OUT = '/home/claude/nfl/PIT-JAX_MNF_Wk14_Props.xlsx'
AR = 'Arial'
TITLE = Font(name=AR, bold=True, size=14, color='1F3864'); NOTE = Font(name=AR, italic=True, size=9, color='595959')
BOLD = Font(name=AR, bold=True, size=10); BLUE = Font(name=AR, size=10, color='0000FF'); BLACK = Font(name=AR, size=10); GREEN = Font(name=AR, size=10, color='008000')
SEC = Font(name=AR, bold=True, size=11, color='FFFFFF')
HF = PatternFill('solid', fgColor='1F3864'); HFont = Font(name=AR, bold=True, color='FFFFFF', size=10); YEL = PatternFill('solid', fgColor='FFF2CC')
TOPF = PatternFill('solid', fgColor='2E7D32'); PASSF = PatternFill('solid', fgColor='7F7F7F'); GREYF = PatternFill('solid', fgColor='F2F2F2')
GF = PatternFill('solid', fgColor='C6EFCE'); RF_ = PatternFill('solid', fgColor='FFC7CE')
thin = Side(style='thin', color='BFBFBF'); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
CEN = Alignment(horizontal='center', vertical='center', wrap_text=True); WRAP = Alignment(vertical='top', wrap_text=True)
STATNAME = {'receptions': 'Receptions', 'receiving_yards': 'Receiving Yards', 'rushing_yards': 'Rushing Yards', 'passing_yards': 'Passing Yards'}
def hdr(ws, row, H, W=None):
    for i, h in enumerate(H, 1):
        c = ws.cell(row=row, column=i, value=h); c.fill = HF; c.font = HFont; c.alignment = CEN; c.border = BOX
    if W:
        for i, w in enumerate(W, 1): ws.column_dimensions[L(i)].width = w
def put(ws, r, c, v, font=BLUE, fmt=None, fill=None, align=WRAP):
    cell = ws.cell(row=r, column=c, value=v); cell.font = font; cell.border = BOX; cell.alignment = align
    if fmt: cell.number_format = fmt
    if fill: cell.fill = fill
    return cell
def section(ws, r, text, ncol, fill):
    for c in range(1, ncol + 1): ws.cell(row=r, column=c).fill = fill
    ws.cell(row=r, column=1, value=text).font = SEC
WEEKS = list(range(1, 14))
TW = D[D.season == CUR].groupby('team').week.apply(set).to_dict()
QBW = {'PIT': [12, 13], 'JAX': [12, 13]}
GAME = 'PIT @ JAX'; KICK = 'Mon 8:15 PM'
M = "'Method & Notes'!"

wb = Workbook()
# ---------------- Method & Notes ----------------
wm = wb.active; wm.title = 'Method & Notes'
wm['A1'] = 'Method & Notes: Monday Night Football Week 14, PIT @ JAX (Mon Dec 14, 2026, 8:15 PM ET, EverBank Stadium)'; wm['A1'].font = TITLE
wm['A3'] = 'Model Score weights (edit yellow cells)'; wm['A3'].font = BOLD
for i, (lab, w) in enumerate([('Dashboard Model %', 0.35), ('SOS Model %', 0.25), ('2026 Hit %', 0.20), ('Last-10 Hit %', 0.20)]):
    put(wm, 5 + i, 1, lab, BLACK); put(wm, 5 + i, 2, w, BLUE, '0.00', YEL)
put(wm, 9, 1, 'Sum of weights (should be 1.00)', BLACK); put(wm, 9, 2, '=SUM(B5:B8)', BLACK, '0.00')
wm['A11'] = 'Verdict thresholds (edit yellow cells)'; wm['A11'].font = BOLD
put(wm, 12, 1, 'BET: edge vs book at or above', BLACK); put(wm, 12, 2, 0.04, BLUE, '0.0%', YEL)
put(wm, 13, 1, 'LEAN: edge at or above', BLACK); put(wm, 13, 2, 0.0, BLUE, '0.0%', YEL)
notes = [
 ('Game', 'PIT @ JAX, EverBank Stadium. JAX -6 to -6.5, total 37.5 (opened 40.5); implied JAX 21.75, PIT 15.75. JAX has won 8 straight home games by 17+.'),
 ('QB context', 'PIT: Mason Rudolph (starts Wks 12-13; Rodgers released). JAX: Trevor Lawrence, without WR Parker Washington for a third straight game. "Avg w/ current QB" = Wks 12-13 for both teams.'),
 ('Key injuries', 'JAX: WR Parker Washington out; RB Bhayshul Tuten questionable (trending toward playing); RB J.K. Dobbins debuts. PIT: OLB Sawyer, CBs Echols and Kent out; RB Rico Dowdle questionable.'),
 ('Weather', 'Heavy rain: 93-97% chance, about an inch overnight, gusts 17-27 mph, upper 60s. Adjustments: passing/receiving yard Overs -0.03 (Unders +0.03), receptions Overs -0.015, run game +0.01.'),
 ('Data', 'nflverse 2025-26 regular season through Week 14 Sunday (pulled Dec 14).'),
 ('Models', 'Dashboard Model % (dashboard Normal model and settings), SOS Model %. Model Score = 0.35 Dashboard + 0.25 SOS + 0.20 2026 hit % + 0.20 last-10 hit %. Final = Model Score + Matchup Adj, or the Role Estimate when entered.'),
 ('Layout', 'Top 15 Parlay Props tab first (best legs from every tab, ranked by probability), then one tab per prop type (up to 7 TOP PLAYS each, then props checked but not played), Anytime & First TD, Streaks, 1st Quarter, Parlays, Weather & Injuries.'),
 ('Guardrails applied', "No Unders where the role just grew: Meyers, Strange, Cameron (Washington out), Pittman (Rudolph's top target), Tuten (returning). Rudolph passing uses a Role Estimate because his season sample includes relief games."),
 ('Lines', 'FanDuel where found (Meyers 53.5, Lawrence 229.5, Bernard 2.5 receptions, Tuten TD +155); other posted lines from the SportsBettingDime board (book not named) and BetMGM. Guardrail lines need your FanDuel price.'),
 ('Excluded', 'Pass completions, pass attempts and rush attempts (your standing rule).'),
 ('Weekly results', 'Every prop row ends with Wk 1-14 actual results (Wk 14 shows DNP for these two teams until tonight). Green = beat the line on the bet side, red = missed.'),
 ('Streaks tab', 'Only 6 props qualify (3+ straight games at 150+ passing, 20+ rushing/receiving, 2+ receptions). Alt line anchored on the streak MINIMUM.'),
 ('TD tab', 'lambda per player (recent TD rate + inside-10 carries/targets, opponent TD factor), calibrated to implied points x 0.105. Players under 20% of snaps the last 2 games excluded.'),
]
wm['A16'] = 'Notes'; wm['A16'].font = BOLD
for i, (a, b) in enumerate(notes): put(wm, 17 + i, 1, a, BOLD); put(wm, 17 + i, 2, b, BLACK)
sr = 17 + len(notes) + 1; wm.cell(row=sr, column=1, value='Sources').font = BOLD
for i, (a, u) in enumerate(SOURCES):
    put(wm, sr + 1 + i, 1, a, BLACK); c = put(wm, sr + 1 + i, 2, u, BLUE); c.hyperlink = u
wm.column_dimensions['A'].width = 34; wm.column_dimensions['B'].width = 130

# ---------------- evaluate picks ----------------
_RD = RD[RD.role.isin(['QB1', 'RB1', 'RB2', 'WR1', 'WR2', 'WR3', 'TE1'])]
def faced(defense, role, stat):
    g = _RD[(_RD.opponent_team == defense) & (_RD.role == role)]
    base = [_RD[(_RD.team == x.team) & (_RD.role == role) & (_RD.game_id != x.game_id)][stat].mean() for _, x in g.iterrows()]
    return float(g[stat].mean()), float(np.nanmean(base)) if base else np.nan, float(_RD[_RD.role == role][stat].mean())
EV = {}
for (name, stat, side, line, adj, role_est, status, defn, why, odds, src) in PICKS:
    h = D[(D.player == name) & (D.season == CUR)]; pid = h.player_id.iloc[-1]; t = h.team.iloc[-1]; opp = 'JAX' if t == 'PIT' else 'PIT'
    e = evaluate(pid, stat, side, line, opp)
    rr = RF[(RF.defense == opp) & (RF.role == e['role']) & (RF.stat == stat)]
    qb = h[h.week.isin(QBW[t])][stat]
    al, fa, lg = faced(opp, e['role'], stat) if e['role'] in set(_RD.role) else (np.nan, np.nan, np.nan)
    e.update(team=t, opp=opp, adj=adj, role_est=role_est, status=status, defn=defn, why=why, odds=odds, src=src, qb_avg=qb.mean() if len(qb) else None,
             role_rank=int(rr.rank_tough.iloc[0]) if len(rr) else None, al=al, fa=fa, lg=lg,
             final_py=role_est if role_est is not None else e['model'] + adj)
    EV[(name, stat, side, line)] = e

H = ['Rank', 'Team', 'Player', 'Pos', 'Depth Role', 'Side', 'Line', 'Book Odds', 'Book Implied %', 'Final Score', 'Edge', 'Verdict', 'Fair Odds (US)',
     '2026 Avg', 'Avg w/ Current QB', 'Games', 'Games Hit', '2026 Hit %', 'Last-10 Hit %', 'Dashboard Model %', 'SOS Model %', 'Model Score', 'Matchup Adj', 'Role Estimate',
     'Dashboard Proj.', 'SOS Proj.', 'Opp Def Rank vs Pos (1=toughest)', 'Opp Rank vs Depth Role', 'Opp Allowed to Role /g', "Faced Offenses' Avg to Role /g", 'League Avg to Role /g',
     'Allowed vs Faced', 'Allowed vs League', 'Defense Note', 'Why (for and against)', 'Line Source / Status'] + [f'Wk {w}' for w in WEEKS]
W = [6, 6, 19, 5, 7, 7, 7, 9, 9, 9, 8, 16, 9, 8, 9, 7, 7, 8, 8, 9, 8, 8, 8, 8, 9, 8, 10, 9, 9, 11, 9, 9, 9, 22, 80, 26] + [6] * len(WEEKS)
WK0 = 37
LOC = []
def prop_tab(stat, title, note):
    ws = wb.create_sheet(STATNAME[stat])
    ws['A1'] = f'{GAME} (Mon Dec 14, 8:15 PM ET): {title}'; ws['A1'].font = TITLE
    ws['A2'] = note; ws['A2'].font = NOTE
    hdr(ws, 4, H, W); ws.row_dimensions[4].height = 52
    rows = [e for k, e in EV.items() if k[1] == stat]
    play = sorted([e for e in rows if e['status'].startswith(('BET', 'LEAN'))], key=lambda e: -e['final_py'])[:7]
    rest = sorted([e for e in rows if e not in play], key=lambda e: -e['final_py'])
    r = 5; section(ws, r, f'TOP PLAYS: {len(play)} of 7 slots (ranked by Final Score)', 36, TOPF); r += 1
    first = r
    def write(e, rank):
        nonlocal r
        LOC.append(dict(kind='prop', sheet=ws.title, row=r, e=e))
        put(ws, r, 1, rank, BLACK, align=CEN); put(ws, r, 2, e['team'], align=CEN); put(ws, r, 3, e['player'], BOLD); put(ws, r, 4, e['pos'], align=CEN)
        put(ws, r, 5, e['role'], align=CEN); put(ws, r, 6, e['side'], align=CEN); put(ws, r, 7, e['line'], fmt='0.0', align=CEN)
        put(ws, r, 8, e['odds'], BLUE, '+0;-0', YEL, CEN)
        put(ws, r, 9, f'=IF(ISNUMBER(H{r}),IF(H{r}>0,100/(H{r}+100),-H{r}/(-H{r}+100)),"")', BLACK, '0.0%', align=CEN)
        put(ws, r, 10, f'=IF(X{r}<>"",X{r},V{r}+W{r})', BOLD, '0.0%', align=CEN)
        put(ws, r, 11, f'=IF(ISNUMBER(I{r}),J{r}-I{r},"")', BLACK, '+0.0%;-0.0%', align=CEN)
        put(ws, r, 12, e['status'], BOLD, align=CEN)
        put(ws, r, 13, f'=IF(J{r}>=0.5,-100*J{r}/(1-J{r}),100*(1-J{r})/J{r})', BLACK, '+0;-0', align=CEN)
        put(ws, r, 14, round(float(e['avg']), 1), fmt='0.0', align=CEN); put(ws, r, 15, round(float(e['qb_avg']), 1) if e['qb_avg'] is not None and not pd.isna(e['qb_avg']) else '', fmt='0.0', align=CEN)
        put(ws, r, 16, e['games'], align=CEN); put(ws, r, 17, e['hits'], align=CEN)
        put(ws, r, 18, f'=IFERROR(Q{r}/P{r},"")', BLACK, '0%', align=CEN); put(ws, r, 19, round(e['l10_hits'] / e['l10_n'], 4), fmt='0%', align=CEN)
        put(ws, r, 20, round(float(e['dash']), 4), fmt='0.0%', align=CEN); put(ws, r, 21, round(float(e['sos']), 4), fmt='0.0%', align=CEN)
        put(ws, r, 22, f'={M}$B$5*T{r}+{M}$B$6*U{r}+{M}$B$7*R{r}+{M}$B$8*S{r}', GREEN, '0.0%', align=CEN)
        put(ws, r, 23, e['adj'], BLUE, '+0.000;-0.000;0.000', YEL, CEN); put(ws, r, 24, e['role_est'], BLUE, '0.0%', YEL, CEN)
        put(ws, r, 25, round(float(e['dash_proj']), 1), fmt='0.0', align=CEN); put(ws, r, 26, round(float(e['sos_proj']), 1), fmt='0.0', align=CEN)
        put(ws, r, 27, e['opp_rank'], align=CEN); put(ws, r, 28, e['role_rank'], align=CEN)
        for c, v in ((29, e['al']), (30, e['fa']), (31, e['lg'])): put(ws, r, c, None if pd.isna(v) else round(v, 1), fmt='0.0', align=CEN)
        put(ws, r, 32, f'=IFERROR(AC{r}/AD{r}-1,"")', BLACK, '+0%;-0%', align=CEN); put(ws, r, 33, f'=IFERROR(AC{r}/AE{r}-1,"")', BLACK, '+0%;-0%', align=CEN)
        put(ws, r, 34, e['defn']); put(ws, r, 35, e['why']); put(ws, r, 36, e['src'])
        wk = dict(zip(e['weeks'], e['vals']))
        for k, w in enumerate(WEEKS):
            v = wk.get(w, 'BYE' if w not in TW.get(e['team'], set()) else 'DNP')
            put(ws, r, WK0 + k, int(v) if isinstance(v, (int, float, np.integer, np.floating)) else v, BLUE, '0', align=CEN)
        ws.row_dimensions[r].height = 92; r += 1
    for i, e in enumerate(play): write(e, i + 1)
    top_last = r - 1
    if not play:
        ws.cell(row=r, column=3, value='No playable edge in this prop type.').font = BOLD; r += 1
    section(ws, r, 'CHECKED, NOT PLAYED (guardrail, price or no edge)', 36, PASSF); r += 1
    for e in rest: write(e, '-')
    last = r - 1
    a, b = L(WK0), L(WK0 + len(WEEKS) - 1)
    rng = f'{a}{first}:{b}{last}'
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND(ISNUMBER({a}{first}),IF($F{first}="Over",{a}{first}>$G{first},{a}{first}<$G{first}))'], fill=GF))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND(ISNUMBER({a}{first}),IF($F{first}="Over",{a}{first}<$G{first},{a}{first}>$G{first}))'], fill=RF_))
    ws.conditional_formatting.add(f'K{first}:K{last}', CellIsRule(operator='greaterThan', formula=['0'], fill=GF))
    ws.conditional_formatting.add(f'K{first}:K{last}', CellIsRule(operator='lessThan', formula=['0'], fill=RF_))
    for col in ('AF', 'AG'):
        ws.conditional_formatting.add(f'{col}{first}:{col}{last}', FormulaRule(formula=[f'AND(ISNUMBER({col}{first}),IF($F{first}="Over",{col}{first}>0.05,{col}{first}<-0.05))'], fill=GF))
        ws.conditional_formatting.add(f'{col}{first}:{col}{last}', FormulaRule(formula=[f'AND(ISNUMBER({col}{first}),IF($F{first}="Over",{col}{first}<-0.05,{col}{first}>0.05))'], fill=RF_))
    ws.conditional_formatting.add(f'J{first}:J{last}', ColorScaleRule(start_type='num', start_value=0.55, start_color='FFFFFF', end_type='num', end_value=0.75, end_color='63BE7B'))
    ws.freeze_panes = 'D5'
    ws.cell(row=last + 2, column=1, value='Blue = data, black = formulas, green = links to Method & Notes, yellow = inputs. Final Score = Role Estimate if entered, otherwise Model Score + Matchup Adj. Edge = Final - Book Implied.').font = NOTE
    return ws

prop_tab('passing_yards', 'Passing Yards', 'Only two QBs, so this tab can never fill 7 slots. Heavy rain: passing Overs carry -0.03. Rank 1 = toughest defense in every rank column.')
prop_tab('rushing_yards', 'Rushing Yards', 'Rush attempts excluded (your rule). Rank 1 = toughest defense.')
prop_tab('receiving_yards', 'Receiving Yards', 'Heavy rain: receiving-yard Overs -0.03 (Unders +0.03); PIT Overs also carry a -0.02 backup-QB haircut where noted. Rank 1 = toughest defense.')
prop_tab('receptions', 'Receptions', 'Rain: receptions Overs -0.015. Rank 1 = toughest defense. Edge uses the actual posted price.')

# ---------------- Anytime & First TD ----------------
T = pd.read_pickle('/home/claude/nfl/mnf14_td.pkl')
wt = wb.create_sheet('Anytime & First TD')
wt['A1'] = f'{GAME}: Anytime and First TD scorer (rushing + receiving TDs)'; wt['A1'].font = TITLE
wt['A2'] = 'lambda calibrated to implied team totals (JAX 21.75, PIT 15.75; cap 1.4). Tuten x0.85 (questionable, Dobbins debut), Rodriguez x0.6 (Tuten back). P(anytime) = 1 - e^-lambda; P(first) = lambda share x P(any TD) x 0.95. Prices: SportsBettingDime board; Tuten +155 FanDuel. Weekly TDs from column X.'; wt['A2'].font = NOTE
HT = ['Rank', 'Player', 'Team', 'Pos', '2026 Games', 'TDs', 'TD Games', 'Inside-10 Carries', 'Inside-10 Targets', 'Opp TD Factor (1 = avg)', 'lambda (calibrated)',
      'P(Anytime)', 'Anytime Odds', 'Anytime Implied', 'Anytime Edge', 'Anytime Verdict', 'P(First TD)', 'First TD Odds', 'First Implied', 'First Edge', 'First Verdict', 'Notes', ''] + [f'Wk {w}' for w in WEEKS]
hdr(wt, 4, HT, [6, 19, 6, 5, 7, 6, 7, 8, 8, 9, 9, 9, 9, 9, 9, 11, 9, 9, 9, 9, 11, 46, 2] + [6] * len(WEEKS)); wt.row_dimensions[4].height = 46
TN = {'Aaron Jones': '10 inside-10 carries; shares goal-line work with Mason.', 'Rhamondre Stevenson': 'Lead back with Henderson on IR: 12 inside-10 carries; but MIN allows RB TDs at 0.64x league.',
      'Justin Jefferson': 'NE allowed the most WR TDs in the NFL (factor 1.33); usage spike with Cousins.', 'Jordan Mason': 'MIN RB1; 8 inside-10 carries in 8 games.',
      'T.J. Hockenson': '6 inside-10 targets.', 'Jordan Addison': 'Just returned; softest matchup (NE vs WR2s), 1 TD in 8 games.', 'Cody White': 'No posted price found.',
      'Eli Raridon': 'No posted price found; TE1 with DeVito.', 'Kirk Cousins': 'Rushing TDs only.', 'Tommy DeVito': 'Rushing TDs only.'}
n = len(T); f0 = 5; l0 = f0 + n - 1
put(wt, 3, 10, 'Total lambda:', BOLD); put(wt, 3, 11, f'=SUM(K{f0}:K{l0})', BLACK, '0.000', align=CEN)
for i, (_, x) in enumerate(T.iterrows()):
    r = f0 + i; any_o, first_o = TDPRICE.get(x.player, (None, None))
    put(wt, r, 1, i + 1, BLACK, align=CEN); put(wt, r, 2, x.player, BOLD); put(wt, r, 3, x.team, align=CEN); put(wt, r, 4, x.pos, align=CEN)
    put(wt, r, 5, int(x.g), align=CEN); put(wt, r, 6, int(x.tds), align=CEN); put(wt, r, 7, int(sum(1 for v in x.tdw if v > 0)), align=CEN)
    put(wt, r, 8, int(x.i10c), align=CEN); put(wt, r, 9, int(x.i10t), align=CEN); put(wt, r, 10, round(float(x.f), 2), fmt='0.00', align=CEN)
    put(wt, r, 11, round(float(x.lamc), 4), BLUE, '0.000', YEL, CEN)
    put(wt, r, 12, f'=1-EXP(-K{r})', BOLD, '0.0%', align=CEN)
    put(wt, r, 13, any_o, BLUE, '+0;-0', YEL, CEN)
    put(wt, r, 14, f'=IF(ISNUMBER(M{r}),IF(M{r}>0,100/(M{r}+100),-M{r}/(-M{r}+100)),"")', BLACK, '0.0%', align=CEN)
    put(wt, r, 15, f'=IF(ISNUMBER(N{r}),L{r}-N{r},"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wt, r, 16, f'=IF(ISNUMBER(O{r}),IF(O{r}>=0.03,"Value",IF(O{r}>=-0.01,"Near fair","Pass")),"No price")', BLACK, align=CEN)
    put(wt, r, 17, f'=K{r}/$K$3*(1-EXP(-$K$3))*0.95', BOLD, '0.0%', align=CEN)
    put(wt, r, 18, first_o, BLUE, '+0;-0', YEL, CEN)
    put(wt, r, 19, f'=IF(ISNUMBER(R{r}),IF(R{r}>0,100/(R{r}+100),-R{r}/(-R{r}+100)),"")', BLACK, '0.0%', align=CEN)
    put(wt, r, 20, f'=IF(ISNUMBER(S{r}),Q{r}-S{r},"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wt, r, 21, f'=IF(ISNUMBER(T{r}),IF(T{r}>=0.01,"Value",IF(T{r}>=-0.005,"Near fair","Pass")),"No price")', BLACK, align=CEN)
    put(wt, r, 22, TN.get(x.player, ''))
    wk = dict(zip(x.wk, x.tdw))
    for k, w in enumerate(WEEKS):
        v = wk.get(w, 'BYE' if w not in TW.get(x.team, set()) else '-'); put(wt, r, 24 + k, v, BLUE, '0', align=CEN)
    wt.row_dimensions[r].height = 30
wt.conditional_formatting.add(f'X{f0}:{L(23 + len(WEEKS))}{l0}', CellIsRule(operator='greaterThan', formula=['0'], fill=GF))
for col in ('O', 'T'):
    wt.conditional_formatting.add(f'{col}{f0}:{col}{l0}', CellIsRule(operator='greaterThan', formula=['0'], fill=GF))
    wt.conditional_formatting.add(f'{col}{f0}:{col}{l0}', CellIsRule(operator='lessThan', formula=['0'], fill=RF_))
wt.freeze_panes = 'C5'

# ---------------- Streaks ----------------
SK = pd.read_pickle('/home/claude/nfl/mnf14_streaks.pkl').sort_values('model', ascending=False).head(15)
ws = wb.create_sheet('Streaks')
ws['A1'] = f'{GAME}: active streaks (3+ straight games hitting the alt line 100%), max 15'; ws['A1'].font = TITLE
ws['A2'] = 'Alt line = highest standard step at or below the streak MINIMUM (my recommendation: anchor on the floor, not the average; one big game inflates the average, and alt ladders pay on the floor). Avg-based line shown for comparison. Final % = model probability of hitting the alt line tonight.'; ws['A2'].font = NOTE
HS = ['Rank', 'Player', 'Team', 'Prop', 'Alt Line', 'Current Streak (games)', 'Streak Values (oldest to newest)', 'Streak Min (floor)', 'Streak Avg', 'Avg-Based Line', 'Season Hit at Avg-Based Line',
      'Season Avg', 'Season Median', 'Season Hit at Alt Line', '2026 Hit %', 'Last-10 Hit %', 'Dashboard Model %', 'SOS Model %', 'Model Score', 'Matchup Adj', 'Final %', 'Fair Odds (US)',
      'Book Alt Odds', 'Edge', 'Verdict', 'Why', ''] + [f'Wk {w}' for w in WEEKS]
hdr(ws, 4, HS, [6, 18, 6, 14, 8, 9, 30, 8, 8, 9, 10, 8, 8, 9, 8, 8, 9, 8, 8, 8, 8, 9, 9, 8, 14, 56, 2] + [6] * len(WEEKS)); ws.row_dimensions[4].height = 52
for i, (_, x) in enumerate(SK.iterrows()):
    r = 5 + i; step = 1 if x.stat == 'receptions' else 5
    avgline = int(np.floor(x.savg / step) * step) if x.stat != 'receptions' else int(np.floor(x.savg))
    v = np.array(x.vals)
    e = evaluate(D[(D.player == x.player) & (D.season == CUR)].player_id.iloc[-1], x.stat, 'Over', x.X - 0.5, 'JAX' if x.team == 'PIT' else 'PIT')
    LOC.append(dict(kind='streak', sheet='Streaks', row=r, x=x, fin=min(0.97, e['model'] + SADJ.get((x.player, x.stat), 0.0))))
    put(ws, r, 1, i + 1, BLACK, align=CEN); put(ws, r, 2, x.player, BOLD); put(ws, r, 3, x.team, align=CEN); put(ws, r, 4, STATNAME[x.stat])
    put(ws, r, 5, f'{x.X}+', BOLD, align=CEN); put(ws, r, 6, int(x.streak), align=CEN); put(ws, r, 7, ', '.join(str(a) for a in x.streak_vals))
    put(ws, r, 8, int(x.smin), align=CEN); put(ws, r, 9, round(float(x.savg), 1), fmt='0.0', align=CEN)
    put(ws, r, 10, f'{avgline}+', align=CEN); put(ws, r, 11, f'{int((v >= avgline).sum())}/{len(v)}', align=CEN)
    put(ws, r, 12, round(float(x.avg), 1), fmt='0.0', align=CEN); put(ws, r, 13, round(float(x.med), 1), fmt='0.0', align=CEN)
    put(ws, r, 14, f'{int(x.hits)}/{int(x.n)}', align=CEN); put(ws, r, 15, round(x.hits / x.n, 4), fmt='0%', align=CEN)
    put(ws, r, 16, round(e['l10_hits'] / e['l10_n'], 4), fmt='0%', align=CEN)
    put(ws, r, 17, round(float(e['dash']), 4), fmt='0.0%', align=CEN); put(ws, r, 18, round(float(e['sos']), 4), fmt='0.0%', align=CEN)
    put(ws, r, 19, f'={M}$B$5*Q{r}+{M}$B$6*R{r}+{M}$B$7*O{r}+{M}$B$8*P{r}', GREEN, '0.0%', align=CEN)
    put(ws, r, 20, SADJ.get((x.player, x.stat), 0.0), BLUE, '+0.000;-0.000;0.000', YEL, CEN)
    put(ws, r, 21, f'=MIN(0.97,S{r}+T{r})', BOLD, '0.0%', align=CEN)
    put(ws, r, 22, f'=IF(U{r}>=0.5,-100*U{r}/(1-U{r}),100*(1-U{r})/U{r})', BLACK, '+0;-0', align=CEN)
    put(ws, r, 23, None, BLUE, '+0;-0', YEL, CEN)
    put(ws, r, 24, f'=IF(ISNUMBER(W{r}),U{r}-IF(W{r}>0,100/(W{r}+100),-W{r}/(-W{r}+100)),"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(ws, r, 25, f'=IF(U{r}>=0.8,"Strong: parlay anchor",IF(U{r}>=0.7,"Good",IF(U{r}>=0.6,"Fair","Streak only: fade risk")))', BOLD, align=CEN)
    put(ws, r, 26, SWHY.get((x.player, x.stat), ''))
    wk = dict(zip(x.weeks, x.vals))
    for k, w in enumerate(WEEKS):
        vv = wk.get(w, 'BYE' if w not in TW.get(x.team, set()) else 'DNP'); put(ws, r, 28 + k, vv, BLUE, '0', align=CEN)
    ws.conditional_formatting.add(f'{L(28)}{r}:{L(27 + len(WEEKS))}{r}', FormulaRule(formula=[f'AND(ISNUMBER({L(28)}{r}),{L(28)}{r}>={x.X})'], fill=GF))
    ws.conditional_formatting.add(f'{L(28)}{r}:{L(27 + len(WEEKS))}{r}', FormulaRule(formula=[f'AND(ISNUMBER({L(28)}{r}),{L(28)}{r}<{x.X})'], fill=RF_))
    ws.row_dimensions[r].height = 44
ws.conditional_formatting.add(f'U5:U{4 + len(SK)}', ColorScaleRule(start_type='num', start_value=0.5, start_color='FFFFFF', end_type='num', end_value=0.9, end_color='63BE7B'))
ws.cell(row=6 + len(SK), column=1, value=f'{len(SK)} players/props qualified (3+ game streak at a meaningful line: 150+ passing, 20+ rushing/receiving, 2+ receptions). Alt-line prices vary a lot by book: enter yours in yellow.').font = NOTE
ws.freeze_panes = 'C5'

# ---------------- 1st Quarter ----------------
G1 = pd.read_pickle('/home/claude/nfl/q1.pkl'); QD = pd.read_pickle('/home/claude/nfl/q1def.pkl'); LGQ = QD.groupby('position').mean()
wq = wb.create_sheet('1st Quarter')
wq['A1'] = f'{GAME}: 1st Quarter player props (Q1 splits from 2025-26 play-by-play; guardrail lines)'; wq['A1'].font = TITLE
HQ = ['Rank', 'Player', 'Team', 'Prop', 'Side', 'Line', 'Q1 Avg 2026', 'Q1 Median', 'Games', 'Hit 2026', 'Last-10 Hit', 'Base % (shrunk)', 'Opp Q1 Allowed (pos)', 'League Q1 (pos)', 'Matchup Adj', 'Final %', 'Fair Odds', 'Book Odds', 'Edge', 'Why', ''] + [f'Wk {w}' for w in WEEKS]
hdr(wq, 3, HQ, [6, 18, 6, 18, 6, 6, 8, 8, 6, 7, 8, 9, 9, 9, 8, 8, 8, 8, 8, 70, 2] + [6] * len(WEEKS)); wq.row_dimensions[3].height = 40
qrows = []
for (name, key, lab, side, line, adj, note) in Q1:
    pid = D[(D.player == name) & (D.season == CUR)].player_id.iloc[-1]; h = G1[G1.player_id == pid].sort_values(['season', 'week']); h26 = h[h.season == CUR]
    t = D[D.player_id == pid].team.iloc[-1]; opp = 'JAX' if t == 'PIT' else 'PIT'; pos = h.position.iloc[-1]
    hit = lambda s: int(((s > line) if side == 'Over' else (s < line)).sum())
    n26 = len(h26); l10 = h.tail(10); base = 0.5 * (hit(h26[key]) + 2) / (n26 + 4) + 0.5 * (hit(l10[key]) + 2) / (len(l10) + 4)
    qrows.append(dict(name=name, team=t, lab=lab, side=side, line=line, adj=adj, note=note, avg=h26[key].mean(), med=h26[key].median(), n=n26, h26=hit(h26[key]), l10=f'{hit(l10[key])}/{len(l10)}',
                      base=base, al=QD.loc[(opp, pos), key], lg=LGQ.loc[pos, key], wk=dict(zip(h26.week, h26[key]))))
qrows.sort(key=lambda q: (q['note'].startswith('PASS'), -(q['base'] + q['adj'])))
for i, q in enumerate(qrows):
    r = 4 + i
    LOC.append(dict(kind='q1', sheet='1st Quarter', row=r, q=q, fin=q['base'] + q['adj']))
    put(wq, r, 1, i + 1, BLACK, align=CEN); put(wq, r, 2, q['name'], BOLD); put(wq, r, 3, q['team'], align=CEN); put(wq, r, 4, q['lab']); put(wq, r, 5, q['side'], align=CEN)
    put(wq, r, 6, q['line'], fmt='0.0', align=CEN); put(wq, r, 7, round(float(q['avg']), 1), fmt='0.0', align=CEN); put(wq, r, 8, float(q['med']), fmt='0.0', align=CEN)
    put(wq, r, 9, q['n'], align=CEN); put(wq, r, 10, f"{q['h26']}/{q['n']}", align=CEN); put(wq, r, 11, q['l10'], align=CEN)
    put(wq, r, 12, round(q['base'], 4), fmt='0.0%', align=CEN); put(wq, r, 13, round(float(q['al']), 1), fmt='0.0', align=CEN); put(wq, r, 14, round(float(q['lg']), 1), fmt='0.0', align=CEN)
    put(wq, r, 15, q['adj'], BLUE, '+0.000;-0.000;0.000', YEL, CEN); put(wq, r, 16, f'=L{r}+O{r}', BOLD, '0.0%', align=CEN)
    put(wq, r, 17, f'=IF(P{r}>=0.5,-100*P{r}/(1-P{r}),100*(1-P{r})/P{r})', BLACK, '+0;-0', align=CEN)
    put(wq, r, 18, None, BLUE, '+0;-0', YEL, CEN)
    put(wq, r, 19, f'=IF(ISNUMBER(R{r}),P{r}-IF(R{r}>0,100/(R{r}+100),-R{r}/(-R{r}+100)),"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wq, r, 20, q['note'])
    for k, w in enumerate(WEEKS):
        v = q['wk'].get(w, 'BYE' if w not in TW.get(q['team'], set()) else 'DNP'); put(wq, r, 22 + k, int(v) if not isinstance(v, str) else v, BLUE, '0', align=CEN)
    wq.row_dimensions[r].height = 44
ql = 3 + len(qrows); a, b = L(22), L(21 + len(WEEKS))
wq.conditional_formatting.add(f'{a}4:{b}{ql}', FormulaRule(formula=[f'AND(ISNUMBER({a}4),IF($E4="Over",{a}4>$F4,{a}4<$F4))'], fill=GF))
wq.conditional_formatting.add(f'{a}4:{b}{ql}', FormulaRule(formula=[f'AND(ISNUMBER({a}4),IF($E4="Over",{a}4<$F4,{a}4>$F4))'], fill=RF_))
wq.freeze_panes = 'C4'

# ---------------- Parlays ----------------
wp = wb.create_sheet('Parlays')
wp['A1'] = f'{GAME}: parlay builder (legs link to the prop tabs; enter your book\'s parlay price in yellow)'; wp['A1'].font = TITLE
wp['A2'] = 'Joint P = product of leg Final Scores (treats legs as independent; the correlation note says which way the true number leans). Same-game parlays are usually priced below the product of the leg odds.'; wp['A2'].font = NOTE
loc = {}
for sn in ('Passing Yards', 'Rushing Yards', 'Receiving Yards', 'Receptions'):
    s_ = wb[sn]
    for rr in range(5, s_.max_row + 1):
        p, sd, ln = s_.cell(rr, 3).value, s_.cell(rr, 6).value, s_.cell(rr, 7).value
        if p and sd in ('Over', 'Under'): loc[(p, sn, sd, ln)] = (sn, rr)
r = 4
for (title, legs, corr) in PAR:
    wp.cell(row=r, column=1, value=title).font = BOLD; r += 1
    hdr_row = r
    for i, h in enumerate(['Leg', 'Player', 'Prop', 'Side', 'Line', 'Final %', 'Book Odds', 'Decimal'], 1):
        c = wp.cell(row=r, column=i, value=h); c.fill = HF; c.font = HFont; c.alignment = CEN
    r += 1; s0 = r
    for j, (p, st, sd, ln) in enumerate(legs):
        sn, rr = loc[(p, STATNAME[st], sd, ln)]
        put(wp, r, 1, j + 1, BLACK, align=CEN); put(wp, r, 2, p); put(wp, r, 3, STATNAME[st]); put(wp, r, 4, sd, align=CEN); put(wp, r, 5, ln, fmt='0.0', align=CEN)
        put(wp, r, 6, f"='{sn}'!J{rr}", GREEN, '0.0%', align=CEN); put(wp, r, 7, f"='{sn}'!H{rr}", GREEN, '+0;-0', align=CEN)
        put(wp, r, 8, f'=IF(ISNUMBER(G{r}),IF(G{r}>0,1+G{r}/100,1+100/-G{r}),"")', BLACK, '0.000', align=CEN); r += 1
    s1 = r - 1
    put(wp, r, 2, 'Joint P (independent)', BOLD); put(wp, r, 6, f'=PRODUCT(F{s0}:F{s1})', BOLD, '0.0%', align=CEN)
    put(wp, r, 7, 'Fair odds', BOLD); put(wp, r, 8, f'=IF(F{r}>=0.5,-100*F{r}/(1-F{r}),100*(1-F{r})/F{r})', BOLD, '+0;-0', align=CEN); r += 1
    put(wp, r, 2, 'Leg-odds parlay price (no SGP haircut)'); put(wp, r, 8, f'=IFERROR((PRODUCT(H{s0}:H{s1})-1)*100,"")', BLACK, '+0;-0', align=CEN)
    put(wp, r, 6, 'Your SGP price'); put(wp, r, 7, None, BLUE, '+0;-0', YEL, CEN); r += 1
    put(wp, r, 2, 'Edge at your price'); put(wp, r, 6, f'=IF(ISNUMBER(G{r-1}),F{r-2}-100/(G{r-1}+100),"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wp, r, 3, corr, NOTE); r += 2
# streak ladder parlay
wp.cell(row=r, column=1, value='D: Streak-floor ladder (alt lines from the Streaks tab)').font = BOLD; r += 1
for i, h in enumerate(['Leg', 'Player', 'Prop', 'Alt Line', '', 'Final %'], 1):
    c = wp.cell(row=r, column=i, value=h); c.fill = HF; c.font = HFont; c.alignment = CEN
r += 1; s0 = r
sks = wb['Streaks']
for j, (p, stn) in enumerate([('Brenton Strange', 'Receptions'), ('Jaylen Warren', 'Rushing Yards')]):
    rr = next(k for k in range(5, sks.max_row + 1) if sks.cell(k, 2).value == p and sks.cell(k, 4).value == stn)
    put(wp, r, 1, j + 1, BLACK, align=CEN); put(wp, r, 2, p); put(wp, r, 3, stn); put(wp, r, 4, f"=Streaks!E{rr}", GREEN, align=CEN)
    put(wp, r, 6, f'=Streaks!U{rr}', GREEN, '0.0%', align=CEN); r += 1
put(wp, r, 2, 'Joint P (independent)', BOLD); put(wp, r, 6, f'=PRODUCT(F{s0}:F{r-1})', BOLD, '0.0%', align=CEN)
put(wp, r, 7, 'Fair odds', BOLD); put(wp, r, 8, f'=IF(F{r}>=0.5,-100*F{r}/(1-F{r}),100*(1-F{r})/F{r})', BOLD, '+0;-0', align=CEN); r += 1
put(wp, r, 3, 'Floors that have held every game of each streak.', NOTE)
for col, w in zip('ABCDEFGH', [7, 22, 30, 8, 8, 9, 10, 10]): wp.column_dimensions[col].width = w

# ---------------- Weather & Injuries ----------------
wi = wb.create_sheet('Weather & Injuries')
wi['A1'] = f'{GAME}: kickoff weather and injuries (final reports Sat Dec 12; inactives ~6:45 PM ET Mon)'; wi['A1'].font = TITLE
hdr(wi, 3, ['Game', 'Kickoff (ET)', 'Stadium', 'Temp', 'Precip', 'Wind', 'Impact'], [12, 12, 24, 24, 14, 22, 80])
for i, w in enumerate(WEATHER):
    for c, v in enumerate(w, 1): put(wi, 4 + i, c, v, BLACK)
hdr_r = 7
for i, h in enumerate(['Team', 'Player', 'Pos', 'Status', 'Prop impact'], 1):
    c = wi.cell(row=hdr_r, column=i, value=h); c.fill = HF; c.font = HFont; c.alignment = CEN
for i, x in enumerate(INJ):
    for c, v in enumerate(x, 1): put(wi, hdr_r + 1 + i, c, v, BLACK)
    wi.row_dimensions[hdr_r + 1 + i].height = 30


CORR = {'Bhayshul Tuten': 'JAX backfield (needs Tuten active)', 'Chris Rodriguez Jr.': 'JAX backfield (needs Tuten active)', 'Rico Dowdle': 'PIT backfield (needs Dowdle active)',
        'Jaylen Warren': 'PIT backfield', 'Mason Rudolph': 'PIT passing (rain)', 'Pat Freiermuth': 'PIT passing (rain)', 'DK Metcalf': 'PIT passing (rain)', 'Roman Wilson': 'PIT passing (rain)',
        'Trevor Lawrence': 'JAX QB', 'Brian Thomas Jr.': 'JAX passing (rain)', 'Josh Cameron': 'JAX passing (rain)', 'Brenton Strange': 'JAX passing (rain)', 'Jakobi Meyers': 'JAX passing (rain)'}
cands = []
for d in LOC:
    if d['kind'] == 'prop':
        e = d['e']
        if not e['status'].startswith(('BET', 'LEAN')): continue
        cands.append(dict(fin=e['final_py'], src=d['sheet'], ref=f"'{d['sheet']}'!J{d['row']}", odds=f"='{d['sheet']}'!H{d['row']}", player=e['player'], team=e['team'],
                          prop=STATNAME[e['stat']], side=e['side'], line=e['line'], cond=e['status'], why=e['why'].split(' AGAINST')[0].replace('FOR: ', '')))
    elif d['kind'] == 'streak':
        x = d['x']
        if d['fin'] < 0.70: continue
        cands.append(dict(fin=d['fin'], src='Streaks', ref=f"Streaks!U{d['row']}", odds=None, player=x.player, team=x.team, prop=STATNAME[x.stat], side='Alt', line=f'{x.X}+',
                          cond=f'{int(x.streak)}-game streak', why=SWHY.get((x.player, x.stat), '')))
    else:
        q = d['q']
        if q['note'].startswith('PASS') or d['fin'] < 0.60: continue
        cands.append(dict(fin=d['fin'], src='1st Quarter', ref=f"'1st Quarter'!P{d['row']}", odds=None, player=q['name'], team=q['team'], prop=q['lab'], side=q['side'], line=q['line'],
                          cond='1Q prop', why=q['note'].split(' AGAINST')[0].replace('FOR: ', '')))
cands = sorted(cands, key=lambda c: -c['fin'])[:15]
wt15 = wb.create_sheet('Top 15 Parlay Props', 0)
wt15['A1'] = f'{GAME} (Mon Dec 14, 8:15 PM ET): Top 15 parlay props, ranked by probability (from every tab)'; wt15['A1'].font = TITLE
wt15['A2'] = 'Final % links live to the source tab. Build parlays from legs in different correlation groups unless you want them to win or lose together. Check inactives (~6:45 PM ET): Tuten and Dowdle legs depend on them playing.'; wt15['A2'].font = NOTE
HH = ['Rank', 'Source Tab', 'Player', 'Team', 'Prop', 'Side', 'Line', 'Final %', 'Fair Odds (US)', 'Book Odds', 'Book Implied %', 'Edge', 'Status / Condition', 'Correlation Group', 'Why']
hdr(wt15, 4, HH, [6, 14, 19, 6, 18, 7, 8, 9, 9, 9, 9, 8, 22, 28, 80]); wt15.row_dimensions[4].height = 36
for i, c in enumerate(cands):
    r = 5 + i
    put(wt15, r, 1, i + 1, BLACK, align=CEN); put(wt15, r, 2, c['src']); put(wt15, r, 3, c['player'], BOLD); put(wt15, r, 4, c['team'], align=CEN)
    put(wt15, r, 5, c['prop']); put(wt15, r, 6, c['side'], align=CEN); put(wt15, r, 7, c['line'], fmt='0.0', align=CEN)
    put(wt15, r, 8, '=' + c['ref'], GREEN, '0.0%', align=CEN)
    put(wt15, r, 9, f'=IF(H{r}>=0.5,-100*H{r}/(1-H{r}),100*(1-H{r})/H{r})', BLACK, '+0;-0', align=CEN)
    if c['odds']: put(wt15, r, 10, f"=IF(ISNUMBER({c['odds'][1:]}),{c['odds'][1:]},\"\")", GREEN, '+0;-0', align=CEN)
    else: put(wt15, r, 10, None, BLUE, '+0;-0', YEL, CEN)
    put(wt15, r, 11, f'=IF(ISNUMBER(J{r}),IF(J{r}>0,100/(J{r}+100),-J{r}/(-J{r}+100)),"")', BLACK, '0.0%', align=CEN)
    put(wt15, r, 12, f'=IF(ISNUMBER(K{r}),H{r}-K{r},"")', BLACK, '+0.0%;-0.0%', align=CEN)
    put(wt15, r, 13, c['cond']); put(wt15, r, 14, CORR.get(c['player'], ''), BLACK); put(wt15, r, 15, c['why'])
    wt15.row_dimensions[r].height = 40
last15 = 4 + len(cands)
wt15.conditional_formatting.add(f'H5:H{last15}', ColorScaleRule(start_type='num', start_value=0.55, start_color='FFFFFF', end_type='num', end_value=0.9, end_color='63BE7B'))
wt15.conditional_formatting.add(f'L5:L{last15}', CellIsRule(operator='greaterThan', formula=['0'], fill=GF))
wt15.conditional_formatting.add(f'L5:L{last15}', CellIsRule(operator='lessThan', formula=['0'], fill=RF_))
r = last15 + 2
wt15.cell(row=r, column=1, value='Quick parlay calculator: enter leg ranks (1-15) in yellow').font = BOLD; r += 1
for k in range(4):
    put(wt15, r + k, 1, f'Leg {k + 1}', BLACK); put(wt15, r + k, 2, None, BLUE, '0', YEL, CEN)
    put(wt15, r + k, 3, f'=IF(ISNUMBER(B{r + k}),INDEX($C$5:$C${last15},B{r + k}),"")', BLACK)
    put(wt15, r + k, 8, f'=IF(ISNUMBER(B{r + k}),INDEX($H$5:$H${last15},B{r + k}),1)', BLACK, '0.0%', align=CEN)
put(wt15, r + 4, 3, 'Joint P (independent)', BOLD); put(wt15, r + 4, 8, f'=PRODUCT(H{r}:H{r + 3})', BOLD, '0.0%', align=CEN)
put(wt15, r + 5, 3, 'Fair parlay odds', BOLD); put(wt15, r + 5, 8, f'=IFERROR(IF(H{r + 4}>=0.5,-100*H{r + 4}/(1-H{r + 4}),100*(1-H{r + 4})/H{r + 4}),"")', BOLD, '+0;-0', align=CEN)
wt15.freeze_panes = 'D5'
wb.move_sheet('Method & Notes', offset=len(wb.sheetnames))
wb.save(OUT); print('saved', wb.sheetnames)
for k, e in EV.items(): print(k, round(e['final_py'], 3), e['status'][:20])
