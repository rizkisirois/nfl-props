# NFL prop model scripts (snapshot Dec 17, 2026)

Python 3 with pandas, numpy, scipy, openpyxl. Data = nflverse files (see App Brief section 2).

## Paths
Scripts were written for Claude's workspace and use hard-coded paths:
- Data folder: `/home/claude/nfl/dl/` (set as `DL` at the top of engine.py; also in q1td.py, qparlay.py)
- Scripts/pickles/outputs: `/home/claude/nfl/`
Change these to your own folders before running elsewhere.

## Files
| File | What it does |
|---|---|
| refresh_dashboard.py | Rewrites the Data, Schedule and QtrData sheets of the unzipped dashboard: `python3 refresh_dashboard.py <unzipped_xlsx_folder> <data_folder>` |
| engine.py | Core models: Dashboard Normal model (Model Settings params), SOS model, defense factors, depth roles, `evaluate(player_id, stat, side, line, opp)`, `next_game(team, week)` |
| q1td.py | Builds q1.pkl (1st-quarter splits), q1def.pkl (Q1 allowed by defense), i10.pkl (inside-10 carries/targets) from play-by-play |
| cands_mnf14.py | Example: scores every posted line, both sides, for one game |
| prep_mnf14.py | Anytime/First TD model (lambda, calibration to implied totals) for one game |
| streak14.py | Streak finder for one game (3+ straight games, floor-anchored alt line) |
| streak_wk14.py | Same streak finder across multiple games (top-8 totals) |
| picks_tnf14.py / picks_mnf14.py | Example picks files: lines, adjustments, guardrail statuses, notes, injuries, weather, TD prices |
| build_tnf14.py / build_mnf14.py | Workbook builders (per-prop tabs with top 7, TD, Streaks, 1Q, Parlays, Weather & Injuries, Method; MNF version adds Top 15 Parlay Props) |
| build_streaks14.py | Multi-game streak list workbook (reuses styles from build_tnf14.py) |
| td_def_mnf13.py / def_tab_mnf13.py | Defensive Lines tab: team totals, sacks, INTs, takeaways, D/ST TD, defender props |
| qparlay.py | "10+ in each quarter" parlay model (quarter splits, pair correlation) |

## Weekly run order (one game)
1. Download nflverse files into the data folder.
2. `python3 q1td.py`
3. Score lines (cands script), then write the picks file (lines, adjustments, statuses).
4. TD model (prep script) and streak finder.
5. Build the workbook (build script), then recalculate in Excel.
