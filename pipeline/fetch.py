"""Download the free nflverse files the models use.

Usage: python -m pipeline.fetch --data data/raw [--seasons 2025 2026] [--skip-pbp]
"""
import argparse
import datetime as dt
import os
import sys
import time

import requests

REL = 'https://github.com/nflverse/nflverse-data/releases/download/'
GAMES = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'


def default_seasons(today=None):
    """Current NFL season (it starts in September) plus the one before it."""
    today = today or dt.date.today()
    cur = today.year if today.month >= 8 else today.year - 1
    return [cur - 1, cur]


def files_for(seasons, pbp=True):
    out = [('games.csv', GAMES)]
    for yr in seasons:
        out += [(f'stats_player_week_{yr}.csv', f'{REL}stats_player/stats_player_week_{yr}.csv'),
                (f'snap_counts_{yr}.csv', f'{REL}snap_counts/snap_counts_{yr}.csv'),
                (f'injuries_{yr}.csv', f'{REL}injuries/injuries_{yr}.csv')]
        if pbp:
            out.append((f'play_by_play_{yr}.csv.gz', f'{REL}pbp/play_by_play_{yr}.csv.gz'))
    return out


def download(url, dest, tries=4):
    for i in range(tries):
        try:
            with requests.get(url, stream=True, timeout=120) as r:
                if r.status_code == 404:
                    return False
                r.raise_for_status()
                tmp = dest + '.part'
                with open(tmp, 'wb') as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                os.replace(tmp, dest)
                return True
        except requests.RequestException as e:
            print(f'  retry {i + 1} for {url}: {e}', file=sys.stderr)
            time.sleep(2 ** i)
    raise RuntimeError(f'could not download {url}')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data/raw')
    ap.add_argument('--seasons', type=int, nargs='*')
    ap.add_argument('--skip-pbp', action='store_true')
    a = ap.parse_args(argv)
    os.makedirs(a.data, exist_ok=True)
    seasons = a.seasons or default_seasons()
    for name, url in files_for(seasons, pbp=not a.skip_pbp):
        ok = download(url, os.path.join(a.data, name))
        print(('ok      ' if ok else 'missing ') + name)


if __name__ == '__main__':
    main()
