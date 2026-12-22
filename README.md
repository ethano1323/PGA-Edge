# PGA Edge Model: factor test, v0.1

Finds out which factors really predict PGA scoring, before any betting site gets built. Free data, no API keys.
**Read `reports/factor_report.md` first.** The results are already in it; you only need to run the workflow to reproduce or refresh them.

## Setup (10 minutes)
1. GitHub -> **New repository** -> name it `PGA-Edge` -> Public (all the data is free and downloaded at run time) -> Create.
2. **Add file -> Upload files** -> drag in everything from the unzipped folder, keeping the folders.
3. `.github` usually won't drag in: **Add file -> Create new file** -> name it `.github/workflows/factor_test.yml` -> paste that file's contents -> Commit.
4. **Settings -> Actions -> General -> Workflow permissions -> Read and write -> Save.**
5. **Actions -> PGA factor test -> Run workflow.** Expect about 25-40 minutes. New results land in `reports/`.

## Files
| File | Does |
|---|---|
| `RULES.md` | Pass/fail rules, written before testing |
| `scripts/fetch.py` | Downloads hole, shot, tee-time and yardage files |
| `scripts/build_rounds.py` | One row per golfer per round, with strokes gained by category |
| `scripts/ratings.py` | Walk-forward ratings and factors (`python ratings.py tune` re-runs the settings search) |
| `scripts/factors.py` | Tests each factor alone |
| `scripts/model.py` | Makes them compete; picks on 2014-19, confirms on 2020-26 |
| `scripts/simulate.py` | 10,000 simulations per event; checks every market's probabilities |
| `scripts/rankings.py`, `scripts/report.py` | Power rankings and the report |

## Troubleshooting
| Problem | Fix |
|---|---|
| **STOPPED: could not download** | GitHub hiccup. Run it again. |
| Fails at **Save results** (403) | Step 4. |

Data: [golfastr](https://github.com/array-carpenter/golfastr) by Ray Carpenter (MIT), built from ESPN scoring and PGA Tour ShotLink. The strokes-gained baseline in `data/sg_baseline.csv` is his. For research and entertainment, not financial advice.
