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
