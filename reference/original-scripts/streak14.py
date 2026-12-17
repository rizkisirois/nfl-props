import sys; sys.path.insert(0,'.')
from engine import *
pd.set_option('display.width',260)
OUTP={'Myles Price','A.J. Brown','TreVeyon Henderson','Drake Maye'}
OPP={'MIN':'NE','NE':'MIN'}
LAD={'y':[15,20,25,30,35,40,45,50,55,60,65,70,75,80,90,100,125,150,175,200,225,250],'r':[2,3,4,5,6,7,8,9,10]}
MINX={'passing_yards':150,'rushing_yards':20,'receiving_yards':20,'receptions':2}
ST=[]
for t in ('MIN','NE'):
    opp=OPP[t]
    for pid,_ in D[(D.season==CUR)&(D.team==t)].groupby('player_id'):
        h=D[D.player_id==pid].sort_values(['season','week']); h26=h[h.season==CUR]
        n=h.player.iloc[-1]; pos=h.position.iloc[-1]
        if n in OUTP or h26.team.iloc[-1]!=t or h26.week.max()<12 or len(h26)<4: continue
        for stat in ('passing_yards','rushing_yards','receiving_yards','receptions'):
            if (stat=='passing_yards')!=(pos=='QB'): continue
            v=h26[stat].values; best=None
            for X in LAD['r' if stat=='receptions' else 'y']:
                if X<MINX[stat]: continue
                k=0
                for x in v[::-1]:
                    if x>=X: k+=1
                    else: break
                if k>=3: best=(X,k)
            if not best: continue
            X,k=best
            e=evaluate(pid,stat,'Over',X-0.5,opp)
            ST.append(dict(player=n,team=t,pos=pos,stat=stat,X=X,streak=k,streak_vals=list(v[-k:].astype(int)),smin=int(v[-k:].min()),savg=v[-k:].mean(),
                           avg=v.mean(),med=float(np.median(v)),hits=int((v>=X).sum()),n=len(v),l10=e['l10_hits'],l10n=e['l10_n'],dash=e['dash'],sos=e['sos'],model=e['model'],role=e['role'],
                           weeks=h26.week.tolist(),vals=list(v.astype(int))))
S_=pd.DataFrame(ST).sort_values('model',ascending=False)
pd.to_pickle(S_,'tnf14_streaks.pkl')
print(S_[['player','stat','X','streak','streak_vals','smin','savg','avg','hits','n','l10','model']].round(2).to_string(index=False))
