"""MNF Week 14: PIT @ JAX (Mon Dec 14, 2026, 8:15 PM ET, EverBank Stadium). Heavy rain forecast.
(player, stat, side, line, adj, role_est, status, defender_note, why, book_odds, line_source)"""
SB = 'SportsBettingDime board (Dec 14; book not named)'
FD = 'Book: FanDuel (via FTN / Yahoo, Dec 14)'
MG = 'Book: BetMGM (via SportsBettingDime)'
GD = 'Guardrail line (check FanDuel)'
PICKS = [
 # ---------- passing ----------
 ('Mason Rudolph', 'passing_yards', 'Under', 179.5, 0.0, 0.57, 'LEAN (Role Estimate)', 'JAX QB1s: 14th',
  'FOR: heavy rain all game (about 1 inch forecast overnight, gusts to ~17 mph); PIT implied only 15.75 pts; models say Under (86%, 90%), but they include relief games (0, 0, 2), so I use a Role Estimate of 57%. AGAINST: 286 in his last start; 142 the start before.', -115, SB),
 ('Trevor Lawrence', 'passing_yards', 'Over', 229.5, -0.05, None, 'PASS', 'PIT QB1s: 24th',
  'Models 60% Over (7 of 12 over), but heavy rain (-0.03) and Parker Washington out (-0.02: 258 and 149 since he went down) leave 54%, below the -113 break-even. The Under is 46%: no bet either side.', -113, FD),
 # ---------- rushing ----------
 ('Trevor Lawrence', 'rushing_yards', 'Under', 15.5, 0.015, None, 'BET', 'PIT QB1s: 7th toughest vs QB runs',
  'FOR: 8 of 12 under 15.5 (13.3 avg); both models Under (60%, 84%); PIT is tough on QB runs (+0.015). AGAINST: 46 last week; rain can mean more scrambles.', None, GD),
 ('Chris Rodriguez Jr.', 'rushing_yards', 'Under', 30.5, 0.02, None, 'BET (if Tuten active)', 'PIT RB2s: 7th toughest',
  'FOR: 7 of 12 under 30.5; both models Under (70%, 80%); Tuten is trending toward playing and J.K. Dobbins debuts, so Rodriguez\'s carries shrink (+0.02). AGAINST: 38 two weeks ago; if Tuten is inactive, Rodriguez leads the backfield: drop this bet.', None, GD),
 ('Rico Dowdle', 'rushing_yards', 'Under', 30.5, 0.005, None, 'BET (if active)', 'JAX RB2s: 4th toughest (team run D)',
  'FOR: 5 of 9 under 30.5; both models Under (65%, 69%); JAX is the 4th toughest run D (+0.015). AGAINST: questionable (illness, cleared the concussion protocol); 71 two weeks ago; rain favours runs (-0.01).', -112, SB),
 ('Bhayshul Tuten', 'rushing_yards', 'Over', 50.5, -0.02, None, 'PASS', 'PIT RB1s: 4th toughest',
  'Model 56% Over (7 of 10 over), but he is questionable after missing two games and Dobbins joins the rotation; PIT is 4th toughest vs RB1s. No edge.', -115, SB),
 ('Jaylen Warren', 'rushing_yards', 'Over', 54.5, -0.02, None, 'PASS', 'JAX RB1s: toughest',
  'Models split (50% Over); JAX is the toughest defense in the NFL vs RB1s. 46 and 63 with Rudolph. No edge.', None, GD),
 # ---------- receiving yards ----------
 ('Brian Thomas Jr.', 'receiving_yards', 'Under', 16.5, 0.03, None, 'BET', 'PIT WR3s: 18th',
  'FOR: 6 of 11 under but 7, 0 the last two even with Washington out; both models Under (76%, 65%); heavy rain (+0.03). AGAINST: 29 and 40 earlier show one catch can beat it.', -110, SB),
 ('Bhayshul Tuten', 'receiving_yards', 'Over', 14.5, -0.015, None, 'LEAN (if active)', 'PIT RBs: 29th (soft)',
  'FOR: 8 of 10 over 14.5; both models Over (61%, 67%); PIT is soft vs RB receiving and allows the 2nd-highest completion rate to RBs. AGAINST: questionable; rain (-0.015); Dobbins could take passing downs.', None, GD),
 ('Roman Wilson', 'receiving_yards', 'Over', 22.5, -0.05, None, 'LEAN', 'JAX WR3s: n/a',
  'FOR: 7 of 8 over 22.5 (37, 31 with Rudolph); both models Over (56%, 64%). AGAINST: heavy rain (-0.03), backup QB (-0.02); may not be offered.', None, GD),
 ('Pat Freiermuth', 'receiving_yards', 'Under', 22.5, 0.06, None, 'LEAN', 'JAX TE1s: toughest',
  'FOR: JAX is the toughest D vs TE1s (+0.03); rain (+0.03); both models Under (57%, 69%). AGAINST: 8 of 12 OVER 22.5 this season; Rudolph targets him on 27% of routes.', -115, SB),
 ('Jaylen Warren', 'receiving_yards', 'Over', 19.5, -0.035, None, 'PASS', 'JAX RBs: 23rd',
  'Model 60% Over, but Rudolph rarely throws to backs (0 and 24 yds) and rain: 57%. Pass.', None, GD),
 ('DK Metcalf', 'receiving_yards', 'Under', 41.5, 0.0, None, 'PASS', 'JAX WR1s: 30th (soft)',
  'Model 55% Under; rain helps the Under (+0.03) but JAX is soft vs WR1s (-0.03). 36 and 59 with Rudolph. No edge.', -115, SB),
 ('Jakobi Meyers', 'receiving_yards', 'Under', 53.5, 0.0, None, 'PASS (guardrail: role grew)', 'PIT WR1s: 11th',
  'Models lean Under (54%), but with Washington out he went 60 and 83 (9 catches last week) and the market loves the Over (FanDuel 53.5 -113). Role grew: no Under; the models block the Over.', -113, FD),
 ('Brenton Strange', 'receiving_yards', 'Under', 32.5, 0.0, None, 'PASS (guardrail: role grew)', 'PIT TE1s: 10th',
  'Model 52%: coin flip, and his role grew with Washington out.', -115, SB),
 ('Michael Pittman', 'receiving_yards', 'Under', 25.5, 0.03, None, 'PASS (guardrail: role grew)', 'JAX WR4s: n/a',
  'Model 60% Under with rain, but Rudolph targets him on 29% of routes. Role grew: no Under.', None, GD),
 ('Germie Bernard', 'receiving_yards', 'Over', 25.5, -0.06, None, 'PASS', 'JAX WR2s: toughest',
  'Rudolph targets him on just 8% of routes (7 yds last week); JAX is the toughest D vs WR2s; rain. 52% before adjustments.', None, GD),
 # ---------- receptions ----------
 ('Bhayshul Tuten', 'receptions', 'Over', 1.5, 0.03, None, 'LEAN (BET if active)', 'PIT RBs: softest on catches',
  'FOR: 8 of 10 over 1.5; both models Over (63%, 69%); PIT is the softest D vs RB catches (+0.03). AGAINST: questionable after missing 2 games; Dobbins debut.', None, GD),
 ('Brian Thomas Jr.', 'receptions', 'Under', 1.5, 0.015, None, 'BET', 'PIT WR3s: 30th on catches',
  'FOR: 7 of 11 under 1.5 (1, 1, 0 the last three); both models Under (68%, 61%); rain (+0.015). AGAINST: 3 catches in three games this year; PIT is soft vs WR3 catches.', -120, MG),
 ('Pat Freiermuth', 'receptions', 'Under', 2.5, 0.045, None, 'LEAN', 'JAX TE1s: 5th toughest on catches',
  'FOR: JAX tough vs TE catches (+0.03), rain (+0.015); 6 of 12 under. AGAINST: -139 needs 58.2%; 4 catches last week.', -139, SB),
 ('Josh Cameron', 'receptions', 'Over', 1.5, -0.015, None, 'LEAN. Role grew', 'PIT WR2s: 21st on catches',
  'FOR: 3, 3, 5, 2 since Washington went down (role grew); both models Over (57%, 52%). AGAINST: 0-1 catch in 5 of his first 8; rain (-0.015).', None, GD),
 ('DK Metcalf', 'receptions', 'Under', 3.5, 0.0, None, 'PASS', 'JAX WR1s: 25th on catches',
  'Model 58% vs -133 (57.1% needed): edge about +1%. Too thin.', -133, SB),
 ('Jakobi Meyers', 'receptions', 'Under', 4.5, 0.0, None, 'PASS (guardrail: role grew)', 'PIT WR1s: 20th on catches',
  'Models lean Under (62%) but he caught 6 and 9 since Washington went down. No Under; the Over (-135) is only 38% by the models.', -135, MG),
 ('Brenton Strange', 'receptions', 'Over', 2.5, -0.045, None, 'PASS', 'PIT TE1s: 3rd toughest on catches',
  '2+ catches in 11 straight, but 2.5 needs 3: 54% after rain and a tough PIT TE defense vs a -175 price (63.6%).', -175, SB),
 ('Germie Bernard', 'receptions', 'Over', 2.5, -0.045, None, 'PASS', 'JAX WR2s: 17th on catches',
  'FanDuel +114 is tempting, but Rudolph barely targets him (1, 1 catches in his starts). 53% before the role cut.', 114, FD),
 ('Michael Pittman', 'receptions', 'Under', 2.5, 0.015, None, 'PASS (guardrail: role grew)', 'JAX WR4s: n/a',
  'Model 60% Under, but he is a top Rudolph target. No Under.', None, GD),
]
Q1 = [
 ('Pat Freiermuth', 'rec_yds', '1Q Receiving Yards', 'Under', 8.5, 0.045, 'FOR: 9 of 12 under 8.5 in Q1 (4.0 avg); JAX allows 4.9 Q1 yds to TEs (league 11.8: +0.03); rain (+0.015). AGAINST: 9, 9 and 10 in three Q1s.'),
 ('Bhayshul Tuten', 'rush_yds', '1Q Rushing Yards', 'Over', 13.5, -0.05, 'FOR: 8 of 10 over 13.5 in Q1. AGAINST: questionable, Dobbins in the mix (-0.03), PIT allows 16.6 Q1 rush yds (tough, -0.03), rain (+0.01). Only if active.'),
 ('DK Metcalf', 'rec_yds', '1Q Receiving Yards', 'Under', 10.5, 0.045, 'FOR: 7 of 12 under 10.5 in Q1; JAX allows 18.8 Q1 yds to WRs (league 31.7: +0.03); rain (+0.015). AGAINST: 27 and 17 in his last two Q1s.'),
 ('Trevor Lawrence', 'pass_yds', '1Q Passing Yards', 'Over', 50.5, -0.05, 'FOR: 8 of 12 over 50.5 in Q1. AGAINST: rain (-0.03), Washington out (-0.02); 24 last week.'),
 ('Jaylen Warren', 'rush_yds', '1Q Rushing Yards', 'Under', 15.5, 0.03, 'PASS: only 6 of 12 under despite JAX allowing just 15.4 Q1 rush yds (+0.03).'),
 ('Jakobi Meyers', 'rec_yds', '1Q Receiving Yards', 'Under', 12.5, 0.0, 'PASS (guardrail): 6 of 12 under, but his role grew with Washington out.'),
]
WEATHER = [('PIT @ JAX', '8:15 PM', 'EverBank Stadium (open)', 'about 66-70F', '93-97% rain; ~1 inch overnight (heavy at times)', 'gusts 17-27 mph',
            'Heavy rain: passing yds/receiving yds Overs -0.03, receptions Overs -0.015, run game +0.01. The total fell from 40.5 to 37.5. MySportsWeather not reachable from here; live forecast used.')]
INJ = [
 ('JAX', 'Parker Washington', 'WR', 'OUT (shoulder)', 'Third straight miss: Meyers, Strange, Cameron gain (no Unders on them).'),
 ('JAX', 'Bhayshul Tuten', 'RB', 'Questionable (ankle/foot), trending toward playing', 'If active: Tuten Overs live, Rodriguez Under. If out: drop both.'),
 ('JAX', 'J.K. Dobbins', 'RB', 'Signed last week; debut expected', 'Splits work with Tuten and Rodriguez.'),
 ('PIT', 'Rico Dowdle', 'RB', 'Questionable (illness; cleared concussion protocol)', 'Dowdle Under only if active.'),
 ('PIT', 'Jack Sawyer', 'OLB', 'OUT (knee)', 'Less PIT pass rush.'),
 ('PIT', 'Brandin Echols, Donte Kent', 'CB', 'OUT', 'Thin PIT secondary: small help to JAX WRs (offset by rain).'),
 ('PIT', 'Aaron Rodgers', 'QB', 'Released', 'Mason Rudolph starts (2-0: 142 and 286 yds).'),
]
PAR = [
 ('A: Rain game unders', [('Mason Rudolph', 'passing_yards', 'Under', 179.5), ('Pat Freiermuth', 'receiving_yards', 'Under', 22.5)], 'Positively correlated: if the rain caps Rudolph, his TE goes under too.'),
 ('B: JAX backfield with Tuten back', [('Chris Rodriguez Jr.', 'rushing_yards', 'Under', 30.5), ('Bhayshul Tuten', 'receptions', 'Over', 1.5)], 'Positively correlated: both need Tuten active and leading the backfield. Confirm inactives first.'),
 ('C: Low-volume Jaguars', [('Brian Thomas Jr.', 'receptions', 'Under', 1.5), ('Trevor Lawrence', 'rushing_yards', 'Under', 15.5)], 'Little correlation; both high-probability.'),
]
SOURCES = [
 ('nflverse data releases (through Week 14 Sunday)', 'https://github.com/nflverse/nflverse-data/releases'),
 ('SportsBettingDime: PIT-JAX props and TD odds', 'https://www.sportsbettingdime.com/news/nfl/steelers-vs-jaguars-player-props-touchdown-picks-mnf/'),
 ('FTN: best props (FanDuel lines)', 'https://ftnfantasy.com/nfl/best-nfl-week-14-player-props-steelers-jaguars-2026-12-14'),
 ('Yahoo/Action: props (FanDuel/BetMGM/DK)', 'https://sports.yahoo.com/betting/articles/steelers-vs-jaguars-player-props-030016416.html'),
 ('Yahoo: best bets (Lawrence under 229.5 FanDuel)', 'https://sports.yahoo.com/nfl/betting/article/steelers-jaguars-monday-night-football-betting-odds-picks-and-predictions-best-bets-player-props-022846906.html'),
 ('Bleacher Nation: odds and injury report', 'https://www.bleachernation.com/betting/2026/12/14/steelers-vs-jaguars-odds/'),
 ('Rotowire: odds and news', 'https://www.rotowire.com/betting/nfl/game/jaguars-vs-steelers-odds-2026-12-14-2978816'),
 ('Yahoo: Steelers final injury statuses', 'https://sports.yahoo.com/nfl/articles/watch-todays-steelers-vs-jaguars-090532158.html'),
 ('CBS Sports: most-bet prop lines', 'https://www.cbssports.com/betting/news/steelers-jaguars-props-monday-night-football-same-game-parlay-picks-best-bets/'),
]
TDPRICE = {'Bhayshul Tuten': (155, 488), 'Jakobi Meyers': (194, 733), 'Jaylen Warren': (223, 809), 'Josh Cameron': (355, 1150), 'Brenton Strange': (376, 1150),
           'DK Metcalf': (376, 1567), 'Rico Dowdle': (525, 1900), 'Pat Freiermuth': (480, 2400), 'Trevor Lawrence': (475, 1900), 'Brian Thomas Jr.': (567, 1900),
           'Darnell Washington': (669, 3233), 'Germie Bernard': (614, 2400)}
SADJ = {('Brenton Strange', 'receptions'): -0.015, ('Jaylen Warren', 'rushing_yards'): -0.02, ('Jakobi Meyers', 'receptions'): -0.015,
        ('Jakobi Meyers', 'receiving_yards'): -0.03, ('Josh Cameron', 'receptions'): -0.015, ('Roman Wilson', 'receiving_yards'): -0.05}
SWHY = {('Brenton Strange', 'receptions'): '2+ catches in all 11 games he played (missed Wk 13); role grew with Washington out. Rain is the risk (-0.015).',
        ('Jaylen Warren', 'rushing_yards'): '25+ in his last 3 (28, 46, 63) and 11 of 12 on the year; JAX is the toughest D vs RB1s (-0.03), rain helps the run (+0.01).',
        ('Josh Cameron', 'receptions'): '2+ in 4 straight since Washington went down, but only 7 of 12 on the season.',
        ('Jakobi Meyers', 'receptions'): '4+ in 3 straight (4, 6, 9) with the bigger role, but 6 of 12 on the season.',
        ('Roman Wilson', 'receiving_yards'): '30+ in 3 straight; backup QB and rain (-0.05).',
        ('Jakobi Meyers', 'receiving_yards'): '60+ in 3 straight, but only 6 of 12 on the season and heavy rain: streak only.'}
