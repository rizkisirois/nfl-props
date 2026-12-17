import sys; sys.path.insert(0,'/home/claude/nfl')
from engine import *
exec(open('/home/claude/nfl/build_tnf14.py').read().split("WEEKS = list(range(1, 14))")[0].split("from picks_tnf14")[0].replace("from engine import *",""))
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule
from openpyxl.utils import get_column_letter as L
exec(open('/home/claude/nfl/build_tnf14.py').read().split("OUT = ")[1].split("WEEKS = list")[0].split("\n",1)[1])
OUT='/home/claude/nfl/Wk14_Top8_Games_Streaks.xlsx'
WEEKS=list(range(1,14)); TW=D[D.season==CUR].groupby('team').week.apply(set).to_dict()
S_=pd.read_pickle('/home/claude/nfl/wk14_streaks.pkl')
ORDER=[('TEN @ DET',53.5,'Sun 1:00 PM','DET -9.5'),('BUF @ GB',50.5,'Sun 8:20 PM','BUF -2.5'),('KC @ CIN',47.5,'Sun 1:00 PM','KC -2.5'),('LA @ SF',46.5,'Sun 4:25 PM','SF -5.5'),
       ('NO @ CAR',45.5,'Sun 1:00 PM','CAR -5.5'),('HOU @ WAS',44.5,'Sun 1:00 PM','HOU -3'),('TB @ BAL',43.5,'Sun 1:00 PM','BAL -2.5'),('LAC @ LV',43.5,'Sun 4:05 PM','LV -3')]
INJ={'Jahmyr Gibbs':'QUESTIONABLE: low ankle sprain, missed practice. In danger of missing; check Sunday inactives.',
     'Carnell Tate':'Questionable (neck), practised Friday: on track to play.'}
TEAMNOTE={'WAS':'WAS QB Jayden Daniels questionable (ankle): if he sits, downgrade WAS pass catchers.'}
wb=Workbook(); ws=wb.active; ws.title='Streaks'
ws['A1']='Week 14: active prop streaks (3+ straight games, 100% hit) in the 8 highest-total games'; ws['A1'].font=TITLE
ws['A2']=('Sorted within each game by streak length (longest first), ties broken by Model %. Alt line = highest standard step at or below the streak MINIMUM (floor), same method as the MIN @ NE tracker. Model % = Model Score (0.35 Dashboard + 0.25 SOS + 0.20 2026 hit + 0.20 last-10 hit) '
          'for the alt line vs this week\'s opponent, with no matchup adjustment. Qualifying lines: 150+ passing, 20+ rushing/receiving, 2+ receptions. Lines from VegasInsider (Dec 10). Data through Week 13.'); ws['A2'].font=NOTE
H=['Game','O/U','Player','Team','Opp','Pos','Prop','Alt Line','Streak (games)','Streak Values (oldest to newest)','Streak Min (floor)','Streak Avg','Season Avg','Season Hit at Alt Line','Last-10 Hit','Dashboard Model %','SOS Model %',
   'Model %','Fair Odds (US)','Book Alt Odds','Edge','Opp Rank vs Role (1=toughest)','Verdict','Injury / Notes','']+[f'Wk {w}' for w in WEEKS]
hdr(ws,4,H,[11,6,20,6,6,5,14,7,8,30,8,8,8,9,8,9,8,8,9,9,8,10,18,44,2]+[6]*len(WEEKS)); ws.row_dimensions[4].height=52
r=5; firsts=[]
for g,ou,kick,spr in ORDER:
    sub=S_[S_.game==g].sort_values(['streak','model'],ascending=[False,False])
    section(ws,r,f'{g}  |  O/U {ou}  |  {spr}  |  {kick}  |  {len(sub)} streaks',25+len(WEEKS),HF); r+=1
    for _,x in sub.iterrows():
        put(ws,r,1,g,BLACK,align=CEN); put(ws,r,2,ou,BLACK,'0.0',align=CEN); put(ws,r,3,x.player,BOLD); put(ws,r,4,x.team,align=CEN); put(ws,r,5,x.opp,align=CEN); put(ws,r,6,x.pos,align=CEN)
        put(ws,r,7,STATNAME[x.stat]); put(ws,r,8,f'{x.X}+',BOLD,align=CEN); put(ws,r,9,int(x.streak),align=CEN); put(ws,r,10,', '.join(map(str,x.streak_vals)))
        put(ws,r,11,int(x.smin),align=CEN); put(ws,r,12,round(float(x.savg),1),fmt='0.0',align=CEN); put(ws,r,13,round(float(x.avg),1),fmt='0.0',align=CEN)
        put(ws,r,14,f'{int(x.hits)}/{int(x.n)}',align=CEN); put(ws,r,15,f'{int(x.l10)}/{int(x.l10n)}',align=CEN)
        put(ws,r,16,round(float(x.dash),4),fmt='0.0%',align=CEN); put(ws,r,17,round(float(x.sos),4),fmt='0.0%',align=CEN); put(ws,r,18,round(float(x.model),4),BOLD,'0.0%',align=CEN)
        put(ws,r,19,f'=IF(R{r}>=0.5,-100*R{r}/(1-R{r}),100*(1-R{r})/R{r})',BLACK,'+0;-0',align=CEN)
        put(ws,r,20,None,BLUE,'+0;-0',YEL,CEN)
        put(ws,r,21,f'=IF(ISNUMBER(T{r}),R{r}-IF(T{r}>0,100/(T{r}+100),-T{r}/(-T{r}+100)),"")',BLACK,'+0.0%;-0.0%',align=CEN)
        put(ws,r,22,None if pd.isna(x.rrank) else int(x.rrank),align=CEN)
        put(ws,r,23,f'=IF(R{r}>=0.8,"Strong: parlay anchor",IF(R{r}>=0.7,"Good",IF(R{r}>=0.6,"Fair","Streak only: fade risk")))',BOLD,align=CEN)
        note=INJ.get(x.player,'') or TEAMNOTE.get(x.team,'')
        if x.team in TEAMNOTE and x.player not in INJ: note=TEAMNOTE[x.team]
        c=put(ws,r,24,note,Font(name='Arial',size=10,color='C00000',bold=x.player=='Jahmyr Gibbs'))
        wk=dict(zip(x.weeks,x.vals))
        for k,w in enumerate(WEEKS):
            v=wk.get(w,'BYE' if w not in TW.get(x.team,set()) else 'DNP'); put(ws,r,26+k,v,BLUE,'0',align=CEN)
        a,b=L(26),L(25+len(WEEKS))
        ws.conditional_formatting.add(f'{a}{r}:{b}{r}',FormulaRule(formula=[f'AND(ISNUMBER({a}{r}),{a}{r}>={x.X})'],fill=GF))
        ws.conditional_formatting.add(f'{a}{r}:{b}{r}',FormulaRule(formula=[f'AND(ISNUMBER({a}{r}),{a}{r}<{x.X})'],fill=RF_))
        ws.row_dimensions[r].height=30; r+=1
ws.conditional_formatting.add(f'R5:R{r}',ColorScaleRule(start_type='num',start_value=0.4,start_color='F8696B',mid_type='num',mid_value=0.65,mid_color='FFFFFF',end_type='num',end_value=0.92,end_color='63BE7B'))
ws.cell(row=r+1,column=1,value='Verdict: Strong 80%+, Good 70-79%, Fair 60-69%, below 60% = the streak is running hotter than his season (fade risk). Enter your book\'s alt-line price in yellow to get the edge. Injury statuses as of Fri AM; final inactives 90 min before kickoff.').font=NOTE
ws.freeze_panes='D5'
wb.save(OUT); print('saved',r)
