import sys; sys.path.insert(0,'.')
from engine import *
pd.set_option('display.width',260)
L=[('Trevor Lawrence','passing_yards',229.5),('Mason Rudolph','passing_yards',179.5),
('Bhayshul Tuten','rushing_yards',50.5),('Jaylen Warren','rushing_yards',54.5),('Rico Dowdle','rushing_yards',30.5),('Chris Rodriguez Jr.','rushing_yards',30.5),('Trevor Lawrence','rushing_yards',15.5),('Ameer Abdullah','rushing_yards',12.5),
('Jakobi Meyers','receiving_yards',53.5),('DK Metcalf','receiving_yards',41.5),('Brenton Strange','receiving_yards',32.5),('Pat Freiermuth','receiving_yards',22.5),('Brian Thomas Jr.','receiving_yards',16.5),
('Germie Bernard','receiving_yards',25.5),('Jaylen Warren','receiving_yards',19.5),('Michael Pittman','receiving_yards',25.5),('Josh Cameron','receiving_yards',22.5),('Darnell Washington','receiving_yards',18.5),('Roman Wilson','receiving_yards',22.5),('Bhayshul Tuten','receiving_yards',14.5),
('Jakobi Meyers','receptions',4.5),('DK Metcalf','receptions',3.5),('Brenton Strange','receptions',2.5),('Pat Freiermuth','receptions',2.5),('Brian Thomas Jr.','receptions',1.5),('Germie Bernard','receptions',2.5),
('Jaylen Warren','receptions',2.5),('Michael Pittman','receptions',2.5),('Josh Cameron','receptions',1.5),('Darnell Washington','receptions',1.5),('Bhayshul Tuten','receptions',1.5)]
QBW={'PIT':[12,13],'JAX':[12,13]}
rows=[]
for n,s,l in L:
    h=D[(D.player==n)&(D.season==CUR)]; pid=h.player_id.iloc[-1]; t=h.team.iloc[-1]; opp='JAX' if t=='PIT' else 'PIT'
    qb=h[h.week.isin(QBW[t])][s]
    for side in ('Over','Under'):
        e=evaluate(pid,s,side,l,opp); rr=RF[(RF.defense==opp)&(RF.role==e['role'])&(RF.stat==s)]
        e['rrank']=int(rr.rank_tough.iloc[0]) if len(rr) else None; e['qb_vals']=qb.astype(int).tolist(); rows.append(e)
R=pd.DataFrame(rows); R.to_pickle('mnf14_cands.pkl')
B=R.loc[R.groupby(['player','stat']).model.idxmax()]
print(B[['player','role','stat','side','line','avg','games','hits','l10_hits','dash','sos','model','opp_rank','rrank','qb_vals']].round(3).sort_values(['stat','model'],ascending=[True,False]).to_string(index=False))
for _,x in B.iterrows(): print(x.player,x.stat,list(np.round(x.vals[-12:]).astype(int)), list(x.weeks[-12:]) if len(x.weeks)>0 else '')
