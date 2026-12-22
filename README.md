# PGA Edge Model, v1.0

A paper-trading site for PGA betting: type in a line, get a fair price, a "bet at X or better" number, the reasons, and automatic grading. Free data, no API keys.
**The ratings are backtested. The betting edge is not** (no free matchup odds history exists), so treat every play as paper until the Tracker says PROVEN.

## Set up the site (about 10 minutes)
1. **Upload.** In your `PGA-Edge` repo: **Add file -> Upload files** -> drag in everything from the unzipped folder, keeping the folders -> **Commit**. Let it replace the old files. `data/history.parquet` (4 MB) must be included.
2. **Add the workflow by hand** (`.github` won't drag in): **Add file -> Create new file** -> name it `.github/workflows/live.yml` -> paste that file's contents -> **Commit**.
3. **Settings -> Actions -> General -> Workflow permissions -> Read and write -> Save.**
4. **Settings -> Pages** -> *Deploy from a branch* -> `main` / `(root)` -> **Save**. Site: `https://ethano1323.github.io/PGA-Edge/`
5. **Actions -> PGA live -> Run workflow** -> mode **update** -> **Run**. Until a tournament is within 8 days, the site just names the next event.
6. **Optional, Discord:** make a channel -> Integrations -> Webhooks -> copy the URL. In the repo: **Settings -> Secrets and variables -> Actions -> New repository secret** -> `DISCORD_WEBHOOK_URL`. Add a **variable** named `SITE_URL` with your site link.
7. **Optional, on the site's Settings tab:** cross-device sync and the Refresh button. Your NFL/NHL token works if you add this repo to it (*Gists* and *Actions*: Read and write).

## Your week
| When | You do |
|---|---|
| **Tue / Wed** | **Golfers** tab: compare the "Bet at" prices to your books for top finishes, cut and winner. **Check lines**: type or paste matchups. Save what qualifies. |
| **Before each round** | **This round** tab: wind note and real groups with "Bet at" prices. Next-round prices are ready after the last group finishes. |
| **Injury news** | Golfers tab -> tap the name -> 🚑. His plays disappear. |
| **After** | Nothing. Bets grade themselves. If a golfer withdraws, the bet says *Needs your call*, since books settle that differently. |

### Pasting lines
```
McIlroy -125 vs Fleetwood +105
Burns -110 / Cameron Young -110
```
3-balls: three golfers on a line. Top finishes, cut and winner: one golfer per line (`Henley +250`).

## Edge needed for a play (editable in Settings)
| Market | Edge | Why |
|---|---|---|
| Matchups, 3-balls | 10% (5-10% is logged, not played) | Data Golf's own bets made roughly +1% to +4% at a 5% edge and +5% to +9% at 10% (2021-22) |
| Top 5/10/20, make/miss cut | 15% | Bigger book margins; other published tests found no profit backing golfers here |
| Winner, Round 1 leader | 25% | Longest odds, largest margins |

**PROVEN** = 100+ graded plays in that market, a profit, and z of 2.5 or more.

## What runs when (Central time)
| Job | When |
|---|---|
| Ratings rebuild | Monday 4:20 PM, Tuesday and Wednesday 6:20 AM |
| Field, tee times, wind | Monday-Wednesday, 4 times a day |
| Scores and next-round prices | Thursday-Sunday, every 30 minutes, 5 AM to midnight |

GitHub often starts scheduled jobs 5-30 minutes late. Use **Refresh** on the site if you're in a hurry. (Times are an hour later in summer.)

## How prices are made
1. **Rating** = long-run strokes gained + the nine factors that passed the backtest. LIV and DP World rounds count.
2. **+ tee time and wind:** 1.56 strokes per 10 mph vs. the field, times 0.8 inside two days and 0.6 before that, because it's a forecast. Those two discounts are my judgment; every forecast is saved in `data/forecasts/` so they can be checked later.
3. **20,000 simulated tournaments** with the cut, ties and dead heats. Finished rounds use real scores.
4. **Between rounds**, each stroke a golfer has beaten expectations by (per round) adds 0.07. The backtest liked driving form more (0.20), but shot data isn't out until Monday, so the site can only use scores.

Known soft spots: multi-course weeks (The American Express, Farmers, Pebble Beach, RSM), where scores on different courses aren't comparable until everyone has rotated; golfers marked *thin data*; and golfers from tours that aren't covered.

## Overrides
Edit `data/overrides.json` if something needs correcting. Leave `{}` otherwise.
```
{"cut": 65, "cut_round": 2}        change the cut (0 = no cut)
{"out": ["Golfer Name"]}           remove a golfer
{"event_id": "401811931"}          force an event
```
Set it back to `{}` after the event.

---

# The factor tests

Finds out which factors really predict PGA scoring, before any betting site gets built. Free data, no API keys.
**Read `reports/factor_report.md` and `reports/extras_report.md` first.** The results are already in it; you only need to run the workflow to reproduce or refresh them.

### New in v0.2
- Tested weather, injuries, grass type, and LIV / DP World results.
- **Added:** wind at each golfer's tee time, and LIV + DP World rounds in the ratings.
- **Left out:** injuries, grass type, personal wind records.

### Run the factor tests (optional)
Add `.github/workflows/factor_test.yml` by hand like the live one, then **Actions -> PGA factor test -> Run workflow.** Expect about 35-55 minutes. New results land in `reports/`.

### Files
| File | Does |
|---|---|
| `RULES.md` | Pass/fail rules, written before testing |
| `index.html` | The site |
| `scripts/live_build.py` | Rebuilds ratings for this week's course |
| `scripts/live_update.py` | Field, scores, wind, simulations, results, alerts |
| `scripts/espn.py`, `scripts/courses.py` | ESPN reader; course matching |
| `data/history.parquet` | Every rated round through 2025, plus LIV and DP World |
| `scripts/fetch.py` | Downloads hole, shot, tee-time and yardage files |
| `scripts/build_rounds.py` | One row per golfer per round, with strokes gained by category |
| `scripts/ratings.py` | Walk-forward ratings and factors (`python ratings.py tune` re-runs the settings search) |
| `scripts/factors.py` | Tests each factor alone |
| `scripts/model.py` | Makes them compete; picks on 2014-19, confirms on 2020-26 |
| `scripts/simulate.py` | 10,000 simulations per event; checks every market's probabilities |
| `scripts/extras.py` | Weather, injury and grass tests |
| `scripts/tours.py` | LIV and DP World test |
| `scripts/rankings.py`, `scripts/report*.py` | Power rankings and the two reports |
| `data/course_grass.csv` | Green type by course (mostly unverified; not used in the model) |

## Troubleshooting
| Problem | Fix |
|---|---|
| Site says *No data yet* | Run step 5. |
| **STOPPED: missing from the repo** | The line names the file. Upload it into that folder. |
| **STOPPED: ESPN's calendar didn't answer** | The next run tries again. |
| A price looks wrong | Check the golfer's reasons, the yellow notes at the top, and injury news. If it still looks off, send Claude a screenshot. |
| **STOPPED: could not download** | GitHub hiccup. Run it again. |
| **STOPPED: rounds_ext.csv / weather_history.csv is not available** | The public repo hosting it moved. Send Claude the line. |
| Fails at **Save results** (403) | Step 3. |

Data: [golfastr](https://github.com/array-carpenter/golfastr) by Ray Carpenter (MIT), built from ESPN scoring and PGA Tour ShotLink. The strokes-gained baseline in `data/sg_baseline.csv` is his. Live fields, scores and tee times: ESPN. Forecasts: Open-Meteo. LIV / DP World history and weather history come from the public repo [golf-ext-data](https://github.com/jobro329/golf-ext-data) (ESPN and Open-Meteo data). For research and entertainment, not financial advice.
