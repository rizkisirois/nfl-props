# NFL Props

A free web app (works on phone and computer) that runs R's NFL player-prop models on fresh nflverse data and shows, game by game:

- **Top 15** best legs, plus one tab per prop type (passing, rushing, receiving yards, receptions) with the top plays and the ones checked but not played
- **Anytime & First TD**, **Streaks** (3+ straight games, floor-anchored alt lines), **1st Quarter** props
- **Matchup** (what each defense allows to each depth role vs offenses faced vs league), **Injuries & Weather**
- **Player pages** (game logs, quarter splits, roles, streaks), **Defense pages**, and a **Parlay builder**

Every prop card lets you type the real line and price; Final %, fair odds, edge and BET / LEAN / PASS update instantly. Your edits stay on your own device.

## How it stays up to date (free)

A scheduled GitHub job runs every 3 hours. It downloads nflverse stats, snaps, play-by-play and injury reports, runs the models in `pipeline/`, and republishes the site on GitHub Pages. Once an Odds API key is added it also pulls FanDuel lines for games starting within the next 10 hours, once per game, which keeps it inside the free 500 credits a month (about 100 a week).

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

Weather options: `rain`, `wind`, `cold`, `dome`, `clear`. The site republishes a few minutes after you save.

## For developers

```bash
pip install -r requirements.txt
python -m pipeline.fetch --data data/raw            # nflverse files (~50 MB)
python -m pipeline.build --data data/raw --out _site/data
cp -r site/. _site/ && python -m http.server -d _site 8000
python -m pytest -q tests
```

- `pipeline/engine.py`: Dashboard Normal model, SOS model, defense factors, depth roles (port of the original `engine.py`, same results)
- `pipeline/quarters.py`: quarter splits, inside-10 usage, team defense stats from play-by-play
- `pipeline/build.py`: per-game props, TD model, streaks, 1Q, matchup and injuries → JSON in `_site/data`
- `pipeline/odds.py`: FanDuel lines from The Odds API, with a credit budget
- `site/`: the app (plain HTML/JS, no build step). `site/model.js` recomputes the model in the browser when a line changes.
- `reference/original-scripts/`: the original workbook scripts, kept for reference

Model output for research, not betting advice.
