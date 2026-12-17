import sys; sys.path.insert(0,'.')
from engine import *
pd.set_option('display.width',260)
GAMES=[('TEN','DET'),('BUF','GB'),('KC','CIN'),('LA','SF'),('NO','CAR'),('HOU','WAS'),('TB','BAL'),('LAC','LV')]
LAD={'y':[15,20,25,30,35,40,45,50,55,60,65,70,75,80,90,100,110,125,150,175,200,225,250,275,300],'r':[2,3,4,5,6,7,8,9,10]}
MINX={'passing_yards':150,'rushing_yards':20,'receiving_yards':20,'receptions':2}
ST=[]
for a,h_ in GAMES:
    for t in (a,h_):
        ng=next_game(t,14); opp=ng.opp; last_team_wk=D[(D.season==CUR)&(D.team==t)].week.max()
        for pid,_ in D[(D.season==CUR)&(D.team==t)].groupby('player_id'):
            h=D[D.player_id==pid].sort_values(['season','week']); h26=h[h.season==CUR]
            n=h.player.iloc[-1]; pos=h.position.iloc[-1]
            if h26.team.iloc[-1]!=t or h26.week.max()<last_team_wk or len(h26)<3: continue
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
                rr=RF[(RF.defense==opp)&(RF.role==e['role'])&(RF.stat==stat)]
                ST.append(dict(game=f'{a} @ {h_}',player=n,team=t,opp=opp,pos=pos,role=e['role'],stat=stat,X=X,streak=k,streak_vals=list(v[-k:].astype(int)),smin=int(v[-k:].min()),savg=v[-k:].mean(),
                    avg=v.mean(),med=float(np.median(v)),hits=int((v>=X).sum()),n=len(v),l10=e['l10_hits'],l10n=e['l10_n'],dash=e['dash'],sos=e['sos'],model=e['model'],
                    rrank=int(rr.rank_tough.iloc[0]) if len(rr) else None,opp_rank=e['opp_rank'],weeks=h26.week.tolist(),vals=list(v.astype(int)),pid=pid))
S_=pd.DataFrame(ST); S_.to_pickle('wk14_streaks.pkl')
print(len(S_)); print(S_.groupby('game').size())
print(S_.sort_values(['game','model'],ascending=[True,False])[['game','player','stat','X','streak','smin','savg','hits','n','model','rrank']].round(2).to_string(index=False))
