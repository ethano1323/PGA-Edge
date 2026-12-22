"""Power rankings as of the newest data, on a neutral course. Output: reports/rankings.csv"""
import json
import numpy as np
import pandas as pd
import ratings as R
from common import DATA, REPORTS

def main():
    r = R.load(); M = json.load(open(DATA / "model.json"))["final"]
    last = r.start_date.max(); day = last + pd.Timedelta(days=7)
    rec = r[r.start_date > last - pd.Timedelta(days=300)]
    n = rec.groupby("player_id").size()
    who = rec[rec.player_id.isin(n[n >= 30].index)].drop_duplicates("player_id").copy()
    who = who.assign(tournament_id="now", tournament_name="now", start_date=day, year=day.year, course_id=None, yards=np.nan, sg=0.0)
    who["round"] = 1
    who[R.EXTRA] = np.nan
    f = R.walk(pd.concat([r, who], ignore_index=True), last_year=day.year)
    f = f[f.tournament_id == "now"].copy()
    f["rookie"] = (f.n_all < 60).astype(float)
    # schedule-dependent factors (layoff, played last week) are left neutral here; they are applied to a real field
    f["long_off"] = f["last_week"] = 0.0
    X = f[M["cols"]].fillna(0); X = X - X.mean()
    C = X * np.array(M["coef_all"])
    out = pd.DataFrame({"player": f.player_name, "total": C.sum(axis=1), "long_run": C.rating + C.thin,
                        "form": C.form12 + C.last_res, "driving_trend": C.F_sg_ott, "putting_fade": C.F_sg_putt,
                        "newcomer": C.rookie, "rounds_300d": f.player_id.map(n)}).sort_values("total", ascending=False)
    out.insert(0, "rank", range(1, len(out) + 1))
    REPORTS.mkdir(exist_ok=True)
    out.round(2).to_csv(REPORTS / "rankings.csv", index=False)
    print("data through event starting", last.date(), "golfers", len(out)); print(out.head(15).round(2).to_string(index=False))

if __name__ == "__main__":
    main()
