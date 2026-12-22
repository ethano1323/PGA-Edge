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
| 1 | Scottie Scheffler | +2.58 | +2.55 | +0.10 | +0.00 | -0.08 |
| 2 | Rory McIlroy | +1.58 | +1.59 | +0.02 | +0.02 | -0.06 |
| 3 | Tommy Fleetwood | +1.50 | +1.49 | +0.01 | -0.01 | +0.02 |
| 4 | Xander Schauffele | +1.48 | +1.42 | +0.06 | +0.03 | -0.03 |
| 5 | Patrick Cantlay | +1.38 | +1.28 | +0.04 | +0.00 | +0.06 |
| 6 | Russell Henley | +1.34 | +1.33 | +0.08 | +0.05 | -0.12 |
| 7 | Ludvig Åberg | +1.32 | +1.27 | +0.09 | +0.01 | -0.05 |
| 8 | Sam Burns | +1.32 | +1.28 | +0.08 | +0.00 | -0.04 |
| 9 | Cameron Young | +1.26 | +1.12 | +0.02 | +0.06 | +0.07 |
| 10 | Si Woo Kim | +1.20 | +1.13 | +0.10 | +0.01 | -0.03 |
| 11 | Chris Gotterup | +1.17 | +0.99 | +0.18 | +0.07 | -0.07 |
| 12 | Hideki Matsuyama | +1.17 | +1.04 | +0.04 | +0.07 | +0.02 |
| 13 | Jacob Bridgeman | +1.15 | +0.90 | +0.29 | +0.07 | -0.12 |
| 14 | Viktor Hovland | +1.10 | +1.06 | +0.13 | +0.02 | -0.11 |
| 15 | Collin Morikawa | +1.09 | +1.24 | -0.03 | +0.02 | -0.14 |
| 16 | Matt Fitzpatrick | +1.04 | +1.25 | -0.03 | -0.05 | -0.13 |
| 17 | Justin Thomas | +1.01 | +0.90 | -0.01 | +0.06 | +0.07 |
| 18 | Ben Griffin | +1.01 | +0.93 | +0.04 | -0.00 | +0.04 |
| 19 | Ben James | +0.96 | +0.79 | +0.15 | +0.09 | -0.07 |
| 20 | Ryan Gerard | +0.95 | +0.85 | +0.19 | +0.03 | -0.12 |
| 21 | Adam Scott | +0.95 | +0.85 | +0.09 | -0.01 | +0.02 |
| 22 | J.J. Spaun | +0.88 | +0.84 | +0.03 | +0.01 | +0.00 |
| 23 | Michael Thorbjornsen | +0.88 | +0.57 | +0.22 | +0.07 | +0.02 |
| 24 | Maverick McNealy | +0.86 | +0.87 | +0.02 | +0.01 | -0.04 |
| 25 | Jackson Koivun | +0.85 | +0.72 | +0.12 | +0.03 | -0.03 |

## Limits

- Only PGA Tour events and majors are rated. LIV, DP World and Korn Ferry results are missing, so those golfers are less certain.
- Weather forecasts, injuries and grass type were not tested.
- Fit rounds before 2012 have no strokes gained by category; majors and some events since then don't either.
- Entry into the final model used a stricter bar (z 2.6 on 2014-19) than RULES.md, because 22 factors were searched at once. Distance on long courses met the original bar but not this one.
