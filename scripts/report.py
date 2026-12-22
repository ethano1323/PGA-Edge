"""Write reports/factor_report.md from the JSON results."""
import json
import pandas as pd
from common import DATA, REPORTS
NAME = {"form12": "Recent form (last ~12 rounds)", "last_res": "Last event vs. expectation", "F_sg_putt": "Hot putting (fade it)",
        "F_sg_ott": "Recent driving (SG off the tee)", "long_off": "Layoff over 6 weeks", "last_week": "Played last week",
        "rookie": "Newcomer (under 60 tour rounds)", "ch": "Course history", "fit": "Course fit (SG mix x course)",
        "form6": "Form, 6-round window", "form24": "Form, 24-round window", "form48": "Form, 48-round window",
        "L_sg_ott": "Long-run SG off the tee", "L_sg_app": "Long-run SG approach", "L_sg_arg": "Long-run SG around the green",
        "L_sg_putt": "Long-run SG putting", "F_sg_app": "Recent SG approach", "F_sg_arg": "Recent SG around the green",
        "L_drive": "Driving distance", "dist_x_len": "Distance on long courses", "two_plus_weeks": "Heavy schedule (4+ events in 5 weeks)",
        "last_mc": "Missed the last cut"}
FLAG = {"long_off", "last_week", "rookie"}


def main():
    m, k, f = (json.load(open(DATA / x)) for x in ("model.json", "markets.json", "factors.json"))
    co = dict(zip(m["final"]["cols"], m["final"]["coef_all"]))
    b, n, z = m["base"]["mse_check"], m["final"]["mse_check"], m["null_check"]
    L = ["# PGA factor test: results", "",
         f"Fit on 2014-2019 ({f['base_fit']['events']} events), checked on 2020-2026 ({f['base_check']['events']} events, {f['base_check']['n']:,} rounds). Rules: `RULES.md`.", "",
         f"**Long-run skill alone explains {100*(z-b)/z:.1f}% of round-to-round scoring; with the factors below it is {100*(z-n)/z:.1f}%** ({100*((z-n)/(z-b)-1):.0f}% more signal). Better in {sum(v>0 for v in m['gain_by_year'].values())} of {len(m['gain_by_year'])} check years.", "",
         "**This does not show profit.** No free historical matchup odds exist, so nothing here was tested against a sportsbook line.", "",
         "## In the model", "", "| Factor | Size, strokes per round | z 2014-19 | z 2020-26 |", "|---|---|---|---|"]
    for c in sorted(m["confirm"], key=lambda c: -abs(co[c["factor"]] * (1 if c["factor"] in FLAG else c["sd"]))):
        a = co[c["factor"]]
        s = f"{a:+.2f} when it applies" if c["factor"] in FLAG else f"±{abs(a)*c['sd']:.2f} for a typical golfer"
        L.append(f"| {NAME[c['factor']]} | {s} | {c['z_fit']:+.1f} | {c['z_check']:+.1f} |")
    L += ["", "z is measured with every other factor already in the model. 2 or more in both periods is a pass.", "",
          "## Left out (nothing to add once the factors above are in)", "", "| Factor | z 2014-19 | z 2020-26 | Result |", "|---|---|---|---|"]
    for c in m["left_out"]:
        v = "WATCH (below the 2.6 entry bar)" if c["factor"] in ("dist_x_len", "L_drive", "two_plus_weeks") else "FAIL"
        L.append(f"| {NAME[c['factor']]} | {c['z_fit']:+.1f} | {c['z_check']:+.1f} | {v} |")
    L += ["", "## Between rounds (bets on rounds 2-4)", "", "| One stroke better than expected so far, per round, in... | carries into the next round |", "|---|---|"]
    for c in f["inevent_cat"]:
        L.append(f"| {dict(p_r_sg_ott='Off the tee', p_r_sg_app='Approach', p_r_sg_arg='Around the green', p_r_sg_putt='Putting')[c['factor']]} | {c['fit']:+.2f} (z {c['z_fit']:.1f}), check {c['check']:+.2f} (z {c['z_check']:.1f}) |")
    L += ["", f"Early tee time in rounds 1-2: {k['round_coef']['am12'][0]:+.2f} strokes.", "",
          "## Are the probabilities honest? (2020-2026)", "", "| Matchup pick | Bucket | Bets | Model said | Actually won |", "|---|---|---|---|---|"]
    for q in k["matchups"] + k["round2"]:
        L.append(f"| {q['market']} | {q['bucket']} | {q['n']:,} | {100*q['said']:.1f}% | {100*q['pick_wins']:.1f}% |")
    t = k["three"]
    L += [f"| 3-ball favorite (dead heats split) | all | {t['n']:,} | {100*t['fav_said']:.1f}% | {100*t['fav_hit']:.1f}% |", "",
          "Tournament pairs are neighbors by long-run skill (every golfer vs. the next three), so golfers repeat and the bets are not independent. Round pairs and 3-balls are the real groupings.", "",
          "| Finish market | Calibration slope (1 = right, under 1 = overconfident) | Gain over long-run skill, z |", "|---|---|---|"]
    for q in k["finish"]:
        L.append(f"| {q['market']} | {q['slope']:.2f} | {q['z']:+.1f} |")
    p = pd.read_csv(REPORTS / "rankings.csv").head(25)
    L += ["", "## Power rankings, neutral course (strokes per round vs. the average regular)", "", "| # | Golfer | Total | Long-run | Form | Driving trend | Putting fade |", "|---|---|---|---|---|---|---|"]
    for q in p.itertuples():
        L.append(f"| {q.rank} | {q.player} | {q.total:+.2f} | {q.long_run:+.2f} | {q.form:+.2f} | {q.driving_trend:+.2f} | {q.putting_fade:+.2f} |")
    L += ["", "## Limits", "",
          "- The factor tests above use PGA Tour events and majors only. The rankings also use LIV and DP World rounds. Korn Ferry is missing.",
          "- Weather, injuries, grass type, LIV and DP World: see `extras_report.md`.",
          "- Fit rounds before 2012 have no strokes gained by category; majors and some events since then don't either.",
          "- Entry into the final model used a stricter bar (z 2.6 on 2014-19) than RULES.md, because 22 factors were searched at once. Distance on long courses met the original bar but not this one."]
    (REPORTS / "factor_report.md").write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
