"""Python twin of site/model.js `score` / `best`: which side of a prop the app shows and its Final chance.

The look-back uses it to record what the app would have proposed, and the pick snapshots use it to freeze
the proposal before kickoff. Keep it in step with site/model.js.
"""
import math

W_DASH, W_SOS, W_SEASON, W_L10 = 0.35, 0.25, 0.20, 0.20
WEATHER = {'rain': {'passing_yards': -0.03, 'receiving_yards': -0.03, 'receptions': -0.015, 'rushing_yards': 0.01},
           'wind': {'passing_yards': -0.02, 'receiving_yards': -0.015, 'receptions': -0.01},
           'cold': {'passing_yards': -0.01, 'receiving_yards': -0.01}}
HIGH, MEDIUM = 0.70, 0.60
LEARN_CAP = 0.06  # same as pipeline/learn.py CAP


def p_over(params, line):
    mu, sd = params[0], params[1]
    return 1 - 0.5 * (1 + math.erf((line - mu) / (sd * math.sqrt(2))))


def hits(vals, line, side):
    return sum(1 for v in vals if (v > line if side == 'Over' else v < line))


def score(m, side, line, weather=None, learn=True):
    d = p_over(m['dash'], line)
    s = p_over(m['sos'], line) if m.get('sos') else d
    dp = d if side == 'Over' else 1 - d
    sp = s if side == 'Over' else 1 - s
    h26, hl = hits(m['s26'], line, side), hits(m['l10'], line, side)
    model = W_DASH * dp + W_SOS * sp + W_SEASON * h26 / len(m['s26']) + W_L10 * hl / len(m['l10'])
    sign = 1 if side == 'Over' else -1
    auto = sign * (m.get('adj') or 0)
    wx = sign * WEATHER.get(weather or '', {}).get(m['stat'], 0)
    pre = model + auto + wx
    lb = learn_adj(m.get('learn'), pre if side == 'Over' else 1 - pre, side) if learn else 0.0
    final = pre + lb
    guard = side == 'Under' and any(f in ('role_grew', 'teammate_out') for f in m.get('flags') or [])
    return dict(side=side, line=line, dash=dp, sos=sp, h26=h26, n26=len(m['s26']), hl=hl, nl=len(m['l10']),
                model=model, auto=auto, wx=wx, learn=lb, final=final, guard=guard)


def learn_adj(learn, p_over, side):
    """Look-back correction (see pipeline/learn.py). learn = {'b': slope, 'z': situation part}; the Under gets the opposite."""
    if not learn:
        return 0.0
    p = min(max(p_over, 0.02), 0.98)
    q = 1 / (1 + math.exp(-((1 + learn['b']) * math.log(p / (1 - p)) + learn['z'])))
    a = max(-LEARN_CAP, min(LEARN_CAP, q - p))
    return a if side == 'Over' else -a


def best(m, line=None, weather=None, learn=True):
    line = m['line'] if line is None else line
    o, u = score(m, 'Over', line, weather, learn), score(m, 'Under', line, weather, learn)
    if u['guard']:
        return o
    return o if o['final'] >= u['final'] else u


def tier(p):
    return 'High' if p >= HIGH else 'Medium' if p >= MEDIUM else 'Low'


def proposals(g, learn=True):
    """Every main prop of a game JSON with the side and chance the game page shows, and its Top 20 rank (best 10 per team)."""
    rows = []
    for key in g['props']:
        m = g['models'][key]
        b = best(m, learn=learn)
        over = score(m, 'Over', m['line'], learn=learn)
        rows.append(dict(pid=m['pid'], player=m['player'], team=m['team'], opp=m['opp'], pos=m['pos'], role=m['role'],
                         stat=m['stat'], side=b['side'], line=m['line'], src=m['src'],
                         odds=m.get('over' if b['side'] == 'Over' else 'under'),
                         p=round(b['final'], 4), p_over=round(over['final'], 4), learn=round(b['learn'], 4),
                         dash=round(b['dash'], 3), sos=round(b['sos'], 3), h26=b['h26'], n26=b['n26'], hl=b['hl'], nl=b['nl'],
                         avg=m['avg'], flags=m['flags'], status=m['status'], sit=m.get('sit'), guard=b['guard'],
                         rank_d=(m.get('rm') or {}).get('rank', m.get('opp_rank'))))
    for t in {x['team'] for x in rows}:
        mine = sorted([x for x in rows if x['team'] == t and not x['guard']], key=lambda x: -x['p'])
        for i, x in enumerate(mine[:10]):
            x['top'] = i + 1
    return rows
