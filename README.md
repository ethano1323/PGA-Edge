# PGA Edge Model: factor test, v0.2

Finds out which factors really predict PGA scoring, before any betting site gets built. Free data, no API keys.
**Read `reports/factor_report.md` and `reports/extras_report.md` first.** The results are already in it; you only need to run the workflow to reproduce or refresh them.

## New in v0.2
- Tested weather, injuries, grass type, and LIV / DP World results.
- **Added:** wind at each golfer's tee time, and LIV + DP World rounds in the ratings.
- **Left out:** injuries, grass type, personal wind records.
- **Upgrading:** upload everything over the old files, then replace `.github/workflows/factor_test.yml` by hand (step 3).

## Setup (10 minutes)
1. GitHub -> **New repository** -> name it `PGA-Edge` -> Public (all the data is free and downloaded at run time) -> Create.
2. **Add file -> Upload files** -> drag in everything from the unzipped folder, keeping the folders.
3. `.github` usually won't drag in: **Add file -> Create new file** -> name it `.github/workflows/factor_test.yml` -> paste that file's contents -> Commit.
4. **Settings -> Actions -> General -> Workflow permissions -> Read and write -> Save.**
5. **Actions -> PGA factor test -> Run workflow.** Expect about 35-55 minutes. New results land in `reports/`.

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
| `scripts/extras.py` | Weather, injury and grass tests |
| `scripts/tours.py` | LIV and DP World test |
| `scripts/rankings.py`, `scripts/report*.py` | Power rankings and the two reports |
| `data/course_grass.csv` | Green type by course (mostly unverified; not used in the model) |

## Troubleshooting
| Problem | Fix |
|---|---|
| **STOPPED: could not download** | GitHub hiccup. Run it again. |
| **STOPPED: rounds_ext.csv / weather_history.csv is not available** | The public repo hosting it moved. Send Claude the line. |
| Fails at **Save results** (403) | Step 4. |

Data: [golfastr](https://github.com/array-carpenter/golfastr) by Ray Carpenter (MIT), built from ESPN scoring and PGA Tour ShotLink. The strokes-gained baseline in `data/sg_baseline.csv` is his. LIV / DP World rounds and weather history come from the public repo [golf-ext-data](https://github.com/jobro329/golf-ext-data) (ESPN and Open-Meteo data), downloaded at run time and not copied here. For research and entertainment, not financial advice.
