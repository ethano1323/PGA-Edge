# PGA factor test: results

Fit on 2014-2019 (263 events), checked on 2020-2026 (296 events, 72,916 rounds). Rules: `RULES.md`.

**Long-run skill alone explains 8.1% of round-to-round scoring; with the factors below it is 8.7%** (8% more signal). Better in 7 of 7 check years.

**This does not show profit.** No free historical matchup odds exist, so nothing here was tested against a sportsbook line.

## In the model

| Factor | Size, strokes per round | z 2014-19 | z 2020-26 |
|---|---|---|---|
| Newcomer (under 60 tour rounds) | +0.33 when it applies | +4.4 | +7.3 |
| Layoff over 6 weeks | -0.27 when it applies | -5.6 | -4.2 |
| Played last week | +0.13 when it applies | +3.4 | +4.8 |
| Recent form (last ~12 rounds) | ±0.10 for a typical golfer | +6.1 | +5.5 |
| Hot putting (fade it) | ±0.08 for a typical golfer | -5.2 | -6.9 |
| Last event vs. expectation | ±0.07 for a typical golfer | +4.2 | +6.2 |
| Course fit (SG mix x course) | ±0.06 for a typical golfer | +3.9 | +5.8 |
| Course history | ±0.05 for a typical golfer | +4.0 | +4.6 |
| Recent driving (SG off the tee) | ±0.04 for a typical golfer | +4.2 | +2.4 |

z is measured with every other factor already in the model. 2 or more in both periods is a pass.

## Left out (nothing to add once the factors above are in)

| Factor | z 2014-19 | z 2020-26 | Result |
|---|---|---|---|
| Form, 6-round window | -1.4 | +0.1 | FAIL |
| Form, 24-round window | +1.7 | -1.4 | FAIL |
| Form, 48-round window | +1.8 | -1.6 | FAIL |
| Long-run SG off the tee | -0.8 | -1.4 | FAIL |
| Long-run SG approach | -0.3 | -0.2 | FAIL |
| Long-run SG around the green | +0.8 | -0.1 | FAIL |
| Long-run SG putting | +1.1 | +1.5 | FAIL |
| Recent SG approach | -0.4 | -0.6 | FAIL |
| Recent SG around the green | -0.6 | -1.2 | FAIL |
| Driving distance | +2.0 | +1.6 | WATCH (below the 2.6 entry bar) |
| Distance on long courses | +2.2 | +3.1 | WATCH (below the 2.6 entry bar) |
| Heavy schedule (4+ events in 5 weeks) | +1.4 | +2.1 | WATCH (below the 2.6 entry bar) |
| Missed the last cut | +0.4 | +0.6 | FAIL |

## Between rounds (bets on rounds 2-4)

| One stroke better than expected so far, per round, in... | carries into the next round |
|---|---|
| Off the tee | +0.20 (z 7.7), check +0.18 (z 10.9) |
| Approach | +0.07 (z 8.5), check +0.08 (z 11.1) |
| Around the green | +0.04 (z 3.7), check +0.04 (z 3.0) |
| Putting | +0.03 (z 2.5), check +0.04 (z 5.5) |

Early tee time in rounds 1-2: +0.21 strokes.

## Are the probabilities honest? (2020-2026)

| Matchup pick | Bucket | Bets | Model said | Actually won |
|---|---|---|---|---|
| Tournament matchup | all | 95,928 | 54.2% | 54.0% |
| Tournament matchup | 50-53% | 43,688 | 51.4% | 51.4% |
| Tournament matchup | 53-56% | 28,559 | 54.4% | 53.9% |
| Tournament matchup | 56-60% | 17,306 | 57.6% | 57.8% |
| Tournament matchup | 60-65% | 5,303 | 61.8% | 60.5% |
| Tournament matchup | 65-100% | 1,072 | 68.4% | 66.0% |
| Round matchup (tie = void) | all | 85,888 | 57.9% | 58.2% |
| Round matchup (tie = void) | 50-53% | 22,276 | 51.5% | 51.7% |
| Round matchup (tie = void) | 53-56% | 18,996 | 54.4% | 55.1% |
| Round matchup (tie = void) | 56-60% | 18,701 | 57.9% | 58.5% |
| Round matchup (tie = void) | 60-65% | 13,960 | 62.3% | 62.5% |
| Round matchup (tie = void) | 65-100% | 11,955 | 70.0% | 69.7% |
| Rounds 1-2 | all | 60,005 | 58.0% | 58.4% |
| Rounds 3-4 | all | 25,883 | 57.6% | 57.6% |
| 3-ball favorite (dead heats split) | all | 26,406 | 41.7% | 41.8% |

Tournament pairs are neighbors by long-run skill (every golfer vs. the next three), so golfers repeat and the bets are not independent. Round pairs and 3-balls are the real groupings.

| Finish market | Calibration slope (1 = right, under 1 = overconfident) | Gain over long-run skill, z |
|---|---|---|
| Winner | 1.11 | +2.2 |
| Top 5 | 1.02 | +3.0 |
| Top 10 | 1.02 | +3.4 |
| Top 20 | 0.98 | +4.1 |
| Make cut | 0.88 | +5.5 |

## Power rankings, neutral course (strokes per round vs. the average regular)

| # | Golfer | Total | Long-run | Form | Driving trend | Putting fade |
|---|---|---|---|---|---|---|
| 1 | Scottie Scheffler | +2.87 | +2.83 | +0.12 | +0.01 | -0.09 |
| 2 | Xander Schauffele | +1.78 | +1.71 | +0.07 | +0.04 | -0.03 |
| 3 | Rory McIlroy | +1.76 | +1.94 | -0.11 | +0.02 | -0.08 |
| 4 | Joaquín Niemann | +1.70 | +1.54 | +0.25 | +0.07 | -0.15 |
| 5 | Patrick Cantlay | +1.68 | +1.56 | +0.06 | +0.00 | +0.06 |
| 6 | Bryson DeChambeau | +1.67 | +1.59 | +0.10 | +0.07 | -0.09 |
| 7 | Ludvig Åberg | +1.65 | +1.62 | +0.08 | +0.01 | -0.05 |
| 8 | Tommy Fleetwood | +1.65 | +1.77 | -0.11 | -0.01 | +0.00 |
| 9 | Russell Henley | +1.63 | +1.61 | +0.09 | +0.06 | -0.12 |
| 10 | Shane Lowry | +1.63 | +1.40 | +0.15 | +0.03 | +0.06 |
| 11 | Sam Burns | +1.62 | +1.57 | +0.10 | +0.01 | -0.04 |
| 12 | Jon Rahm | +1.60 | +1.78 | -0.18 | +0.08 | -0.08 |
| 13 | Cameron Young | +1.55 | +1.41 | +0.02 | +0.06 | +0.07 |
| 14 | Si Woo Kim | +1.54 | +1.47 | +0.10 | +0.01 | -0.03 |
| 15 | Chris Gotterup | +1.49 | +1.29 | +0.20 | +0.08 | -0.07 |
| 16 | Hideki Matsuyama | +1.48 | +1.35 | +0.05 | +0.07 | +0.01 |
| 17 | Matt Fitzpatrick | +1.48 | +1.69 | -0.01 | -0.06 | -0.13 |
| 18 | Jacob Bridgeman | +1.47 | +1.19 | +0.31 | +0.08 | -0.11 |
| 19 | Eugenio Chacarra | +1.43 | +1.07 | +0.25 | -0.02 | +0.13 |
| 20 | J.J. Spaun | +1.40 | +1.21 | +0.19 | +0.01 | -0.01 |
| 21 | Collin Morikawa | +1.39 | +1.52 | -0.02 | +0.03 | -0.14 |
| 22 | Robert MacIntyre | +1.37 | +1.24 | +0.14 | +0.00 | -0.01 |
| 23 | Ben Griffin | +1.34 | +1.24 | +0.08 | +0.00 | +0.03 |
| 24 | Justin Thomas | +1.34 | +1.20 | +0.01 | +0.07 | +0.06 |
| 25 | Tyrrell Hatton | +1.29 | +1.34 | +0.20 | -0.01 | -0.24 |

## Limits

- The factor tests above use PGA Tour events and majors only. The rankings also use LIV and DP World rounds. Korn Ferry is missing.
- Weather, injuries, grass type, LIV and DP World: see `extras_report.md`.
- Fit rounds before 2012 have no strokes gained by category; majors and some events since then don't either.
- Entry into the final model used a stricter bar (z 2.6 on 2014-19) than RULES.md, because 22 factors were searched at once. Distance on long courses met the original bar but not this one.
