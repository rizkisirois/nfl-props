# NFL Props

A free web app (works on phone and computer) that runs R's NFL player-prop models on fresh nflverse data and shows, game by game:

- **Top 15** best legs, plus one tab per prop type (passing, rushing, receiving yards, receptions) with the top plays and the ones checked but not played
- **Anytime & First TD**, **Streaks** (3+ straight games, floor-anchored alt lines), **1st Quarter** props
- **Matchup** (what each defense allows to each depth role vs offenses faced vs league), **Injuries & Weather**
- **Player pages** (game logs, quarter splits, roles, streaks), **Defense pages**, and a **Parlay Builder** (every prop with a 65%+ chance this week, filtered by team and prop type, including Anytime TD)

Every prop card lets you type the real line and price; Final %, fair odds, edge and BET / LEAN / PASS update instantly. Your edits stay on your own device.

## Look-back (how past picks did)

The **Look-back** page replays every finished game, adding each one on the first update after nflverse posts its box score (usually the morning after it's played), so a week fills in game by game and games not yet played never show: the models are rebuilt with only the games before that week, the app's picks are recorded exactly as the game page would have shown them, and each pick is graded against the box score. It shows hit rates by prop type, tier and week, whether the chances held up, the likely reason each pick hit or missed (usage, efficiency, limited snaps, close call, blowout), Anytime TD and streak accuracy, and your own game cards (`state/cards/`).

It also **learns**: a small correction (at most 6 points) fitted on the graded picks, switched on only while a week-by-week test (learn from earlier weeks, predict the next) shows it beats the plain model. It appears as "Look-back learning" in each prop's details and can be turned off on the What it learned tab.

From Week 15 of 2026 on, each game's picks and FanDuel lines are frozen in `state/picks/` before kickoff, so later look-backs grade the real lines too.

## How it stays up to date (free)

A scheduled GitHub job runs every 3 hours. It downloads nflverse stats, snaps, play-by-play and injury reports, runs the models in `pipeline/`, and republishes the site on GitHub Pages. Once an Odds API key is added it also pulls FanDuel lines: each game is checked from 4 days before kickoff until FanDuel posts its props (checks that find nothing are free), then refreshed about once a day while spare credits allow, and once more in the last 4.5 hours before kickoff. The credits are paced so the free 500 a month last until they reset on the 1st.

**Weather is automatic.** Each run also reads the kickoff forecast at every stadium from [Open-Meteo](https://open-meteo.com/) (free, no key) for games within the next 7 days, and sets each game to Heavy rain (0.15 in or more over the first 3 hours, or 0.4 in of snow), Strong wind (15 mph average or 30 mph gusts), Very cold (25°F or below), Dome (indoors or roof closed) or Clear. The forecast is saved in `state/weather.json`; if a fetch fails, the game keeps its last forecast.

## One-time setup (about 5 minutes)

1. **Turn on the website.** In this repository on GitHub, open **Settings → Pages**. Under **Build and deployment → Source**, choose **GitHub Actions**.
2. **Run it the first time.** Open the **Actions** tab → **Update data and publish app** → **Run workflow** → green **Run workflow** button. It takes about 3-5 minutes. After that it runs by itself every 3 hours.
3. **Open the app** at **https://rizkisirois.github.io/nfl-props/**. On iPhone: Safari → Share → *Add to Home Screen*. On Android: Chrome → ⋮ → *Add to Home screen*. Share the same link with friends.

### Later: FanDuel lines

1. Sign up for the free plan at [the-odds-api.com](https://the-odds-api.com/) and copy the API key from the email.
2. In this repository: **Settings → Secrets and variables → Actions → New repository secret**. Name: `ODDS_API_KEY`, value: the key. Save.

That's all: the next scheduled run starts pulling FanDuel lines. The home page shows how many credits are left. To grab one game right away, use **Run workflow** and type its game id (e.g. `2026_15_BAL_PIT`).

### Hand overrides everyone sees

Edit `config/overrides.json` on GitHub (open it, click the pencil, then *Commit changes*):

```json
{ "out": ["Player Name"], "weather": { "2026_15_BAL_PIT": "rain" }, "notes": { "2026_15_BAL_PIT": "Starter QB a game-time decision" } }
```

Weather options: `rain`, `wind`, `cold`, `dome`, `clear`. A weather entry here wins over the automatic forecast (use it if, say, a retractable roof is opened). The site republishes a few minutes after you save.

## For developers

```bash
pip install -r requirements.txt
python -m pipeline.fetch --data data/raw            # nflverse files (~50 MB)
python -m pipeline.lookback --data data/raw --out _site/data     # about 2 minutes
python -m pipeline.build --data data/raw --out _site/data --learn _site/data/lookback/learn.json --picks state/picks
cp -r site/. _site/ && python -m http.server -d _site 8000
python -m pytest -q tests
```

- `pipeline/engine.py`: Dashboard Normal model, SOS model, defense factors, depth roles (port of the original `engine.py`, same results)
- `pipeline/quarters.py`: quarter splits, inside-10 usage, team defense stats from play-by-play
- `pipeline/build.py`: per-game props, TD model, streaks, 1Q, matchup and injuries → JSON in `_site/data`
- `pipeline/lookback.py`: replays past weeks, grades picks, explains hits and misses; `pipeline/learn.py`: the learned correction; `pipeline/score.py`: Python twin of the browser's scoring
- `pipeline/odds.py`: FanDuel lines from The Odds API, with a credit budget
- `site/`: the app (plain HTML/JS, no build step). `site/model.js` recomputes the model in the browser when a line changes.
- `reference/original-scripts/`: the original workbook scripts, kept for reference

Model output for research, not betting advice.
