import sys; sys.path.insert(0,'.')
from engine import *
from scipy.stats import poisson, norm
pd.set_option('display.width',250)
I10=pd.read_pickle('i10.pkl'); OUTP={'Jadarian Price','KaVontae Turpin','Jonathan Mingo','Jake Ferguson','Drew Lock','Emanuel Wilson','Jalen Milroe'}
IMP={'SEA':29.0,'DAL':22.5}; OPP={'SEA':'DAL','DAL':'SEA'}
rows=[]
for t in ('DAL','SEA'):
    opp=OPP[t]; ti=IMP[t]
    for pid,_ in D[(D.season==CUR)&(D.team==t)].groupby('player_id'):
        h=D[D.player_id==pid]; h26=h[h.season==CUR]
        if h26.team.iloc[-1]!=t or len(h26)<2: continue
        n=h.player.iloc[-1]; pos=h.position.iloc[-1]
        l10=h.tail(10); m=l10.rush_rec_tds.mean(); nn=len(l10); gs=ti/l10.team_implied.mean()
        f=dfac(opp,pos,'rush_rec_tds')[0]
        lam=(0.5*1.05*(m*nn+0.2*6)/(nn+6)*gs+0.5*(I10['car'].get(pid,0)*0.30+I10['tgt'].get(pid,0)*0.361)/len(h26)*gs)*f**0.5
        if pos=='QB': lam=lam  # rushing/receiving TDs only
        rows.append(dict(player=n,team=t,pos=pos,g=len(h26),tds=int(h26.rush_rec_tds.sum()),i10c=int(I10['car'].get(pid,0)),i10t=int(I10['tgt'].get(pid,0)),f=f,lam=lam,
                         wk=h26.week.tolist(),tdw=h26.rush_rec_tds.astype(int).tolist(),last_wk=h26.week.max()))
T=pd.DataFrame(rows)
# active filter: played in one of the team's last 3 games, and not ruled out
T=T[(T.last_wk>=T.team.map(lambda t: D[(D.season==CUR)&(D.team==t)].week.max())-3)]
price_lam=T.loc[T.player=='Jadarian Price','lam'].sum()
T.loc[T.player=='Zach Charbonnet','lam']+=0.7*price_lam   # most of Price's goal-line share moves to Charbonnet
T=T[~T.player.isin(OUTP)]
_sc=pd.read_csv(DL+'snap_counts_2026.csv'); _sc=_sc[_sc.game_type=='REG'] if 'game_type' in _sc else _sc
_snap=_sc.sort_values('week').groupby('player').offense_pct.apply(lambda v: v.tail(2).mean())
T['snap2']=T.player.map(_snap).fillna(0)
T=T[(T.snap2>=0.2)|(T.pos=='QB')]
T['cal']=T.team.map(lambda t: min(1.4,IMP[t]*0.105/T[T.team==t].lam.sum()))
T['lamc']=T.lam*T.cal; T['p_any']=1-np.exp(-T.lamc)
tot=T.lamc.sum(); p_game=1-np.exp(-tot)
T['p_first']=T.lamc/tot*p_game*0.95
T=T.sort_values('p_any',ascending=False); T.to_pickle('mnf13_td.pkl')
print(T[['player','team','pos','g','tds','i10c','i10t','f','lamc','p_any','p_first']].round(3).head(20).to_string(index=False)); print('total lam',tot,'cal',T.groupby('team').cal.first().to_dict())

# ---------------- defense ----------------
P=pd.read_csv(DL+'play_by_play_2026.csv.gz',usecols=['game_id','season_type','week','posteam','defteam','sack','interception','fumble_lost','touchdown','td_team','return_touchdown','play_type','passer_player_name','passer_player_id','qtr'],low_memory=False)
P=P[P.season_type=='REG']
g=P.groupby(['game_id','defteam']).agg(sacks=('sack','sum'),ints=('interception','sum'),fl=('fumble_lost','sum')).reset_index()
g['tk']=g.ints+g.fl
# defensive/ST TDs: td_team == defteam (defense scored) or return td
dtd=P[(P.touchdown==1)&(P.td_team==P.defteam)].groupby(['game_id','defteam']).size().rename('dtd')
sttd=P[(P.return_touchdown==1)&(P.play_type.isin(['punt','kickoff']))&(P.td_team!=P.posteam)].groupby(['game_id','td_team']).size().rename('sttd')
g=g.merge(dtd.reset_index(),how='left',on=['game_id','defteam']).fillna({'dtd':0})
g=g.merge(sttd.reset_index().rename(columns={'td_team':'defteam'}),how='left',on=['game_id','defteam']).fillna({'sttd':0})
g['dsttd']=g.dtd+g.sttd
off=P.groupby(['game_id','posteam']).agg(sk_allowed=('sack','sum'),int_thrown=('interception','sum'),fl_lost=('fumble_lost','sum')).reset_index()
L=g[['sacks','ints','tk','dsttd']].mean()
DEF={}
for t in ('DAL','SEA'):
    d=g[g.defteam==t]; o=off[off.posteam==OPP[t]]
    DEF[t]=dict(games=len(d),sacks=d.sacks.mean(),ints=d.ints.mean(),take=d.tk.mean(),dsttd=d.dsttd.mean(),
                opp_sk_allowed=o.sk_allowed.mean(),opp_int=o.int_thrown.mean(),opp_give=(o.int_thrown+o.fl_lost).mean(),
                sacks_wk=d.sort_values('game_id').sacks.astype(int).tolist(),ints_wk=d.sort_values('game_id').ints.astype(int).tolist(),take_wk=d.sort_values('game_id').tk.astype(int).tolist(),
                gid=d.sort_values('game_id').game_id.tolist())
print('league',L.round(3).to_dict()); 
for t,v in DEF.items(): print(t,{k:(round(x,3) if isinstance(x,float) else x) for k,x in v.items() if k not in('gid',)})
# QB INT logs
for q in ('D.Prescott','S.Darnold'):
    x=P[P.passer_player_name==q].groupby('game_id').interception.sum(); print(q,x.astype(int).tolist(), x.mean())
# points
G=pd.read_csv(DL+'games.csv'); G=G[(G.season==2026)&(G.game_type=='REG')&G.result.notna()]
pts={}
for t in ('DAL','SEA'):
    h=G[G.home_team==t]; a=G[G.away_team==t]
    scored=pd.concat([h.home_score,a.away_score]); allowed=pd.concat([h.away_score,a.home_score])
    pts[t]=dict(scored=scored.mean(),allowed=allowed.mean(),n=len(scored),sd=scored.std())
print(pts)
lg_pts=pd.concat([G.home_score,G.away_score]).mean(); print('lg pts',lg_pts)
pd.to_pickle(dict(DEF=DEF,L=L.to_dict(),pts=pts,lg_pts=lg_pts),'mnf13_def.pkl')
# defenders
S2=pd.read_csv(DL+'stats_player_week_2026.csv',low_memory=False); S2=S2[S2.season_type=='REG']
S2['tkl']=S2.def_tackles_solo.fillna(0)+S2.def_tackle_assists.fillna(0)
for t in ('DAL','SEA'):
    x=S2[S2.team==t].groupby('player_display_name').agg(pos=('position','last'),g=('week','count'),tkl=('tkl','mean'),sk=('def_sacks','sum'),qbh=('def_qb_hits','sum'),last=('week','max')).sort_values('tkl',ascending=False)
    print(t); print(x.head(8).round(2).to_string()); print(x.sort_values('sk',ascending=False).head(6).round(2).to_string())
