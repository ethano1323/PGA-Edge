"""Test every factor against the rules in RULES.md. Output: data/factors.json"""
import json
import numpy as np
import pandas as pd
import ratings as R
from common import DATA

FIT, CHK = (2014, 2019), (2020, 2026)
CATN = {"sg_ott": "Off the tee", "sg_app": "Approach", "sg_arg": "Around the green", "sg_putt": "Putting"}


def ols(X, y, cl):
    """OLS with event-clustered standard errors."""
    XtX = np.linalg.pinv(X.T @ X)
    b = XtX @ (X.T @ y)
    u = (y - X @ b)[:, None] * X
    c = pd.factorize(cl)[0]
    S = np.zeros((c.max() + 1, X.shape[1]))
    np.add.at(S, c, u)
    V = XtX @ (S.T @ S) @ XtX
    return b, np.sqrt(np.diag(V))


def test(d, base, new, y="sg"):
    """Add `new` columns to `base`. Returns one dict per new column plus the joint error change."""
    cols = base + new
    A = R.center(d, cols).fillna(0).values
    Y = d[y].values
    fit, chk = d.year.between(*FIT).values, d.year.between(*CHK).values
    ev = d.tournament_id.values
    b1, s1 = ols(A[fit], Y[fit], ev[fit])
    b2, s2 = ols(A[chk], Y[chk], ev[chk])
    k = len(base)
    b0, _ = ols(A[fit][:, :k], Y[fit], ev[fit])
    e0 = (Y[chk] - A[chk][:, :k] @ b0) ** 2
    e1 = (Y[chk] - A[chk] @ b1) ** 2
    dmse = e0.mean() - e1.mean()
    pe = pd.Series(e0 - e1).groupby(ev[chk]).sum()
    zerr = pe.sum() / np.sqrt((pe ** 2).sum())
    out = []
    for j, c in enumerate(new):
        i = k + j
        z1, z2 = b1[i] / s1[i], b2[i] / s2[i]
        same = np.sign(b1[i]) == np.sign(b2[i])
        v = "FAIL"
        if same and min(abs(z1), abs(z2)) >= 2 and dmse > 0:
            v = "PASS"
        elif same and max(abs(z1), abs(z2)) >= 2 and dmse >= 0:
            v = "WATCH"
        out.append(dict(factor=c, fit=b1[i], z_fit=z1, check=b2[i], z_check=z2, dmse=dmse, z_err=zerr,
                        sd=float(A[chk][:, i].std()), verdict=v))
    return out


def show(title, rows):
    print("\n" + title)
    print(pd.DataFrame(rows).round(4).to_string(index=False))


def prepare():
    r = R.load()
    f = pd.read_parquet(DATA / "features.parquet")
    for c in f.columns:
        if c.startswith(("form", "L_", "F_", "ch", "fit", "last", "ev5w")):
            f[c] = f[c].fillna(0)
    f["long_off"] = (f.days_off.fillna(400) > 42).astype(float)
    f["two_plus_weeks"] = (f.ev5w >= 4).astype(float)
    f["rookie"] = (f.n_all < 60).astype(float)
    ym = f.yards.mean()
    f["dist_x_len"] = f.L_drive / 8 * (f.yards.fillna(ym) - ym) / 200
    keep = [c for c in f.columns if c not in ("year", "tournament_name", "player_name", "start_date", "course_id", "yards", "par")]
    d = r[r.year >= 2014].merge(f[keep], on=["tournament_id", "player_id"])
    d["am"] = 0.0
    m = d.tee_time.notna()
    med = d[m].groupby(["tournament_id", "round"]).tee_time.transform("median")
    d.loc[m, "am"] = (d.tee_time[m] <= med).astype(float)
    return r, f, d


def main():
    r, f, d = prepare()
    pre = d[d["round"] <= 2]
    res = {}
    base = ["rating", "thin"]
    A = R.center(pre, base).values
    for nm, p in (("fit", FIT), ("check", CHK)):
        m = pre.year.between(*p).values
        b, _ = ols(A[pre.year.between(*FIT).values], pre.sg[pre.year.between(*FIT)].values, pre.tournament_id[pre.year.between(*FIT)].values)
        e = np.mean((pre.sg.values[m] - A[m] @ b) ** 2)
        res["base_" + nm] = dict(n=int(m.sum()), events=int(pre[m].tournament_id.nunique()), mse=e, null=float(np.mean(pre.sg.values[m] ** 2)))
    print(res)
    # 1. form windows: best window chosen on fit
    form = [test(pre, base, [f"form{h}"])[0] for h in (6, 12, 24, 48)]
    show("FORM (each alone, over long-run skill)", form); res["form"] = form
    # 2. categories
    cl = [test(pre, base, ["L_" + c])[0] for c in CATN]; show("LONG-RUN CATEGORY, over total", cl); res["cat_long"] = cl
    ca = test(pre, base, ["L_sg_ott", "L_sg_app", "L_sg_arg"]); show("LONG-RUN CATEGORY, joint (vs putting)", ca); res["cat_long_joint"] = ca
    cf = [test(pre, base, ["F_" + c])[0] for c in CATN]; show("RECENT CATEGORY, over total", cf); res["cat_recent"] = cf
    # category value on its own terms (no total rating): how much a stroke of each skill carries forward
    cv = test(pre, ["thin"], ["L_" + c for c in CATN] ); show("CATEGORY ALONE (no total)", cv); res["cat_alone"] = cv
    # 3. everything else
    others = ["L_drive", "ch", "fit", "dist_x_len", "long_off", "last_week", "two_plus_weeks", "last_res", "last_mc", "rookie", "am"]
    ot = [test(pre, base, [c])[0] for c in others]; show("OTHER, each over long-run skill", ot); res["other"] = ot
    # course history only where there is some
    p8 = pre[pre.ch_n >= 8]
    x = test(p8, base, ["ch"]); show("COURSE HISTORY, golfers with 8+ rounds at the course", x); res["ch8"] = x
    # 4. inside the event
    rr = r[r.year >= 2014].copy()
    g = d.copy(); C = R.center(g, ["rating"]).rating.values
    g["res"] = g.sg - C
    Lc = R.center(g, ["L_" + c for c in CATN])
    for c in CATN:
        g["r_" + c] = g[c] - Lc["L_" + c]
    g = g.sort_values(["tournament_id", "player_id", "round"])
    k = g.groupby(["tournament_id", "player_id"])
    for c in ["res"] + ["r_" + c for c in CATN]:
        g["p_" + c] = k[c].transform(lambda s: s.shift().expanding().mean())
    nxt = g[g["round"] >= 2].dropna(subset=["p_res"])
    ie = test(nxt, base, ["p_res"]); show("IN-EVENT: avg over/under-performance so far -> next round", ie)
    has = nxt.dropna(subset=["p_r_" + c for c in CATN])
    ic = test(has, base, ["p_r_" + c for c in CATN]); show("IN-EVENT by category (joint)", ic)
    res["inevent"] = ie; res["inevent_cat"] = ic
    json.dump(res, open(DATA / "factors.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
