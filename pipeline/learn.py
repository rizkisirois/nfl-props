"""Learning from the look-back: a small, heavily shrunk correction on top of the Final chance.

Every graded prop gives one example, seen from the Over side: the chance the app gave the Over, whether the
Over hit, and a few plain facts about the situation (prop type, matchup, favourite or underdog, home, game total,
flags). A ridge logistic regression with the app's own chance as the starting point learns how far reality
drifted from the app in each situation. The Under is the mirror image, so one fit covers both sides.

Corrections are capped at CAP chance points, and they are only switched on when a walk-forward test
(learn from earlier weeks, predict the next week, never peeking) shows they beat the plain model.
"""
import math

import numpy as np

CAP = 0.06
RIDGE = 25.0
STATS = ['passing_yards', 'rushing_yards', 'receiving_yards', 'receptions']

# name, plain-English description of the situation when the feature is 1 (Over side)
FEATURES = [
    ('slope', 'How sure the app is (scaled chance)'),
    ('st_passing_yards', 'Passing yards props'),
    ('st_rushing_yards', 'Rushing yards props'),
    ('st_receiving_yards', 'Receiving yards props'),
    ('st_receptions', 'Receptions props'),
    ('tough_d', 'Facing a top-10 defense for that role'),
    ('soft_d', 'Facing a bottom-10 defense for that role'),
    ('fav', 'Team favoured by 3+'),
    ('dog', 'Team an underdog by 3+'),
    ('home', 'Playing at home'),
    ('hi_total', 'High game total (47+)'),
    ('lo_total', 'Low game total (40 or less)'),
    ('backup_qb', 'Backup QB throwing to him'),
    ('role_grew', 'Role just grew'),
    ('questionable', 'Listed questionable'),
    ('short_sample', '5 or fewer games this season'),
    ('line_high', 'Line set above his season average'),
]
NAMES = [f[0] for f in FEATURES]


def logit(p):
    p = min(max(p, 0.02), 0.98)
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + math.exp(-z))


def situation(stat, opp_rank, spread, home, total, flags, status, n26, line, avg):
    """The 0/1 facts used by the correction (everything except the slope term)."""
    flags = flags or []
    x = {f'st_{stat}': 1.0}
    if opp_rank is not None:
        x['tough_d'] = float(opp_rank <= 10)
        x['soft_d'] = float(opp_rank >= 23)
    if spread is not None:
        x['fav'] = float(spread >= 3)
        x['dog'] = float(spread <= -3)
    x['home'] = float(bool(home))
    if total is not None:
        x['hi_total'] = float(total >= 47)
        x['lo_total'] = float(total <= 40)
    x['backup_qb'] = float('backup_qb' in flags)
    x['role_grew'] = float('role_grew' in flags or 'teammate_out' in flags)
    x['questionable'] = float((status or '') == 'Questionable')
    x['short_sample'] = float(n26 <= 5)
    if avg:
        x['line_high'] = float(line > avg * 1.05)
    return {k: v for k, v in x.items() if v}


def vector(p_over, sit):
    v = np.zeros(len(NAMES))
    v[0] = logit(p_over)
    for k, val in sit.items():
        if k in NAMES:
            v[NAMES.index(k)] = val
    return v


def fit(rows, ridge=RIDGE):
    """rows: (p_over, situation dict, over_hit 0/1). Returns coefficients beta (slope term is beta[0], 0 = trust the app)."""
    if not rows:
        return np.zeros(len(NAMES))
    X = np.array([vector(p, s) for p, s, _ in rows])
    off = X[:, 0].copy()
    y = np.array([h for _, _, h in rows], dtype=float)
    b = np.zeros(len(NAMES))
    for _ in range(30):  # Newton steps on the penalised log-likelihood
        z = off + X @ b
        q = 1 / (1 + np.exp(-z))
        g = X.T @ (q - y) + ridge * b
        H = (X * (q * (1 - q))[:, None]).T @ X + ridge * np.eye(len(b))
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-6:
            break
    return b


def adjust(p_over, sit, beta):
    """Correction (chance points) to add to the Over; the Under gets the opposite."""
    if beta is None:
        return 0.0
    v = vector(p_over, sit)
    q = sigmoid(v[0] + float(v @ np.asarray(beta)))
    return float(max(-CAP, min(CAP, q - min(max(p_over, 0.02), 0.98))))


def linear_part(sit, beta):
    """beta . x without the slope term, so the browser can redo the correction when you change the line."""
    if beta is None:
        return 0.0
    v = vector(0.5, sit)
    v[0] = 0.0
    return float(v @ np.asarray(beta))


def describe(beta):
    """Each learned effect as chance points on a 50/50 Over (positive = Overs did better than the app said)."""
    out = []
    for i, (k, label) in enumerate(FEATURES):
        if k == 'slope':
            continue
        pts = sigmoid(float(beta[i])) - 0.5
        out.append(dict(key=k, label=label, over_pts=round(pts, 4)))
    return out
