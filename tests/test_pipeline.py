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
