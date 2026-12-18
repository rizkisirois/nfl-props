from pipeline.build import est_line, role_adj
from pipeline.odds import parse


def test_est_line():
    assert est_line([50, 54, 60], 'receiving_yards') == 53.5
    assert est_line([0, 1, 1], 'receptions') == 1.5
    assert est_line([3, 4, 5], 'receptions') == 3.5


def test_role_adj():
    assert role_adj(1, 'Over') == -0.03 and role_adj(1, 'Under') == 0.03
    assert role_adj(8, 'Over') == -0.015
    assert role_adj(16, 'Over') == 0
    assert role_adj(25, 'Over') == 0.015 and role_adj(30, 'Over') == 0.03


def test_parse_fanduel():
    ev = {'bookmakers': [{'key': 'fanduel', 'markets': [
        {'key': 'player_receptions', 'outcomes': [{'name': 'Over', 'description': 'A B', 'price': -120, 'point': 4.5},
                                                  {'name': 'Under', 'description': 'A B', 'price': -105, 'point': 4.5}]},
        {'key': 'player_anytime_td', 'outcomes': [{'name': 'Yes', 'description': 'A B', 'price': 150},
                                                  {'name': 'No', 'description': 'A B', 'price': -200}]}]}]}
    props, td = parse(ev)
    assert props == [{'player': 'A B', 'stat': 'receptions', 'line': 4.5, 'over': -120, 'under': -105}]
    assert td == [{'player': 'A B', 'anytime': 150}]


def test_kicked_off():
    import datetime as dt
    from pipeline.build import kicked_off
    now = dt.datetime(2026, 12, 18, 1, 0, tzinfo=dt.timezone.utc)  # 8:00 PM ET
    assert not kicked_off('2026-12-17 20:15', now)
    assert kicked_off('2026-12-17 20:00', now)


def test_learning_fit_finds_a_bias_and_stays_capped():
    import random
    from pipeline import learn as L
    random.seed(1)
    rows = []
    for _ in range(3000):
        rec = random.random() < 0.5
        sit = {'st_receptions': 1.0} if rec else {'st_rushing_yards': 1.0}
        p = random.uniform(0.3, 0.7)
        truth = p + (0.08 if rec else 0)  # receptions Overs hit 8 points more than the app said
        rows.append((p, sit, int(random.random() < truth)))
    beta = L.fit(rows)
    up = L.adjust(0.5, {'st_receptions': 1.0}, beta)
    flat = L.adjust(0.5, {'st_rushing_yards': 1.0}, beta)
    assert 0.03 < up <= L.CAP and abs(flat) < 0.03


def test_learning_matches_browser_formula():
    from pipeline import learn as L
    from pipeline.score import learn_adj
    beta = [-0.3, 0.2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    sit = {'st_passing_yards': 1.0}
    learn = {'b': beta[0], 'z': L.linear_part(sit, beta)}
    assert abs(learn_adj(learn, 0.62, 'Over') - L.adjust(0.62, sit, beta)) < 1e-9
    assert learn_adj(learn, 0.62, 'Under') == -learn_adj(learn, 0.62, 'Over')


def test_weather_classify():
    from pipeline.weather import classify
    h = lambda **k: dict(dict(temperature_2m=50, apparent_temperature=48, precipitation=0, precipitation_probability=10, snowfall=0,
                              wind_speed_10m=5, wind_gusts_10m=10), **k)
    assert classify('outdoors', [h()] * 3)[0] == 'clear'
    assert classify('outdoors', [h(precipitation=0.06)] * 3)[0] == 'rain'
    assert classify('outdoors', [h(snowfall=0.2)] * 3)[0] == 'rain'
    assert classify('outdoors', [h(wind_speed_10m=16)] * 3)[0] == 'wind'
    assert classify('outdoors', [h(wind_gusts_10m=31)] * 3)[0] == 'wind'
    assert classify('outdoors', [h(temperature_2m=20)] * 3)[0] == 'cold'
    assert classify('outdoors', [h(temperature_2m=20, wind_speed_10m=20)] * 3)[0] == 'wind'  # bigger effect wins
    assert classify('dome', [h(precipitation=1)] * 3)[0] == 'dome'
    assert classify('outdoors', []) == (None, None)
    setting, s = classify('outdoors', [h(wind_speed_10m=10), h(wind_speed_10m=20), h(wind_speed_10m=15)])
    assert (setting, s['wind'], s['temp']) == ('wind', 15, 50)


def test_weather_game_window_and_upcoming():
    import datetime as dt
    import pandas as pd
    from pipeline.weather import ET, game_window, kickoff_et, upcoming
    ko = kickoff_et('2026-12-21', '20:15')
    hourly = {f'2026-12-21T{h}:00': {'h': h} for h in range(18, 24)}
    assert [x['h'] for x in game_window(hourly, ko)] == [20, 21, 22]
    games = pd.DataFrame(dict(game_id=['a', 'b', 'c'], gameday=['2026-12-21', '2027-01-10', '2026-12-14'],
                              gametime=['20:15', '13:00', '13:00'], home_score=[None, None, 20]))
    now = dt.datetime(2026, 12, 18, 12, tzinfo=ET)
    assert list(upcoming(games, now).game_id) == ['a']


def test_build_weather_priority():
    from pipeline.build import Builder
    b = Builder.__new__(Builder)
    b.cfg = {'weather': {'g1': 'rain'}}
    b.wx = {'games': {'g1': {'setting': 'clear'}, 'g2': {'setting': 'wind'}}}
    assert b.weather('g1')['weather'] == 'rain' and b.weather('g1')['wx_source'] == 'hand'
    assert b.weather('g2')['weather'] == 'wind' and b.weather('g2')['wx_source'] == 'forecast'
    assert b.weather('g3')['weather'] is None


def test_lookback_only_counts_games_with_posted_box_scores(tmp_path):
    """A week fills in game by game: a game counts once it has a final score and its stats are posted."""
    from types import SimpleNamespace
    import pandas as pd
    from pipeline.lookback import Actuals
    games = pd.DataFrame(dict(season=2026, week=15, game_id=['2026_15_SF_LAC', '2026_15_SEA_PHI', '2026_15_NE_KC'],
                              home_team=['LAC', 'PHI', 'KC'], away_team=['SF', 'SEA', 'NE'],
                              home_score=[21, 17, None], away_score=[31, 20, None], roof='outdoors', temp=40, wind=5))
    # SF@LAC has box scores; SEA@PHI is final but nflverse has not posted its stats yet; NE@KC not played
    D = pd.DataFrame(dict(season=2026, week=15, game_id='2026_15_SF_LAC', player_id='p1', player='A Player', team='SF',
                          receptions=5.0, snap_pct=0.8), index=[0])
    pd.DataFrame(columns=['game_type', 'offense_snaps', 'player', 'team', 'week', 'offense_pct']).to_csv(tmp_path / 'snap_counts_2026.csv', index=False)
    A = Actuals(SimpleNamespace(D=D, games=games, CUR=2026, dl=str(tmp_path)))
    assert A.done == {'2026_15_SF_LAC'}
    assert A.played_weeks == [15]
    assert A.week_games[15] == (1, 3)
    assert A.gid_of[(15, 'SF')] == '2026_15_SF_LAC'


def test_odds_plan_paces_credits():
    import datetime as dt
    from pipeline.odds import plan, merge
    t = dt.datetime(2026, 12, 18, 12, tzinfo=dt.timezone.utc)
    up = {f'g{i}': t + dt.timedelta(hours=50 + i) for i in range(10)}
    st = {'games': {}}
    # not posted yet / never opened: always try (empty checks are free)
    assert plan('g0', 50, {}, st, 300, up, t) == 'open'
    assert plan('g0', 120, {}, st, 300, up, t) is None
    assert plan('g0', 50, {'have': ['player_receptions']}, st, 300, up, t) == 'open'  # keeps looking for the rest
    # plenty of credits: daily refresh and a final
    op = {'opened': True, 'fetched': (t - dt.timedelta(hours=25)).isoformat()}
    st = {'games': {g: dict(op) for g in up}}
    assert plan('g0', 50, st['games']['g0'], st, 300, up, t) == 'refresh'
    assert plan('g0', 3, st['games']['g0'], st, 300, up, t) == 'final'
    assert plan('g0', 3, st['games']['g0'], st, 300, up, t) is None  # final decided once
    # short on credits: no daily refresh, finals spread out (share 0.5 -> every other game)
    st = {'games': {g: dict(op) for g in up}}
    left, got = 25 + 20, []
    for g in up:
        got.append(plan(g, 3, st['games'][g], st, left, up, t))
        left -= 4 if got[-1] == 'final' else 0
    assert 'refresh' not in got and 4 <= got.count('final') <= 6
    props, td = merge({'props': [{'player': 'A', 'stat': 'receptions', 'line': 1.5}], 'td': [{'player': 'A', 'anytime': 200}]},
                      [{'player': 'A', 'stat': 'receptions', 'line': 2.5}], [])
    assert props == [{'player': 'A', 'stat': 'receptions', 'line': 2.5}] and td == [{'player': 'A', 'anytime': 200}]
