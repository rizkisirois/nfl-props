"""TNF Week 14: MIN @ NE (Thu Dec 10, 2026, 8:15 PM ET, Gillette Stadium).
(player, stat, side, line, adj, role_est, status, defender_note, why, book_odds, line_source)"""
MGM = 'Book: BetMGM via SportsBettingDime (Dec 10)'
DK = 'Book: DraftKings via Action Network (Dec 10)'
GD = 'Guardrail line (check your book)'
PICKS = [
 # ---------- passing ----------
 ('Kirk Cousins', 'passing_yards', 'Over', 232.5, -0.015, None, 'BET', 'NE QB1s: 23rd (soft)',
  'FOR: 9 of 13 over 232.5 (257.7 avg); both models Over (66%, 67%); NE is 23rd vs QBs and allowed the most TDs to WRs; Jefferson\'s targets have spiked with Cousins and Addison is back. AGAINST: only 2 of 4 over since rejoining MIN (207, 235, 186, 382); MIN -5.5 can lean on Mason and Jones late (-0.01); about 36F at kickoff (-0.005).', -115, MGM),
 ('Tommy DeVito', 'passing_yards', 'Under', 181.5, 0.0, 0.52, 'PASS (Role Estimate)', 'MIN QB1s: 2nd toughest',
  'Models say Under (72%, 86%) but they are built on relief games (30, 21, 81). As the starter he threw 188 and 265, both over. MIN is the 2nd toughest pass D and NE\'s implied total is 17, so the Under still has the edge, but only slightly: Role Estimate 52%, below the -115 break-even.', -115, MGM),
 # ---------- rushing ----------
 ('Aaron Jones', 'rushing_yards', 'Over', 33.5, -0.03, None, 'LEAN', 'NE RB2s: 5th toughest',
  'FOR: 8 of 12 over 33.5 (53.9 avg); 47, 40, 56 in Cousins\' starts; both models Over (57%, 63%); MIN -5.5 means plenty of second-half carries. AGAINST: NE is 5th toughest vs RB2s (-0.03); Mason is the RB1 and gets the short-yardage work.', -115, MGM),
 ('Corey Kiner', 'rushing_yards', 'Over', 19.5, 0.01, None, 'LEAN. Role grew', 'MIN RB2s: 14th',
  'FOR: 38, 55, 25, 28 in four of the last five games since Henderson (IR) went down; both models Over (63%, 54%); role grew (+0.01). AGAINST: 16 last week; NE is a 5.5-pt underdog with a 17-pt implied total, so fewer carries if they trail.', None, GD),
 ('Jordan Mason', 'rushing_yards', 'Under', 47.5, 0.0, None, 'PASS', 'NE RB1s: 21st',
  'Models lean Under (60%, 62%), but he ran for 59, 58 and 55 with Cousins at QB. No edge either way at -115.', -115, MGM),
 ('Rhamondre Stevenson', 'rushing_yards', 'Under', 54.5, 0.0, None, 'PASS (guardrail: role grew)', 'MIN RB1s: 23rd',
  'Models say Under (58%, 63%), but Henderson is on IR and Stevenson ran for 109 and 92 in DeVito\'s two starts. Your rule bars the Under, and the models block the Over.', -115, MGM),
 ('Tommy DeVito', 'rushing_yards', 'Under', 12.5, 0.0, None, 'PASS (guardrail: role grew)', 'MIN QB1s: 4th toughest vs QB runs',
  'Model 62% Under on a mostly relief-game sample; as the starter he ran for 12 and 31. Starter role is new: no Under.', None, GD),
 # ---------- receiving yards ----------
 ('Mack Hollins', 'receiving_yards', 'Over', 28.5, -0.02, None, 'BET', 'MIN WR2s: 13th',
  'FOR: 7 of 8 over 28.5 (45.9 avg; 32 and 42 with DeVito); both models Over (60%, 56%); 6-game streak of 32+; NE trailing script adds volume. AGAINST: MIN is 4th toughest vs WRs overall; backup QB haircut (-0.02).', -125, MGM),
 ('Hunter Henry', 'receiving_yards', 'Over', 26.5, -0.02, None, 'BET', 'MIN TEs: 13th',
  'FOR: 9 of 12 over 26.5 (37.8 avg); 9-game streak of 22+; plus money (+100) on a 62% model; NE should be throwing late. AGAINST: 22 and 33 in two of his last four; Raridon (69, 61) is now splitting TE targets; backup QB (-0.02).', 100, MGM),
 ('Kyle Williams', 'receiving_yards', 'Under', 12.5, 0.0, None, 'LEAN', 'MIN WR3s: 4th toughest',
  'FOR: 0 yards in each of his last 4 games (snap share has fallen); both models Under (54%, 56%). AGAINST: 91 and 43 earlier in the year show he can pop. Only bet if your book posts it near even money.', None, GD),
 ('Eli Raridon', 'receiving_yards', 'Over', 21.5, -0.03, None, 'LEAN', 'MIN TE1s: 3rd toughest',
  'FOR: 69 and 61 in DeVito\'s two starts; both models Over (62%, 57%). AGAINST: only 6 of 11 over (2, 12, 11, 5, 6 in his misses); MIN is 3rd toughest vs TE1s (-0.03).', -115, DK),
 ('Aaron Jones', 'receiving_yards', 'Over', 9.5, 0.0, None, 'LEAN', 'NE RB2s: 16th',
  'FOR: both models Over (60%, 55%); 10 and 32 in the last two. AGAINST: 6 of 12 over; -120 needs 54.5%: thin edge.', -120, MGM),
 ('DeMario Douglas', 'receiving_yards', 'Over', 28.5, -0.035, None, 'PASS', 'MIN WR1s: 6th toughest',
  'Model 57% Over, but MIN is tough on WR1s (-0.015) and the backup QB haircut (-0.02) leaves 54%: below the -113 break-even.', -113, MGM),
 ('Romeo Doubs', 'receiving_yards', 'Over', 30.5, -0.035, None, 'PASS', 'MIN WR3s: 10th',
  'Model 57% Over; 16, 42, 29 the last three and backup QB haircut: 53%. No edge.', None, GD),
 ('Justin Jefferson', 'receiving_yards', 'Under', 81.5, 0.0, None, 'PASS (guardrail: usage grew)', 'NE WR1s: 25th (soft)',
  'Season-long models say Under (59%, 59%), but his targets jumped with Cousins (74, 74, 219; 37 catches for 463 yds in four games) and NE allowed the most WR TDs in the NFL. No Under; the models block an Over.', -115, MGM),
 ('Jordan Addison', 'receiving_yards', 'Under', 36.5, 0.0, None, 'PASS (guardrail: role grew)', 'NE WR2s: 32nd (softest)',
  'Model 63% Under, but he just returned (5 targets in Week 13), Myles Price is out and NE is the softest defense vs WR2s. No Under.', None, GD),
 ('T.J. Hockenson', 'receiving_yards', 'Under', 45.5, 0.0, None, 'PASS', 'NE TE1s: 10th',
  'Model 58% Under, but 73 and 68 in his last two with Cousins. No edge.', -115, MGM),
 ('Rhamondre Stevenson', 'receiving_yards', 'Over', 19.5, 0.0, None, 'PASS', 'MIN RB1s: 8th',
  'Models split (50%, 43% Over; hit rate 7 of 12). No edge.', -115, MGM),
 # ---------- receptions ----------
 ('Mack Hollins', 'receptions', 'Over', 2.5, -0.02, None, 'BET', 'MIN WR2s: 13th on catches',
  'FOR: 7 of 8 over 2.5; 6-game streak of 3+ catches (3 and 5 with DeVito); both models Over (68%, 57%). AGAINST: -161 is pricey (needs 61.7%); backup QB (-0.02).', -161, MGM),
 ('DeMario Douglas', 'receptions', 'Under', 3.5, 0.05, None, 'BET (small)', 'MIN WR1s: 5th toughest on catches',
  'FOR: 7 of 12 under 3.5; both models Under (65%, 69%); MIN is 5th toughest vs WR1 catches (+0.03); backup QB (+0.02). AGAINST: 5 catches last week; -169 needs 62.8%.', -169, MGM),
 ('T.J. Hockenson', 'receptions', 'Under', 4.5, 0.015, None, 'BET', 'NE TE1s: 6th toughest on catches',
  'FOR: 8 of 11 under 4.5 (4, 4, 4 in three of the last four); both models Under (60%, 64%); NE tough vs TE catches (+0.015). AGAINST: 6 and 5 recently with Cousins; red-zone looks.', -115, MGM),
 ('Romeo Doubs', 'receptions', 'Under', 2.5, 0.0, None, 'LEAN', 'MIN WR3s: 16th on catches',
  'FOR: 1, 1, 1 in his last three; both models Under (60%, 72%). AGAINST: 6 catches four games ago. Check the price at your book.', None, GD),
 ('Hunter Henry', 'receptions', 'Under', 3.5, 0.0, None, 'PASS', 'MIN TEs on catches: 9th',
  'Model 64% Under but -175 needs 63.6%, and it pulls against the Henry yards Over. Pass.', -175, MGM),
 ('Rhamondre Stevenson', 'receptions', 'Under', 3.5, 0.03, None, 'PASS (guardrail: role grew)', 'MIN RB1s: toughest on catches',
  'Models love the Under (77%, 88%; MIN is the toughest defense vs RB catches), but with Henderson out he caught 4 and 4 in DeVito\'s starts. Role grew: no Under.', -167, MGM),
 ('Justin Jefferson', 'receptions', 'Under', 6.5, 0.0, None, 'PASS (guardrail: usage grew)', 'NE WR1s: 14th on catches',
  'Season models lean Under (64%, 58%), but he caught 9, 8 and 13 in his last three with Cousins. No Under.', 125, MGM),
 ('Aaron Jones', 'receptions', 'Over', 1.5, 0.0, None, 'PASS', 'NE RB2s: 8th on catches',
  'Model 57% Over vs a -149 price (59.8% needed). No edge.', -149, MGM),
 ('Jordan Addison', 'receptions', 'Under', 2.5, 0.0, None, 'PASS (guardrail: role grew)', 'NE WR2s: softest on catches',
  'Model 56% Under, but his role is growing back with Price out. No Under.', None, GD),
]
Q1 = [
 ('Aaron Jones', 'rush_yds', '1Q Rushing Yards', 'Over', 12.5, 0.03, 'FOR: 8 of 12 over 12.5 in Q1 (16.1 avg, 28 last week); NE allows 28.6 Q1 rush yds to RBs (league 22.2: +0.03). AGAINST: 3, 10 and 11 in recent first quarters.'),
 ('Mack Hollins', 'rec_yds', '1Q Receiving Yards', 'Under', 10.5, 0.0, 'FOR: 6 of 8 under 10.5 in Q1 (0, 0 the last two). AGAINST: 34 and 26 in two Q1s; MIN allows a league-average 33 Q1 yds to WRs.'),
 ('Kirk Cousins', 'pass_yds', '1Q Passing Yards', 'Over', 50.5, 0.03, 'FOR: 8 of 13 over 50.5 in Q1 (57.5 avg; 121 last week); NE allows 56.8 Q1 passing yds (league 49.4: +0.03). AGAINST: 35 and 44 in two of his last four.'),
 ('Hunter Henry', 'rec_yds', '1Q Receiving Yards', 'Under', 9.5, 0.03, 'FOR: 7 of 12 under 9.5 in Q1; MIN allows only 7.9 Q1 yds to TEs (+0.03). AGAINST: 22 and 26 in recent first quarters.'),
 ('Rhamondre Stevenson', 'rush_yds', '1Q Rushing Yards', 'Under', 11.5, 0.0, 'PASS (guardrail): 8 of 12 under, but 16 and 18 in his last two Q1s with Henderson out.'),
 ('Jordan Mason', 'rush_yds', '1Q Rushing Yards', 'Under', 10.5, -0.03, 'PASS: 5 of 8 under, but NE allows 28.6 Q1 rush yds (soft, -0.03).'),
]
WEATHER = [('MIN @ NE', '8:15 PM', 'Gillette Stadium (open)', 'about 35-38F at kickoff (low 27F)', '10% (dry)', 'gusts up to about 13 mph',
            'Cold but dry, light wind: tiny drag on passing (-0.005 on Cousins). MySportsWeather is not reachable from here; live forecast used.')]
INJ = [
 ('MIN', 'Myles Price', 'WR', 'OUT (groin)', 'More snaps for Addison and Felton: no Addison Unders.'),
 ('MIN', 'Isaiah Rodgers', 'CB', 'OUT (thigh)', 'Thinner MIN secondary: small help to Hollins/Douglas.'),
 ('MIN', 'Andrew Van Ginkel', 'OLB', 'OUT (shoulder, season)', 'Less pass rush: helps DeVito a little.'),
 ('MIN', 'Blake Cashman', 'LB', 'Questionable (back)', 'If out, NE RBs and TEs gain in coverage/run fits.'),
 ('MIN', 'Jordan Addison, Christian Darrisaw, Joe Huber, Charles Demmings', 'WR / T / G / CB', 'No designation', 'Expected to play.'),
 ('NE', 'Drake Maye', 'QB', 'OUT (fibula)', 'Tommy DeVito starts (2-0 as the starter; 188 and 265 passing).'),
 ('NE', 'A.J. Brown', 'WR', 'IR (hamstring)', 'Hollins, Douglas and Doubs absorb targets.'),
 ('NE', 'TreVeyon Henderson', 'RB', 'IR (illness)', 'Stevenson lead back; Kiner RB2: no Stevenson Unders.'),
 ('NE', 'Tommy DeVito', 'QB', 'No designation (chest)', 'Expected to play.'),
]
PAR = [
 ('A: NE pass catchers produce', [('Mack Hollins', 'receiving_yards', 'Over', 28.5), ('Hunter Henry', 'receiving_yards', 'Over', 26.5)], 'Same game script: NE trailing means volume for both. Positively correlated.'),
 ('B: Cousins + NE chasing', [('Kirk Cousins', 'passing_yards', 'Over', 232.5), ('Hunter Henry', 'receiving_yards', 'Over', 26.5)], 'MIN scoring through the air forces NE to throw: mild positive correlation.'),
 ('C: Hollins floor + Hockenson Under', [('Mack Hollins', 'receptions', 'Over', 2.5), ('T.J. Hockenson', 'receptions', 'Under', 4.5)], 'Different teams, little correlation; both high-probability.'),
]
SOURCES = [
 ('nflverse data releases (through Week 13 MNF)', 'https://github.com/nflverse/nflverse-data/releases'),
 ('SportsBettingDime: MIN-NE props and TD odds', 'https://www.sportsbettingdime.com/news/nfl/vikings-vs-patriots-player-props-anytime-touchdown-picks-dec-10/'),
 ('Action Network: MIN-NE player props (Raridon line)', 'https://www.actionnetwork.com/nfl/vikings-vs-patriots-player-props-for-aaron-jones-justin-jefferson-eli-raridon'),
 ('bet365 News: MIN-NE props', 'https://news.bet365.com/en-us/article/tnf-vikings-vs-patriots-predictions-player-props-best-bets/2026120917565201312'),
 ('Vikings.com: final injury report', 'https://www.vikings.com/news/patriots-injury-report-week-14-2026-nfl-season'),
 ('ESPN: game page / injuries', 'https://www.espn.com/nfl/game/_/gameId/401873109/vikings-patriots'),
 ('CBS Sports: Week 14 injuries', 'https://cbssports.com/nfl/news/nfl-week-14-injuries-update-on-jahmyr-gibbs-joe-burrow-cam-skattebo-more'),
 ('SI: odds (MIN -5.5, 39.5)', 'https://www.si.com/betting/vikings-vs-patriots-prediction-odds-spread-injuries-trends-for-nfl-week-14-2026'),
]
TDPRICE = {'Justin Jefferson': (126, 575), 'Aaron Jones': (144, 600), 'Jordan Mason': (185, 675), 'T.J. Hockenson': (248, 900), 'Jordan Addison': (293, 1200),
           'Kirk Cousins': (1300, 3500), 'Rhamondre Stevenson': (104, 525), 'Hunter Henry': (405, 2200), 'Mack Hollins': (467, 2200), 'DeMario Douglas': (592, 2200),
           'Romeo Doubs': (608, 2500), 'Tommy DeVito': (683, 3000)}
