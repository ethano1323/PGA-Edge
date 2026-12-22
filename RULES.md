# Factor-test rules (written before any factor was tested, Dec 21, 2026)

**Periods.** Ratings warm up on 2004-2013. **Fit** = 2014-2019. **Check** = 2020-2026. Nothing is chosen on the check period.

**No peeking.** Every rating and factor uses only rounds from events that started earlier. Between-round factors use only earlier rounds of the same event.

**Target.** A golfer's strokes against the average of the golfers in the same round on the same course.
Pre-tournament factors are judged on rounds 1-2 only, before the cut removes the bad scores.

**Baseline.** Long-run skill: decayed average of field-adjusted strokes gained, shrunk for small samples.

**A factor PASSES only if all three hold, on top of the baseline (plus form, once form passes):**
1. Same sign in fit and check.
2. Event-clustered |z| >= 2 in **both** periods.
3. With the coefficient frozen from the fit period, it lowers squared error in the check period.

**WATCH** = same sign in both, z >= 2 in only one, error not worse. **FAIL** = anything else. Only PASS goes in the model.

**Factors on the list:** recent form (several windows); strokes gained by category (off the tee, approach, around the green, putting), long-run and recent; driving distance; course history; course fit (category skill x course); distance x course length; event history when the course changed; layoff; back-to-back weeks; last week's finish; experience; morning/afternoon tee time; how the golfer played earlier rounds of the same event, by category.

---
# Extra tests, round 2 (written before running them, Dec 21, 2026)
Same three pass conditions, now **on top of the nine-factor model**. Periods change only where the data starts late.

| Test | Data | Fit / check |
|---|---|---|
| **Weather 1:** wind a golfer faces vs. the rest of that round's field (5 hours from his tee time), beyond the early-tee-time effect | Open-Meteo hourly, 2022 on | 2022-23 / 2024-26 |
| **Weather 2:** personal wind record (his earlier rounds in wind, shrunk) x this round's wind | same | same |
| **Weather 3:** skill type x wind (overall, distance, off the tee, approach, putting); distance x rain | same | same |
| **Weather 4:** personal record on hard-scoring days x how hard the day played (stand-in for bad weather, longer history) | scores | 2014-19 / 2020-26 |
| **Injury 1:** withdrew from his last event; withdrew in the last 60 days | hole scores, tee times | 2014-19 / 2020-26 |
| **Injury 2:** layoff over 120 days, beyond the 6-week layoff factor | dates | same |
| **Grass 1:** personal putting record on this green type; **Grass 2:** personal total record on it | course -> grass table | same |
| **LIV / DP World:** add their rounds to the ratings, refit nothing else, compare error on PGA Tour and major rounds | ESPN scores | choose settings on 2018-21, check 2022-26 |

Weather here is what actually happened. A forecast is less accurate, so these results are a **ceiling** on what weather can add.
