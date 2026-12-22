"""Do LIV and DP World Tour rounds make the ratings better? Output: data/tours.json"""
import json
import numpy as np
import pandas as pd
import ratings as R
from common import DATA, RAW
from factors import ols

M = json.load(open(DATA / "model.json"))["final"]
COLS, B = M["cols"], np.array(M["coef"])
MAJ = r"Masters|U\.S\. Open|PGA Championship|The Open|Open Championship"


def ext_rounds(r):
    x = pd.read_csv(RAW / "rounds_ext.csv", dtype={"player_id": str, "tournament_id": str}, low_memory=False)
    x = x[~x.tournament_id.isin(r.tournament_id) & x["round"].between(1, 4) & x.score.between(55, 95)]
    x = x[~((x.tournament_name.str.contains("Dunhill Links")) & (x["round"] <= 3))]
    x = x[~x.tournament_name.str.contains("Team|Match Play|Zurich", regex=True)]
    x = x.drop_duplicates(["tournament_id", "player_id", "round"])
    g = x.groupby(["tournament_id", "round"]).score
    x["sg"] = g.transform("mean") - x.score
    x = x[g.transform("size") >= 15].copy()
    x["start_date"] = pd.to_datetime(x.start_date)
    x["ext"] = True; x["course_id"] = None
    return x[["year", "tournament_id", "tournament_name", "player_id", "player_name", "round", "score", "par", "sg", "start_date", "ext", "course_id", "tour"]]


def join(r, x):
    a = pd.concat([r.assign(ext=False, tour="pga"), x], ignore_index=True)
    return a.sort_values(["start_date", "tournament_id", "player_id", "round"], kind="stable").reset_index(drop=True)


def score(r, f):
    f = f.copy()
    f["long_off"] = (f.days_off.fillna(400) > 42).astype(float); f["rookie"] = (f.n_all < 60).astype(float)
    f[COLS] = f[COLS].fillna(0)
    d = r[(r.year >= 2014) & (r["round"] <= 2)].merge(f[["tournament_id", "player_id"] + COLS], on=["tournament_id", "player_id"])
    d["e"] = (d.sg - R.center(d, COLS).values @ B) ** 2
    d["p"] = R.center(d, COLS).values @ B
    return d.set_index(["tournament_id", "player_id", "round"])


def z(a, b, ev):
    q = pd.Series((a - b).values).groupby(ev.values).sum()
    return float(q.sum() / np.sqrt((q ** 2).sum()))


def main():
    r = R.load(); x = ext_rounds(r)
    print(x.groupby(["tour", "year"]).agg(ev=("tournament_id", "nunique"), n=("sg", "size")).unstack(0))
    base = score(r, R.walk(r))
    # golfer groups, known before each event
    k = x[["player_id", "start_date", "tour"]].drop_duplicates()
    ev = base.reset_index()[["tournament_id", "player_id", "start_date"]].drop_duplicates()
    m = ev.merge(k, on="player_id", suffixes=("", "_x"))
    m = m[(m.start_date_x < m.start_date) & ((m.start_date - m.start_date_x).dt.days <= 365)]
    n = m.groupby(["tournament_id", "player_id", "tour"]).size().unstack(fill_value=0)
    base = base.join(n.reindex(columns=["liv", "eur"]).rename(columns=dict(liv="n_liv", eur="n_eur")), on=["tournament_id", "player_id"])
    base[["n_liv", "n_eur"]] = base[["n_liv", "n_eur"]].fillna(0)
    maj = base.tournament_name.str.contains(MAJ, regex=True)
    ok = base.year.between(2018, 2021)
    ch = base.year >= 2022
    grp = {"everyone": ch, "majors": ch & maj, "golfers with 3+ LIV events in the last year": ch & (base.n_liv >= 3),
           "golfers with 5+ DP World events in the last year": ch & (base.n_eur >= 5), "golfers with neither": ch & (base.n_liv == 0) & (base.n_eur == 0)}
    out = {}
    # starting level for golfers first seen on another tour, chosen on 2018-21
    best = None
    for mx in (-0.4, -1.0, -1.6, -2.2):
        s = score(r, R.walk(join(r, x[x.tour == "eur"]), R.Params(R.DEFAULT, mx=mx)))
        e = s.e.reindex(base.index)
        g = float((base.e - e)[ok].mean()); print("mx", mx, "gain 2018-21", round(g, 4), flush=True)
        if best is None or g > best[0]: best = (g, mx, s)
    mx = best[1]; out["mx"] = mx; out["fit_gain"] = best[0]
    out["fit_z"] = z(base.e[ok], best[2].e.reindex(base.index)[ok], base.reset_index().tournament_id[ok.values])
    runs = {"DP World": best[2], "LIV": score(r, R.walk(join(r, x[x.tour == "liv"]), R.Params(R.DEFAULT, mx=mx))),
            "LIV + DP World": score(r, R.walk(join(r, x), R.Params(R.DEFAULT, mx=mx)))}
    for nm, s in runs.items():
        s = s.reindex(base.index)
        for g, q in grp.items():
            b0 = base[q]; row = dict(n=int(q.sum()), before=float(b0.e.mean()), after=float(s.e[q].mean()),
                                     null=float((b0.sg ** 2).mean()), z=z(b0.e, s.e[q], b0.reset_index().tournament_id),
                                     bias_before=float((b0.sg - b0.p).mean()), bias_after=float((s.sg - s.p)[q].mean()))
            out.setdefault(nm, {})[g] = row
    for nm in runs:
        print(nm); print(pd.DataFrame(out[nm]).T.round(4).to_string())
    b = base[ch]; s = runs["LIV + DP World"].reindex(base.index)[ch]
    out["by_year"] = {int(y): float((b.e - s.e)[b.year == y].mean()) for y in range(2022, 2027)}; print(out["by_year"])
    json.dump(out, open(DATA / "tours.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
