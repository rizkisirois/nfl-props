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
