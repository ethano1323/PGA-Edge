# Extra tests: weather, injuries, grass, LIV and DP World

Each is tested on top of the nine-factor model. Rules: `RULES.md`, round 2. Nothing here was tested against sportsbook lines.

| Test | Factor | Size | z fit | z check | Verdict |
|---|---|---|---|---|---|
| Weather | Early tee time, R1-2 (strokes) | +0.26 | +4.1 | +4.7 | PASS |
| Weather | Wind vs. the field, per 10 mph (strokes) | -1.56 | -7.3 | -9.0 | PASS |
| Weather | Gusts vs. the field, per 10 mph | -0.69 | -6.7 | -7.9 | PASS |
| Weather | Rain vs. the field, per mm/h | -0.06 | -2.7 | -0.5 | WATCH |
| Weather | Personal wind record | +0.10 | +1.9 | +1.4 | FAIL |
| Weather | Overall skill x wind | -0.03 | -0.2 | -0.5 | FAIL |
| Weather | Distance x wind | -0.10 | -0.1 | -1.2 | FAIL |
| Weather | Off the tee x wind | -0.30 | -0.9 | -3.1 | WATCH |
| Weather | Approach x wind | -0.07 | -0.8 | -1.1 | FAIL |
| Weather | Putting x wind | -0.02 | -0.5 | -0.4 | FAIL |
| Weather | Distance x rain | +0.12 | -0.8 | +1.1 | FAIL |
| Weather | Personal record on hard-scoring days | -0.04 | +1.4 | -0.5 | FAIL |
| Injury | Withdrew from last event | -0.02 | -0.8 | -0.2 | FAIL |
| Injury | Withdrew in last 60 days | -0.07 | -1.9 | -1.1 | FAIL |
| Injury | Layoff over 120 days (beyond the 6-week factor) | -0.08 | -0.6 | -1.1 | FAIL |
| Grass | Putting record on this green type | +0.26 | -0.3 | +3.5 | FAIL |
| Grass | Same, vs. his overall putting | +0.06 | -0.1 | +0.8 | FAIL |
| Grass | Total record on this green type | +0.28 | +1.1 | +3.8 | WATCH |

- Wind gap between early and late tee times in a round: median 1.4 mph, one round in ten 4.3+ mph. The weather here is what happened, not a forecast, so this is a ceiling.
- Gusts measure the same thing as wind, so only wind goes in.
- Withdrawal rate is 2.8% after a withdrawal vs. 1.3% otherwise (898 cases). Withdrawals are inferred from unfinished rounds; no free injury history exists.
- A golfer's putting edge on one grass barely repeats (odd vs. even years, correlation 0.07, 878 golfer-grass pairs). 'Total record on grass' loses its signal once his general over/under-performance is included (z +0.5 / +1.7), so it isn't about grass.
- Green types are in `data/course_grass.csv`; most are from general knowledge and not verified.

## LIV and DP World rounds in the ratings (2022-26, rounds 1-2)

| Golfers | Rounds | Error before | Error after | z | Bias before | Bias after |
|---|---|---|---|---|---|---|
| everyone | 53,644 | 7.879 | 7.845 | +3.2 | +0.00 | +0.00 |
| majors | 5,338 | 8.681 | 8.623 | +1.2 | +0.00 | +0.00 |
| golfers with 3+ LIV events in the last year | 533 | 8.719 | 8.173 | +2.2 | +0.53 | -0.01 |
| golfers with 5+ DP World events in the last year | 5,626 | 7.941 | 7.783 | +2.1 | +0.27 | -0.06 |
| golfers with neither | 39,585 | 7.858 | 7.844 | +4.0 | -0.05 | -0.00 |

Settings were chosen on 2018-21 with DP World only (gain z +2.8); LIV didn't exist then, so LIV has a check period but no fit period. Better in 5 of 5 years.
Bias = strokes per round the model was too low (+) or too high (-). Golfers new to the PGA Tour but not to pro golf no longer get the newcomer bonus; that rule was added after seeing the rankings and helped in both periods.

## Updated power rankings (neutral course, all tours)

| # | Golfer | Tour | Total | Long-run | Form |
|---|---|---|---|---|---|
| 1 | Scottie Scheffler | PGA | +2.87 | +2.83 | +0.12 |
| 2 | Xander Schauffele | PGA | +1.78 | +1.71 | +0.07 |
| 3 | Rory McIlroy | PGA | +1.76 | +1.94 | -0.11 |
| 4 | Joaquín Niemann | LIV | +1.70 | +1.54 | +0.25 |
| 5 | Patrick Cantlay | PGA | +1.68 | +1.56 | +0.06 |
| 6 | Bryson DeChambeau | LIV | +1.67 | +1.59 | +0.10 |
| 7 | Ludvig Åberg | PGA | +1.65 | +1.62 | +0.08 |
| 8 | Tommy Fleetwood | PGA | +1.65 | +1.77 | -0.11 |
| 9 | Russell Henley | PGA | +1.63 | +1.61 | +0.09 |
| 10 | Shane Lowry | PGA | +1.63 | +1.40 | +0.15 |
| 11 | Sam Burns | PGA | +1.62 | +1.57 | +0.10 |
| 12 | Jon Rahm | LIV | +1.60 | +1.78 | -0.18 |
| 13 | Cameron Young | PGA | +1.55 | +1.41 | +0.02 |
| 14 | Si Woo Kim | PGA | +1.54 | +1.47 | +0.10 |
| 15 | Chris Gotterup | PGA | +1.49 | +1.29 | +0.20 |
| 16 | Hideki Matsuyama | PGA | +1.48 | +1.35 | +0.05 |
| 17 | Matt Fitzpatrick | PGA | +1.48 | +1.69 | -0.01 |
| 18 | Jacob Bridgeman | PGA | +1.47 | +1.19 | +0.31 |
| 19 | Eugenio Chacarra | DPWT | +1.43 | +1.07 | +0.25 |
| 20 | J.J. Spaun | PGA | +1.40 | +1.21 | +0.19 |
| 21 | Collin Morikawa | PGA | +1.39 | +1.52 | -0.02 |
| 22 | Robert MacIntyre | PGA | +1.37 | +1.24 | +0.14 |
| 23 | Ben Griffin | PGA | +1.34 | +1.24 | +0.08 |
| 24 | Justin Thomas | PGA | +1.34 | +1.20 | +0.01 |
| 25 | Tyrrell Hatton | LIV | +1.29 | +1.34 | +0.20 |
| 26 | Ben James | PGA | +1.27 | +1.09 | +0.17 |
| 27 | Min Woo Lee | PGA | +1.27 | +1.13 | +0.21 |
| 28 | Ryan Gerard | PGA | +1.25 | +1.20 | +0.15 |
| 29 | Viktor Hovland | PGA | +1.25 | +1.36 | -0.02 |
| 30 | Adam Scott | PGA | +1.24 | +1.26 | -0.03 |
