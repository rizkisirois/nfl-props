"""One-off: turn R's hand-built game-card workbooks into state/cards/<season>.json for the look-back.

Usage: python tools/import_cards.py <folder with the .xlsx cards> state/cards/2026.json   (needs openpyxl)
"""
import glob
import json
import os
import re
import sys

import openpyxl

PROP = {'passing yards': 'passing_yards', 'pass yds': 'passing_yards', 'rushing yards': 'rushing_yards', 'rush yds': 'rushing_yards',
        'receiving yards': 'receiving_yards', 'rec yds': 'receiving_yards', 'receptions': 'receptions', 'rec': 'receptions'}


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read(path):
    name = os.path.basename(path)
    week = int(re.search(r'Wk(\d+)', name).group(1))
    game = name.split('_')[0].replace('-', ' @ ')
    ws = openpyxl.load_workbook(path, data_only=True, read_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if r and 'Player' in r)
    H = {c: i for i, c in enumerate(rows[hi]) if c}
    out = []
    for r in rows[hi + 1:]:
        if not r or not r[H['Player']] or not r[H.get('Side', 0)]:
            continue
        stat = PROP.get(str(r[H['Prop']]).strip().lower())
        side = r[H['Pick']] if 'Pick' in H else r[H['Side']]
        if not stat or side not in ('Over', 'Under', 'Over (lean)', 'Under (lean)'):
            continue
        side = side.split(' ')[0]
        line = num(r[H['Line']])
        if 'Dashboard Model %' in H:
            d, s = num(r[H['Dashboard Model %']]), num(r[H['SOS Model %']])
            g, gh, l10 = num(r[H['Games']]), num(r[H['Games Hit']]), num(r[H['Last-10 Hit %']])
            p = 0.35 * d + 0.25 * s + 0.2 * gh / g + 0.2 * l10 + (num(r[H['Matchup Adj']]) or 0) if None not in (d, s, g, gh, l10) and g else None
            if num(r[H['Role Estimate']]) is not None:
                p = num(r[H['Role Estimate']])
        else:
            p = num(r[H['Model Score (dashboard blend)']])
        odds = num(r[H['Book Odds']]) if 'Book Odds' in H else num(r[H['Your Book Odds']]) if 'Your Book Odds' in H else None
        src = r[H['Line Source']] if 'Line Source' in H else 'Book'
        out.append(dict(w=week, game=game, source=name.replace('.xlsx', ''), team=r[H['Team']], player=r[H['Player']], stat=stat,
                        side=side, line=line, p=round(p, 4) if p is not None else None, odds=odds,
                        src='book' if str(src).startswith('Book') else 'est'))
    return out


if __name__ == '__main__':
    rows = []
    for f in sorted(glob.glob(os.path.join(sys.argv[1], '*Wk*.xlsx'))):
        rows += read(f)
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    json.dump(rows, open(sys.argv[2], 'w'), indent=1)
    print(len(rows), 'picks from cards')
