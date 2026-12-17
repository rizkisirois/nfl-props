import sys; sys.path.insert(0,'.')
from engine import *
pd.set_option('display.width',250)
I10=pd.read_pickle('i10.pkl')
OUTP={'Parker Washington','Aaron Rodgers','Nick Mullens','Quinn Ewers','Jack Sawyer'}
IMP={'JAX':21.75,'PIT':15.75}; OPP={'JAX':'PIT','PIT':'JAX'}
sc=pd.read_csv(DL+'snap_counts_2026.csv'); snap=sc.sort_values('week').groupby('player').offense_pct.apply(lambda v: v.tail(2).mean())
rows=[]
for t in ('PIT','JAX'):
    opp=OPP[t]; ti=IMP[t]
    for pid,_ in D[(D.season==CUR)&(D.team==t)].groupby('player_id'):
        h=D[D.player_id==pid]; h26=h[h.season==CUR]
        if h26.team.iloc[-1]!=t or len(h26)<2: continue
        n=h.player.iloc[-1]; pos=h.position.iloc[-1]
        if n in OUTP: continue
        l10=h.tail(10); m=l10.rush_rec_tds.mean(); nn=len(l10); gs=ti/l10.team_implied.mean()
        f=dfac(opp,pos,'rush_rec_tds')[0]
        lam=(0.5*1.05*(m*nn+0.2*6)/(nn+6)*gs+0.5*(I10['car'].get(pid,0)*0.30+I10['tgt'].get(pid,0)*0.361)/len(h26)*gs)*f**0.5
        rows.append(dict(player=n,team=t,pos=pos,g=len(h26),tds=int(h26.rush_rec_tds.sum()),i10c=int(I10['car'].get(pid,0)),i10t=int(I10['tgt'].get(pid,0)),f=f,lam=lam,
                         wk=h26.week.tolist(),tdw=h26.rush_rec_tds.astype(int).tolist(),snap2=snap.get(n,np.nan),last_wk=h26.week.max()))
T=pd.DataFrame(rows)
T=T[((T.last_wk>=12)|(T.player=='Bhayshul Tuten'))&((T.snap2>=0.2)|T.snap2.isna()|(T.pos=='QB'))]
T=T[~((T.pos=='QB')&~T.player.isin(['Trevor Lawrence','Mason Rudolph']))]
T['cal']=T.team.map(lambda t: min(1.4,IMP[t]*0.105/T[T.team==t].lam.sum()))
T['lamc']=T.lam*T.cal; T['p_any']=1-np.exp(-T.lamc); tot=T.lamc.sum(); T['p_first']=T.lamc/tot*(1-np.exp(-tot))*0.95
T=T.sort_values('p_any',ascending=False); T.to_pickle('mnf14_td.pkl')
print(T[['player','team','pos','g','tds','i10c','i10t','f','snap2','lamc','p_any','p_first']].round(3).to_string(index=False)); print(T.groupby('team').cal.first())

