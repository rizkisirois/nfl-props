import sys; sys.path.insert(0,'/home/claude/nfl')
from engine import *
P = []
for yr in (2025, 2026):
    p = pd.read_csv(DL+f'play_by_play_{yr}.csv.gz', usecols=['game_id','season','week','season_type','qtr','posteam','defteam','passer_player_id','rusher_player_id','receiver_player_id','passing_yards','rushing_yards','receiving_yards','complete_pass','yardline_100','rush_attempt','pass_attempt','touchdown','td_player_id','play_type'], low_memory=False)
    P.append(p[p.season_type=='REG'])
P = pd.concat(P)
q = P[P.qtr==1]
a = q.groupby(['game_id','season','week','passer_player_id']).passing_yards.sum().rename('pass_yds').reset_index().rename(columns={'passer_player_id':'player_id'})
b = q.groupby(['game_id','season','week','rusher_player_id']).rushing_yards.sum().rename('rush_yds').reset_index().rename(columns={'rusher_player_id':'player_id'})
c = q.groupby(['game_id','season','week','receiver_player_id']).agg(rec_yds=('receiving_yards','sum'), rec=('complete_pass','sum')).reset_index().rename(columns={'receiver_player_id':'player_id'})
G1 = D[['player_id','game_id','season','week','team','opponent_team','position','player']].copy()
for t in (a,b,c): G1 = G1.merge(t.drop(columns=['season','week']), on=['player_id','game_id'], how='left')
G1 = G1.fillna({'pass_yds':0,'rush_yds':0,'rec_yds':0,'rec':0}).sort_values(['player_id','season','week'])
G1.to_pickle('/home/claude/nfl/q1.pkl')
# Q1 allowed per defense by position (2026)
g = G1[G1.season==2026].groupby(['opponent_team','game_id','position'])[['pass_yds','rush_yds','rec_yds']].sum().reset_index()
QD = g.groupby(['opponent_team','position']).mean(numeric_only=True); QD.to_pickle('/home/claude/nfl/q1def.pkl')
# inside-10 usage 2026
p26 = P[P.season==2026]
i10 = p26[p26.yardline_100<=10]
car = i10[i10.rush_attempt==1].groupby('rusher_player_id').size(); tgt = i10[i10.pass_attempt==1].groupby('receiver_player_id').size()
tdr = P[(P.season==2026)&(P.touchdown==1)].sort_values(['game_id']).copy()
pd.to_pickle(dict(car=car, tgt=tgt), '/home/claude/nfl/i10.pkl')
print('ok', G1.shape, QD.shape)
