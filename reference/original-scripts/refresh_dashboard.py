"""Weekly refresh for NFL_Prop_Streak_Dashboard_TEAMS2.xlsx.
Replicates the PlayerStats and Schedule Power Queries in pandas and writes rows
straight into the Data and Schedule worksheets (files located by sheet name, so Excel re-saves are safe).
Usage: python3 refresh_dashboard.py <unzipped_workbook_dir> <nflverse_download_dir>
Validated 2026-10-28: Data output byte-identical to the Excel Power Query output."""
import sys
import re, math
from xml.sax.saxutils import escape

def col_letter(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s

def fmt_num(v):
    v = float(v)
    if v.is_integer():
        return str(int(v))
    return repr(v)

def rewrite_sheet(path, df, text_cols):
    """Replace data rows (2..n) in a sheet XML with df rows, keeping header row,
    per-column styles taken from the existing row 2, and everything outside sheetData."""
    x = open(path, encoding='utf-8').read()
    head, rest = x.split('<sheetData>', 1)
    body, tail = rest.split('</sheetData>', 1)
    rows = re.findall(r'<row r="\d+".*?</row>', body, re.S)
    header = rows[0]
    row_attr = re.search(r'<row r="2"([^>]*)>', body).group(1)
    styles = {}
    for m in re.finditer(r'<c r="([A-Z]+)2"([^>]*?)(?:/>|>)', rows[1]):
        sm = re.search(r' s="(\d+)"', m.group(2))
        if sm:
            styles[m.group(1)] = sm.group(1)
    ncol = len(df.columns)
    out = [header]
    for i, rec in enumerate(df.itertuples(index=False), start=2):
        cells = []
        for j, v in enumerate(rec):
            L = col_letter(j)
            s = f' s="{styles[L]}"' if L in styles else ''
            if v is None or (isinstance(v, float) and math.isnan(v)) or (v is not None and str(v) in ('<NA>', 'nan')):
                if s:
                    cells.append(f'<c r="{L}{i}"{s}/>')
                continue
            if df.columns[j] in text_cols:
                cells.append(f'<c r="{L}{i}"{s} t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
            else:
                cells.append(f'<c r="{L}{i}"{s}><v>{fmt_num(v)}</v></c>')
        out.append(f'<row r="{i}"{row_attr}>' + ''.join(cells) + '</row>')
    last = len(df) + 1
    head = re.sub(r'<dimension ref="[^"]*"/>', f'<dimension ref="A1:{col_letter(ncol-1)}{last}"/>', head)
    open(path, 'w', encoding='utf-8').write(head + '<sheetData>' + ''.join(out) + '</sheetData>' + tail)
    return last

import pandas as pd, numpy as np, re
d=sys.argv[2].rstrip('/')+'/'
SEASONS=[2025,2026]
def norm(t):
    l=('' if pd.isna(t) else str(t)).lower()
    c=l.replace('-',' ')
    for ch in ".'": c=c.replace(ch,'')
    toks=[x for x in c.split(' ') if x!='' and x not in ('jr','sr','ii','iii','iv','v')]
    return ''.join(toks)
st=pd.concat([pd.read_csv(d+f'stats_player_week_{s}.csv',low_memory=False,dtype=str) for s in SEASONS],ignore_index=True)
sn=pd.concat([pd.read_csv(d+f'snap_counts_{s}.csv',low_memory=False,dtype=str) for s in SEASONS],ignore_index=True)
g=pd.read_csv(d+'games.csv',low_memory=False,dtype=str)
num=lambda s: pd.to_numeric(s,errors='coerce')
g['total_line']=num(g.total_line); g['spread_line']=num(g.spread_line)
stf=st[(st.season_type=='REG')&st.position.isin(['QB','RB','WR','TE'])].copy()
stf['nkey']=stf.game_id+'|'+stf.team+'|'+stf.player_display_name.map(norm)
snf=sn[sn.game_type=='REG'].copy()
snf['nkey']=snf.game_id+'|'+snf.team+'|'+snf.player.map(norm)
sns=snf[['nkey','offense_pct']].drop_duplicates('nkey')
j=stf.merge(sns,on='nkey',how='left').rename(columns={'offense_pct':'snap_pct'})
hi=g[['game_id','home_team','total_line','spread_line']].rename(columns={'home_team':'team'}); hi['team_implied']=(hi.total_line+hi.spread_line)/2
ai=g[['game_id','away_team','total_line','spread_line']].rename(columns={'away_team':'team'}); ai['team_implied']=(ai.total_line-ai.spread_line)/2
imp=pd.concat([hi,ai])[['game_id','team','team_implied']]
j=j.merge(imp,on=['game_id','team'],how='left')
for c in ['season','week','snap_pct','completions','attempts','passing_yards','passing_tds','passing_interceptions','carries','rushing_yards','rushing_tds','targets','receptions','receiving_yards','receiving_tds','target_share','fantasy_points_ppr']:
    j[c]=num(j[c])
j['rush_rec_yards']=j.rushing_yards.fillna(0)+j.receiving_yards.fillna(0)
j['rush_rec_tds']=j.rushing_tds.fillna(0)+j.receiving_tds.fillna(0)
j=j.rename(columns={'player_display_name':'player'})
OUT=['player_id','player','position','team','opponent_team','season','week','snap_pct','completions','attempts','passing_yards','passing_tds','passing_interceptions','carries','rushing_yards','rushing_tds','targets','receptions','receiving_yards','receiving_tds','target_share','rush_rec_yards','rush_rec_tds','fantasy_points_ppr','team_implied']
D=j[OUT].sort_values(['player_id','season','week'],kind='stable').reset_index(drop=True)
# schedule
gs=g.copy()
for c in ['season','week','home_score']: gs[c]=num(gs[c])
F=gs[(gs.game_type=='REG')&gs.season.isin(SEASONS)]
def side(teamc,oppc,sgn,label):
    R=F[['season','week','gameday',teamc,oppc,'total_line','spread_line','home_score']].rename(columns={teamc:'team',oppc:'opponent'}).copy()
    R['home_away']=label
    R['team_implied']=(R.total_line+sgn*R.spread_line)/2
    R['team_spread']=-sgn*R.spread_line
    R['played']=np.where(R.home_score.isna(),0,1)
    return R
B=pd.concat([side('home_team','away_team',1,'Home'),side('away_team','home_team',-1,'Away')])
B['key']=B.team+'|'+B.season.astype(int).astype(str)+'|'+B.week.astype(int).astype(str)
S=B[['key','season','week','gameday','team','opponent','home_away','team_implied','total_line','team_spread','played']].sort_values(['season','week','team'],kind='stable').reset_index(drop=True)


# ===================== Quarter View data (added Nov 6, 2026) =====================
import pandas as pd, numpy as np

STATS = [('pass_yds', 'Passing Yards'), ('rush_att', 'Rush Attempts'), ('rush_yds', 'Rushing Yards'), ('targets', 'Targets'),
         ('rec', 'Receptions'), ('rec_yds', 'Receiving Yards'), ('rr_yds', 'Rush + Rec Yards'), ('rr_tds', 'Rush + Rec TDs')]
POS_ORDER = {'QB': 0, 'RB': 1, 'WR': 2, 'TE': 3}
COLS = ['game_id', 'season', 'week', 'season_type', 'qtr', 'posteam', 'defteam', 'home_team', 'away_team', 'two_point_attempt',
        'passer_player_id', 'passing_yards', 'rusher_player_id', 'rush_attempt', 'rushing_yards', 'receiver_player_id', 'pass_attempt',
        'sack', 'complete_pass', 'receiving_yards', 'rush_touchdown', 'pass_touchdown', 'td_player_id']

def build_qtr(dl, data):
    p = pd.concat([pd.read_csv(f'{dl}/play_by_play_{s}.csv.gz', usecols=COLS, low_memory=False) for s in (2025, 2026)], ignore_index=True)
    p = p[(p.season_type == 'REG') & (p.two_point_attempt != 1)].copy()
    # cut-off to the weeks in the dashboard Data tab
    cut = data.groupby('season').week.max().to_dict()
    p = p[p.apply(lambda r: r.week <= cut.get(r.season, 0), axis=1)]
    p['q'] = p.qtr.clip(upper=5).astype(int)  # 5 = overtime
    for c in ['passing_yards', 'rushing_yards', 'receiving_yards']:
        p[c] = p[c].fillna(0)
    recs = []
    pa = p[p.passer_player_id.notna()]
    recs.append(pa.assign(pid=pa.passer_player_id, pass_yds=pa.passing_yards)[['game_id', 'season', 'week', 'q', 'posteam', 'defteam', 'pid', 'pass_yds']])
    ru = p[(p.rusher_player_id.notna()) & (p.rush_attempt == 1)]
    recs.append(ru.assign(pid=ru.rusher_player_id, rush_att=1, rush_yds=ru.rushing_yards,
                          rr_tds=((ru.rush_touchdown == 1) & (ru.td_player_id == ru.rusher_player_id)).astype(int))
                [['game_id', 'season', 'week', 'q', 'posteam', 'defteam', 'pid', 'rush_att', 'rush_yds', 'rr_tds']])
    re_ = p[(p.receiver_player_id.notna()) & (p.pass_attempt == 1) & (p.sack != 1)]
    recs.append(re_.assign(pid=re_.receiver_player_id, targets=1, rec=re_.complete_pass.fillna(0), rec_yds=re_.receiving_yards,
                           rr_tds=((re_.pass_touchdown == 1) & (re_.td_player_id == re_.receiver_player_id)).astype(int))
                [['game_id', 'season', 'week', 'q', 'posteam', 'defteam', 'pid', 'targets', 'rec', 'rec_yds', 'rr_tds']])
    A = pd.concat(recs, ignore_index=True).fillna(0)
    keys = ['game_id', 'season', 'week', 'q', 'posteam', 'defteam', 'pid']
    A = A.groupby(keys)[['pass_yds', 'rush_att', 'rush_yds', 'targets', 'rec', 'rec_yds', 'rr_tds']].sum().reset_index()
    A['rr_yds'] = A.rush_yds + A.rec_yds
    # positions / names from the Data tab (player's position for that season)
    pos = data.sort_values(['season', 'week']).groupby(['player_id', 'season']).agg(position=('position', 'last'), player=('player', 'last')).reset_index()
    A = A.merge(pos, left_on=['pid', 'season'], right_on=['player_id', 'season'], how='inner')
    A = A[A.position.isin(['QB', 'RB', 'WR', 'TE'])]
    # wide: one row per player-game with Q1..Q4, OT, Total per stat
    gk = ['game_id', 'season', 'week', 'posteam', 'defteam']
    def widen(df, idcols):
        out = df[idcols].drop_duplicates().set_index(idcols)
        for s, _ in STATS:
            pv = df.pivot_table(index=idcols, columns='q', values=s, aggfunc='sum').reindex(columns=[1, 2, 3, 4, 5]).fillna(0)
            pv.columns = [f'{s}_Q{c}' if c < 5 else f'{s}_OT' for c in pv.columns]
            pv[f'{s}_Tot'] = pv.sum(axis=1)
            out = out.join(pv)
        return out.reset_index()
    P = widen(A, gk + ['pid', 'player', 'position'])
    # team-position aggregates and team (all positions) aggregates
    T1 = widen(A.assign(pid='ALL', player='All'), gk + ['pid', 'player', 'position'])
    T2 = widen(A.assign(pid='ALL', player='All', position='All'), gk + ['pid', 'player', 'position'])
    Q = pd.concat([P, T1, T2], ignore_index=True)
    # home / away
    g = p[['game_id', 'home_team', 'away_team']].drop_duplicates('game_id')
    Q = Q.merge(g, on='game_id', how='left')
    Q['home_away'] = np.where(Q.posteam == Q.home_team, 'Home', 'Away')
    # opponent defence rank vs position by stat (per season, per game allowed, 1 = toughest = fewest allowed)
    for s, _ in STATS:
        tg = Q[Q.pid == 'ALL'].groupby(['defteam', 'season', 'position'])[f'{s}_Tot'].mean().rename('allowed').reset_index()
        tg['rank'] = tg.groupby(['season', 'position']).allowed.rank(method='min').astype(int)
        Q = Q.merge(tg[['defteam', 'season', 'position', 'rank']].rename(columns={'rank': f'{s}_rk'}), on=['defteam', 'season', 'position'], how='left')
    # sort: team, season, week, then aggregates first, players by position
    Q['pos_o'] = Q.position.map(POS_ORDER).fillna(-1)
    Q['agg'] = (Q.pid != 'ALL').astype(int)
    Q = Q.sort_values(['posteam', 'season', 'week', 'agg', 'pos_o', 'player']).reset_index(drop=True)
    # static dropdown keys: rank of each player within team (and within team+position) by position order then games
    pl = Q[Q.pid != 'ALL'].groupby(['posteam', 'pid', 'player', 'position']).size().rename('g').reset_index()
    pl['pos_o'] = pl.position.map(POS_ORDER)
    pl = pl.sort_values(['posteam', 'pos_o', 'g'], ascending=[True, True, False])
    pl['k_all'] = pl.groupby('posteam').cumcount() + 1
    pl['k_pos'] = pl.groupby(['posteam', 'position']).cumcount() + 1
    first = Q[Q.pid != 'ALL'].reset_index().groupby(['posteam', 'pid']).index.min()
    Q['key_pos'] = ''; Q['key_all'] = ''
    for _, r in pl.iterrows():
        i = first[(r.posteam, r.pid)]
        Q.at[i, 'key_pos'] = f'{r.posteam}|{r.position}|{r.k_pos}'
        Q.at[i, 'key_all'] = f'{r.posteam}|All|{r.k_all}'
    return Q

import re, math
from xml.sax.saxutils import escape


QV = 'Quarter View'
QVR = "'Quarter View'"
QV_FILE = 'sheet15.xml'; QD_FILE = 'sheet16.xml'
NS = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">')

def L(i):
    s = ''
    while i:
        i, r = divmod(i - 1, 26); s = chr(65 + r) + s
    return s

def cnum(col):
    n = 0
    for ch in col: n = n * 26 + ord(ch) - 64
    return n

class Sheet:
    def __init__(self): self.cells = {}
    def t(self, ref, text, s=None): self.cells[ref] = ('t', text, s)
    def n(self, ref, val, s=None): self.cells[ref] = ('n', val, s)
    def f(self, ref, formula, s=None): self.cells[ref] = ('f', formula, s)
    def s(self, ref, s): self.cells[ref] = ('e', None, s)
    def rows_xml(self, heights=None):
        heights = heights or {}
        byrow = {}
        for ref, v in self.cells.items():
            m = re.match(r'([A-Z]+)(\d+)$', ref)
            byrow.setdefault(int(m.group(2)), []).append((cnum(m.group(1)), ref, v))
        out = []
        for r in sorted(byrow):
            cells = []
            for _, ref, (kind, val, st) in sorted(byrow[r]):
                sa = f' s="{st}"' if st is not None else ''
                if kind == 't': cells.append(f'<c r="{ref}"{sa} t="inlineStr"><is><t xml:space="preserve">{escape(str(val))}</t></is></c>')
                elif kind == 'n': cells.append(f'<c r="{ref}"{sa}><v>{fmt(val)}</v></c>')
                elif kind == 'f': cells.append(f'<c r="{ref}"{sa}><f>{escape(val)}</f></c>')
                else: cells.append(f'<c r="{ref}"{sa}/>')
            ht = f' ht="{heights[r]}" customHeight="1"' if r in heights else ''
            out.append(f'<row r="{r}"{ht}>' + ''.join(cells) + '</row>')
        return ''.join(out)

def fmt(v):
    v = float(v)
    return str(int(v)) if v.is_integer() else repr(round(v, 4))

# ------------------------------------------------------------------ QtrData
QD_HEAD = ['team', 'position', 'player', 'player_id', 'season', 'week', 'opponent', 'home_away']
for s, _ in STATS:
    QD_HEAD += [f'{s}_Q1', f'{s}_Q2', f'{s}_Q3', f'{s}_Q4', f'{s}_OT', f'{s}_Tot']
QD_HEAD += [f'{s}_opp_rank' for s, _ in STATS] + ['list_key_pos', 'list_key_all', 'qv_match_row']
HELPER_COL = L(len(QD_HEAD))           # BO
MAXROW = 15000

def qtrdata_xml(Q):
    sh = Sheet()
    for j, h in enumerate(QD_HEAD, 1):
        sh.t(f'{L(j)}1', h, 11)
    numcols = [f'{s}_{q}' for s, _ in STATS for q in ('Q1', 'Q2', 'Q3', 'Q4', 'OT', 'Tot')] + [f'{s}_rk' for s, _ in STATS]
    for i, r in enumerate(Q.itertuples(index=False), start=2):
        d = r._asdict()
        vals = [d['posteam'], d['position'], d['player'], d['pid'], d['season'], d['week'], d['defteam'], d['home_away']]
        for j, v in enumerate(vals, 1):
            (sh.n if j in (5, 6) else sh.t)(f'{L(j)}{i}', v)
        for k, c in enumerate(numcols, 9):
            sh.n(f'{L(k)}{i}', d[c] if not (isinstance(d[c], float) and math.isnan(d[c])) else 0)
        if d['key_pos']: sh.t(f'{L(65)}{i}', d['key_pos'])
        if d['key_all']: sh.t(f'{L(66)}{i}', d['key_all'])
        sh.f(f'{HELPER_COL}{i}', f"IF(AND($A{i}={QVR}!$C$4,$E{i}>={QVR}!$BB$6,$C{i}={QVR}!$C$6,OR($B{i}={QVR}!$C$5,AND({QVR}!$C$5=\"All\",{QVR}!$C$6<>\"All\"))),ROW(),\"\")")
    last = len(Q) + 1
    cols = '<cols><col min="1" max="2" width="8" customWidth="1"/><col min="3" max="3" width="22" customWidth="1"/><col min="4" max="4" width="12" customWidth="1"/><col min="5" max="66" width="9" customWidth="1"/><col min="67" max="67" width="12" customWidth="1"/></cols>'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + NS +
            f'<sheetPr><tabColor rgb="FF808080"/></sheetPr><dimension ref="A1:{HELPER_COL}{last}"/>'
            '<sheetViews><sheetView workbookViewId="0"><pane xSplit="3" ySplit="1" topLeftCell="D2" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>'
            '<sheetFormatPr defaultRowHeight="14.5"/>' + cols + '<sheetData>' + sh.rows_xml() + '</sheetData>'
            f'<autoFilter ref="A1:{HELPER_COL}{last}"/>'
            '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/></worksheet>')

# ------------------------------------------------------------------ Quarter View
FIRST, NROWS = 13, 40
LAST = FIRST + NROWS - 1
TOT_COL = {s: 6 * (i + 1) + 8 for i, (s, _) in enumerate(STATS)}   # column # of each stat's game total in QtrData

def quarterview_xml():
    sh = Sheet()
    sh.t('A1', 'Quarter View', 2)
    sh.t('A2', 'Quarter-by-quarter production for a team, position or player, every game from last season to date (built from nflverse play-by-play). '
               'Pick team, position, player and a stat; set a quarter line to see how often each quarter clears it.', 6)
    labels = [('B4', 'Team', 'C4', 'GB', 8), ('B5', 'Position', 'C5', 'RB', 8), ('B6', 'Player', 'C6', 'All', 8),
              ('B7', 'Seasons', 'C7', 'All loaded seasons', 8), ('B8', 'Quarter stat', 'C8', 'Rushing Yards', 8), ('B9', 'Over / Under', 'C9', 'Over', 8)]
    for lr, lt, ir, iv, st in labels:
        sh.t(lr, lt, 7); sh.t(ir, iv, st)
    sh.t('B10', 'Quarter line', 7); sh.n('C10', 9.5, 10)
    # next-game block (same logic as Team View)
    sh.t('E4', 'Next game', 7)
    sh.f('F4', 'IF(BB5="","No game scheduled","Wk "&BB4&": "&IF(INDEX(Schedule!$G:$G,BB5)="Away","@ ","vs ")&INDEX(Schedule!$F:$F,BB5)&" ("&TEXT(INDEX(Schedule!$D:$D,BB5),"ddd mmm d")&")")', 26)
    sh.t('E5', 'Team implied pts', 7); sh.f('F5', 'IF(BB5="","",IF(INDEX(Schedule!$H:$H,BB5)="","no line yet",INDEX(Schedule!$H:$H,BB5)))', 27)
    sh.t('E6', 'Spread', 7); sh.f('F6', 'IF(BB5="","",IF(INDEX(Schedule!$J:$J,BB5)="","",INDEX(Schedule!$J:$J,BB5)))', 28)
    sh.t('E7', 'Game total', 7); sh.f('F7', 'IF(BB5="","",IF(INDEX(Schedule!$I:$I,BB5)="","",INDEX(Schedule!$I:$I,BB5)))', 27)
    sh.t('E8', 'Latest data', 7); sh.f('F8', 'MAX(Data!$F:$F)&" Wk "&_xlfn.MAXIFS(Data!$G:$G,Data!$F:$F,MAX(Data!$F:$F))', 26)
    sh.t('E9', 'Tip: Player = All shows the whole position group (or whole team if Position = All) as one line per game.', 6)
    sh.f('BB4', "_xlfn.MINIFS(Schedule!$C:$C,Schedule!$E:$E,$C$4,Schedule!$B:$B,'Model Settings'!$C$3,Schedule!$K:$K,0)")
    sh.f('BB5', "IF(BB4=0,\"\",IFERROR(MATCH($C$4&\"|\"&'Model Settings'!$C$3&\"|\"&BB4,Schedule!$A:$A,0),\"\"))")
    sh.f('BB6', 'IF(C7="Current season only",MAX(Data!$F:$F),MIN(Data!$F:$F))')
    sh.f('BB7', 'IFERROR(MATCH($C$8,$BC$13:$BC$20,0),3)')
    sh.t('BA12', 'Player list', 6); sh.t('BB12', 'Helpers', 6); sh.t('BC12', 'Stat list', 6)
    sh.t('BA13', 'All')
    for r in range(14, 74):
        k = r - 13
        sh.f(f'BA{r}', f'IFERROR(INDEX(QtrData!$C:$C,IF($C$5="All",MATCH($C$4&"|All|{k}",QtrData!$BN:$BN,0),MATCH($C$4&"|"&$C$5&"|{k}",QtrData!$BM:$BM,0))),"")')
    for i, (_, name) in enumerate(STATS):
        sh.t(f'BC{13 + i}', name)
    # quarter summary block aligned over the quarter columns O..V
    qcols = ['O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V']
    qnames = ['Q1', 'Q2', 'Q3', 'Q4', 'OT', '1st Half', '2nd Half', 'Game']
    sh.t('N3', 'Quarter summary (games listed below)', 3)
    sh.t('N4', '', 11)
    for c, nm in zip(qcols, qnames):
        sh.t(f'{c}4', nm, 12)
    rows = [(5, 'Average', 15), (6, 'Share of game', 16), (7, 'Hit % vs quarter line', 16), (8, 'Games with stat > 0', 16)]
    for r, lab, st in rows:
        sh.t(f'N{r}', lab, 14)
    for c in qcols:
        rng = f'{c}${FIRST}:{c}${LAST}'
        sh.f(f'{c}5', f'IFERROR(AVERAGE({rng}),"")', 15)
        sh.f(f'{c}6', f'IFERROR({c}5/$V$5,"")', 16)
        if c in ('O', 'P', 'Q', 'R'):
            sh.f(f'{c}7', f'IFERROR(IF($C$9="Over",COUNTIF({rng},">"&$C$10),COUNTIF({rng},"<"&$C$10))/COUNT({rng}),"")', 16)
        else:
            sh.t(f'{c}7', '', 16)
        sh.f(f'{c}8', f'IFERROR(COUNTIF({rng},">0")/COUNT({rng}),"")', 16)
    sh.t('N9', 'Games listed', 14); sh.f('O9', f'COUNT(V${FIRST}:V${LAST})', 13)
    # table
    sh.t('A11', 'Game log, most recent first', 3)
    sh.f('G11', '"Quarter columns = "&$C$8&".   Green / red = "&$C$9&" / miss vs quarter line "&TEXT($C$10,"0.0")&" (Q1-Q4).   /Q = game total divided by 4."', 29)
    heads = [('A', '#', 11), ('B', 'Week', 11), ('C', 'Season', 11), ('D', 'Opponent', 11), ('E', 'Player', 11)]
    for c, h, st in heads: sh.t(f'{c}12', h, st)
    sh.f('F12', '"Opp rank vs pos ("&$C$8&", 1 = toughest)"', 11)
    stat_heads = ['Pass yds/Q', 'Rush att/Q', 'Rush yds/Q', 'Targets/Q', 'Rec/Q', 'Rec yds/Q', 'Rush+Rec yds/Q', 'Rush+Rec TDs']
    for c, h in zip('GHIJKLMN', stat_heads): sh.t(f'{c}12', h, 11)
    for c, nm in zip(qcols, qnames): sh.f(f'{c}12', f'$C$8&" {nm}"', 12)
    sh.t('AL12', 'QtrData row', 6)
    for i in range(NROWS):
        r = FIRST + i; k = i + 1; al = f'$AL{r}'
        sh.f(f'AL{r}', f'IFERROR(LARGE(QtrData!${HELPER_COL}$2:${HELPER_COL}${MAXROW},{k}),"")')
        sh.f(f'A{r}', f'IF({al}="","",{k})', 13)
        sh.f(f'B{r}', f'IF({al}="","",INDEX(QtrData!$F:$F,{al}))', 13)
        sh.f(f'C{r}', f'IF({al}="","",INDEX(QtrData!$E:$E,{al}))', 13)
        sh.f(f'D{r}', f'IF({al}="","",IF(INDEX(QtrData!$H:$H,{al})="Away","@ ","vs ")&INDEX(QtrData!$G:$G,{al}))', 14)
        sh.f(f'E{r}', f'IF({al}="","",IF(INDEX(QtrData!$C:$C,{al})="All","All "&IF(INDEX(QtrData!$B:$B,{al})="All","players",INDEX(QtrData!$B:$B,{al})&"s"),INDEX(QtrData!$C:$C,{al})))', 14)
        sh.f(f'F{r}', f'IF({al}="","",INDEX(QtrData!$A:${HELPER_COL},{al},56+$BB$7))', 13)
        for c, (s, _) in zip('GHIJKLM', STATS[:7]):
            sh.f(f'{c}{r}', f'IF({al}="","",INDEX(QtrData!$A:${HELPER_COL},{al},{TOT_COL[s]})/4)', 15)
        sh.f(f'N{r}', f'IF({al}="","",INDEX(QtrData!$A:${HELPER_COL},{al},{TOT_COL["rr_tds"]}))', 13)
        for q, c in enumerate(['O', 'P', 'Q', 'R', 'S']):
            sh.f(f'{c}{r}', f'IF({al}="","",INDEX(QtrData!$A:${HELPER_COL},{al},6*$BB$7+{3 + q}))', 18)
        sh.f(f'T{r}', f'IF({al}="","",O{r}+P{r})', 18)
        sh.f(f'U{r}', f'IF({al}="","",Q{r}+R{r}+S{r})', 18)
        sh.f(f'V{r}', f'IF({al}="","",INDEX(QtrData!$A:${HELPER_COL},{al},6*$BB$7+8))', 18)
    sh.t(f'A{LAST + 2}', 'Source: nflverse play-by-play (regular season). OT = overtime. Totals match the Data tab for 99.6%+ of player-games; rare gaps come from laterals and stat corrections. '
                         'Opp rank = that opponent\'s season-to-date rank in what it allowed per game to the position for the chosen stat (1 = fewest allowed). Refreshed with the weekly Data update.', 6)
    cols = ('<cols><col min="1" max="1" width="4.5" customWidth="1"/><col min="2" max="2" width="12" customWidth="1"/><col min="3" max="3" width="20" customWidth="1"/>'
            '<col min="4" max="4" width="11" customWidth="1"/><col min="5" max="5" width="18" customWidth="1"/><col min="6" max="6" width="14" customWidth="1"/>'
            '<col min="7" max="13" width="9.5" customWidth="1"/><col min="14" max="14" width="21" customWidth="1"/><col min="15" max="22" width="10" customWidth="1"/>'
            '<col min="38" max="38" width="9" hidden="1" customWidth="1"/><col min="53" max="55" width="16" hidden="1" customWidth="1"/></cols>')
    dv = ('<dataValidations count="6">'
          '<dataValidation type="list" allowBlank="1" sqref="C4"><formula1>Lists!$I$2:$I$33</formula1></dataValidation>'
          '<dataValidation type="list" allowBlank="1" sqref="C5"><formula1>Lists!$F$2:$F$6</formula1></dataValidation>'
          '<dataValidation type="list" allowBlank="1" sqref="C6"><formula1>$BA$13:$BA$73</formula1></dataValidation>'
          '<dataValidation type="list" allowBlank="1" sqref="C7"><formula1>Lists!$G$2:$G$3</formula1></dataValidation>'
          '<dataValidation type="list" allowBlank="1" sqref="C8"><formula1>$BC$13:$BC$20</formula1></dataValidation>'
          '<dataValidation type="list" allowBlank="1" sqref="C9"><formula1>Lists!$E$2:$E$3</formula1></dataValidation></dataValidations>')
    cf = (f'<conditionalFormatting sqref="O{FIRST}:R{LAST}">'
          f'<cfRule type="expression" dxfId="3" priority="1"><formula>AND(ISNUMBER(O{FIRST}),IF($C$9="Over",O{FIRST}&gt;$C$10,O{FIRST}&lt;$C$10))</formula></cfRule>'
          f'<cfRule type="expression" dxfId="2" priority="2"><formula>AND(ISNUMBER(O{FIRST}),NOT(IF($C$9="Over",O{FIRST}&gt;$C$10,O{FIRST}&lt;$C$10)))</formula></cfRule></conditionalFormatting>'
          '<conditionalFormatting sqref="O7:R7"><cfRule type="colorScale" priority="3"><colorScale><cfvo type="num" val="0.2"/><cfvo type="num" val="0.5"/><cfvo type="num" val="0.85"/>'
          '<color rgb="FFF8696B"/><color rgb="FFFFEB84"/><color rgb="FF63BE7B"/></colorScale></cfRule></conditionalFormatting>'
          '<conditionalFormatting sqref="O5:R5"><cfRule type="dataBar" priority="4"><dataBar><cfvo type="min"/><cfvo type="max"/><color rgb="FF63BE7B"/></dataBar></cfRule></conditionalFormatting>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + NS +
            '<sheetPr><tabColor rgb="FF548235"/></sheetPr>' + f'<dimension ref="A1:BC{LAST + 2}"/>'
            '<sheetViews><sheetView zoomScale="80" zoomScaleNormal="80" workbookViewId="0"><pane xSplit="2" ySplit="12" topLeftCell="C13" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>'
            '<sheetFormatPr defaultColWidth="8.6328125" defaultRowHeight="14.5"/>' + cols + '<sheetData>' + sh.rows_xml({12: 45}) + '</sheetData>'
            + cf + dv + '<pageMargins left="0.75" right="0.75" top="1" bottom="1" header="0.5" footer="0.5"/></worksheet>')

def write_qtrdata(pkg, Q):
    open(f'{pkg}/xl/worksheets/{QD_FILE}', 'w', encoding='utf-8').write(qtrdata_xml(Q))

def add_quarter_tabs(pkg, Q):
    open(f'{pkg}/xl/worksheets/{QV_FILE}', 'w', encoding='utf-8').write(quarterview_xml())
    write_qtrdata(pkg, Q)
    wbp = f'{pkg}/xl/workbook.xml'; w = open(wbp, encoding='utf-8').read()
    if 'name="Quarter View"' not in w:
        w = w.replace('<sheet name="Team View" sheetId="4" r:id="rId4"/>', '<sheet name="Team View" sheetId="4" r:id="rId4"/><sheet name="Quarter View" sheetId="15" r:id="rId101"/>', 1)
        w = w.replace('<sheet name="Schedule" sheetId="9" r:id="rId9"/>', '<sheet name="Schedule" sheetId="9" r:id="rId9"/><sheet name="QtrData" sheetId="16" r:id="rId102"/>', 1)
        # sheet indexes after the new Quarter View tab shift by one
        w = re.sub(r'localSheetId="(\d+)"', lambda m: f'localSheetId="{int(m.group(1)) + 1 if int(m.group(1)) >= 4 else m.group(1)}"', w)
        open(wbp, 'w', encoding='utf-8').write(w)
    rp = f'{pkg}/xl/_rels/workbook.xml.rels'; rl = open(rp, encoding='utf-8').read()
    if 'rId101' not in rl:
        add = ('<Relationship Id="rId101" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet15.xml"/>'
               '<Relationship Id="rId102" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet16.xml"/>')
        rl = rl.replace('</Relationships>', add + '</Relationships>'); open(rp, 'w', encoding='utf-8').write(rl)
    cp = f'{pkg}/[Content_Types].xml'; ct = open(cp, encoding='utf-8').read()
    for fn in (QV_FILE, QD_FILE):
        tag = f'<Override PartName="/xl/worksheets/{fn}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        if tag not in ct: ct = ct.replace('</Types>', tag + '</Types>')
    open(cp, 'w', encoding='utf-8').write(ct)
    ap = f'{pkg}/docProps/app.xml'; a = open(ap, encoding='utf-8').read()
    if '<vt:lpstr>Quarter View</vt:lpstr>' not in a:
        a = a.replace('<vt:i4>14</vt:i4>', '<vt:i4>16</vt:i4>').replace('<vt:vector size="14" baseType="lpstr">', '<vt:vector size="16" baseType="lpstr">')
        a = a.replace('<vt:lpstr>Team View</vt:lpstr>', '<vt:lpstr>Team View</vt:lpstr><vt:lpstr>Quarter View</vt:lpstr>')
        a = a.replace('<vt:lpstr>Schedule</vt:lpstr>', '<vt:lpstr>Schedule</vt:lpstr><vt:lpstr>QtrData</vt:lpstr>')
        open(ap, 'w', encoding='utf-8').write(a)

if __name__ == '__main__':
    # usage: python3 refresh_dashboard.py <unzipped_workbook_dir> <nflverse_download_dir>
    # download dir must hold stats_player_week_{2025,2026}.csv, snap_counts_{2025,2026}.csv, games.csv,
    # play_by_play_{2025,2026}.csv.gz
    import os
    w = sys.argv[1].rstrip('/'); dl = sys.argv[2].rstrip('/')
    import re
    def sheet_files(w):
        # map sheet name -> worksheet file, via workbook.xml + rels (Excel renumbers files on save)
        wbx = open(w + '/xl/workbook.xml', encoding='utf-8').read()
        rel = open(w + '/xl/_rels/workbook.xml.rels', encoding='utf-8').read()
        tgt = {}
        for m in re.finditer(r'<Relationship\b[^>]*>', rel):
            t = m.group(0); i = re.search(r'Id="([^"]+)"', t).group(1); g = re.search(r'Target="([^"]+)"', t).group(1)
            tgt[i] = g.split('/')[-1]
        out = {}
        for m in re.finditer(r'<sheet\b[^>]*>', wbx):
            t = m.group(0); n = re.search(r'name="([^"]+)"', t).group(1); i = re.search(r'r:id="([^"]+)"', t).group(1)
            out[n.replace('&amp;', '&')] = tgt[i]
        return out
    SF = sheet_files(w)
    print('sheet map:', {k: SF[k] for k in ('Data', 'Schedule', 'QtrData', 'Quarter View') if k in SF})
    rewrite_sheet(w + '/xl/worksheets/' + SF['Data'], D, {'player_id','player','position','team','opponent_team'})
    rewrite_sheet(w + '/xl/worksheets/' + SF['Schedule'], S, {'key','gameday','team','opponent','home_away'})
    Qd = build_qtr(dl, D)
    if 'QtrData' in SF and 'Quarter View' in SF:
        QD_FILE = SF['QtrData']; QV_FILE = SF['Quarter View']
        open(f'{w}/xl/worksheets/{QD_FILE}', 'w', encoding='utf-8').write(qtrdata_xml(Qd))   # weekly refresh: QtrData rows only
    else:
        add_quarter_tabs(w, Qd)         # first time: create Quarter View + QtrData
    # force full recalculation when Excel opens the file
    wbx = open(w + '/xl/workbook.xml', encoding='utf-8').read()
    if 'fullCalcOnLoad' not in wbx:
        wbx = re.sub(r'<calcPr\b', '<calcPr fullCalcOnLoad="1"', wbx, count=1)
        open(w + '/xl/workbook.xml', 'w', encoding='utf-8').write(wbx)
    print('Data rows', len(D), '| Schedule rows', len(S), '| QtrData rows', len(Qd))
