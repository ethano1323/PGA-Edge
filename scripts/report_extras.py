"""Write reports/extras_report.md"""
import json
import pandas as pd
from common import DATA, REPORTS

def main():
    e, t = json.load(open(DATA / "extras.json")), json.load(open(DATA / "tours.json"))
    L = ["# Extra tests: weather, injuries, grass, LIV and DP World", "", "Each is tested on top of the nine-factor model. Rules: `RULES.md`, round 2. Nothing here was tested against sportsbook lines.", "",
         "| Test | Factor | Size | z fit | z check | Verdict |", "|---|---|---|---|---|---|"]
    N = dict(am12="Early tee time, R1-2 (strokes)", wind="Wind vs. the field, per 10 mph (strokes)", gust="Gusts vs. the field, per 10 mph", rain="Rain vs. the field, per mm/h",
             wind_record="Personal wind record", skill_x_wind="Overall skill x wind", L_drive_x_wind="Distance x wind", L_sg_ott_x_wind="Off the tee x wind", L_sg_app_x_wind="Approach x wind",
             L_sg_putt_x_wind="Putting x wind", drive_x_rain="Distance x rain", hard_record="Personal record on hard-scoring days", last_wd="Withdrew from last event", wd60="Withdrew in last 60 days",
             off120="Layoff over 120 days (beyond the 6-week factor)", grass_putt="Putting record on this green type", grass_putt_rel="Same, vs. his overall putting", grass_total="Total record on this green type")
    for g, k in (("Weather", "w1"), ("Weather", "w23"), ("Weather", "w4"), ("Injury", "injury"), ("Grass", "grass")):
        for c in e[k]:
            L.append(f"| {g} | {N[c['factor']]} | {c['check']:+.2f} | {c['z_fit']:+.1f} | {c['z_check']:+.1f} | {c['verdict']} |")
    L += ["", f"- Wind gap between early and late tee times in a round: median {e['round_gap']['median']:.1f} mph, one round in ten {e['round_gap']['p90']:.1f}+ mph. The weather here is what happened, not a forecast, so this is a ceiling.",
          "- Gusts measure the same thing as wind, so only wind goes in.",
          f"- Withdrawal rate is {100*e['wd_rate']['after_wd']:.1f}% after a withdrawal vs. {100*e['wd_rate']['otherwise']:.1f}% otherwise ({e['wd_rate']['n']} cases). Withdrawals are inferred from unfinished rounds; no free injury history exists.",
          f"- A golfer's putting edge on one grass barely repeats (odd vs. even years, correlation {e['grass_repeat']['corr']:.2f}, {e['grass_repeat']['n']} golfer-grass pairs). 'Total record on grass' loses its signal once his general over/under-performance is included (z +0.5 / +1.7), so it isn't about grass.",
          "- Green types are in `data/course_grass.csv`; most are from general knowledge and not verified.", "",
          "## LIV and DP World rounds in the ratings (2022-26, rounds 1-2)", "", "| Golfers | Rounds | Error before | Error after | z | Bias before | Bias after |", "|---|---|---|---|---|---|---|"]
    for g, q in t["LIV + DP World"].items():
        L.append(f"| {g} | {int(q['n']):,} | {q['before']:.3f} | {q['after']:.3f} | {q['z']:+.1f} | {q['bias_before']:+.2f} | {q['bias_after']:+.2f} |")
    L += ["", f"Settings were chosen on 2018-21 with DP World only (gain z {t['fit_z']:+.1f}); LIV didn't exist then, so LIV has a check period but no fit period. Better in {sum(v>0 for v in t['by_year'].values())} of 5 years.",
          "Bias = strokes per round the model was too low (+) or too high (-). Golfers new to the PGA Tour but not to pro golf no longer get the newcomer bonus; that rule was added after seeing the rankings and helped in both periods.", "",
          "## Updated power rankings (neutral course, all tours)", "", "| # | Golfer | Tour | Total | Long-run | Form |", "|---|---|---|---|---|---|"]
    for q in pd.read_csv(REPORTS / "rankings.csv").head(30).itertuples():
        L.append(f"| {q.rank} | {q.player} | {q.main_tour} | {q.total:+.2f} | {q.long_run:+.2f} | {q.form:+.2f} |")
    (REPORTS / "extras_report.md").write_text("\n".join(L) + "\n"); print("\n".join(L[:62]))

if __name__ == "__main__":
    main()
