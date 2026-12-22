"""Stage 2: factors compete in one model. Forward selection on the FIT period, confirmation on the CHECK period.
Output: data/model.json"""
import json
import numpy as np
import pandas as pd
import ratings as R
from common import DATA
from factors import FIT, CHK, CATN, ols, test, prepare, show

BASE = ["rating", "thin"]
POOL = ["form6", "form12", "form24", "form48", "L_sg_ott", "L_sg_app", "L_sg_arg", "L_sg_putt", "F_sg_ott", "F_sg_app",
        "F_sg_arg", "F_sg_putt", "L_drive", "ch", "fit", "dist_x_len", "long_off", "last_week", "two_plus_weeks",
        "last_res", "last_mc", "rookie"]


def forward(d, base, pool, zmin=2.6):
    """Add the factor with the biggest |z| on the fit period until none reaches zmin.
    2.6 rather than 2 because 22 factors are being searched."""
    m = d[d.year.between(*FIT)]
    sel = list(base)
    pool = list(pool)
    A = R.center(m, base + pool).fillna(0)
    y, ev = m.sg.values, m.tournament_id.values
    path = []
    while pool:
        best = max(((abs(b[-1] / s[-1]), c, b[-1]) for c in pool
                    for b, s in [ols(A[sel + [c]].values, y, ev)]), key=lambda t: t[0])
        if best[0] < zmin:
            break
        sel.append(best[1]); pool.remove(best[1]); path.append((best[1], round(best[0], 2)))
        # drop anything that stopped mattering
        b, s = ols(A[sel].values, y, ev)
        for c, z in zip(sel[len(base):], np.abs(b / s)[len(base):]):
            if z < 2:
                sel.remove(c); path.append(("-" + c, round(z, 2)))
    return sel[len(base):], path


def main():
    r, f, d = prepare()
    pre = d[d["round"] <= 2]
    sel, path = forward(pre, BASE, POOL)
    print("picked on fit:", path)
    # confirmation: each picked factor on top of all the others
    conf = []
    for c in sel:
        conf += test(pre, BASE + [x for x in sel if x != c], [c])
    show("PICKED FACTORS, each on top of all the others", conf)
    final = [c["factor"] for c in conf if c["verdict"] == "PASS"]
    print("final:", final)
    left = [test(pre, BASE + final, [c])[0] for c in POOL if c not in final]
    show("LEFT OUT, each on top of the final model", left)
    m = pre.year.between(*FIT).values
    c = pre.year.between(*CHK).values
    out = dict(path=path, confirm=conf, left_out=left, final=final)
    err = {}
    for nm, cols in (("base", BASE), ("final", BASE + final)):
        A = R.center(pre, cols).fillna(0).values
        b, s = ols(A[m], pre.sg.values[m], pre.tournament_id.values[m])
        e = (pre.sg.values - A @ b) ** 2
        err[nm] = e
        out[nm] = dict(cols=cols, coef=b.tolist(), mse_fit=e[m].mean(), mse_check=e[c].mean())
        ball, sall = ols(A, pre.sg.values, pre.tournament_id.values)
        out[nm]["coef_all"] = ball.tolist()
    out["null_check"] = float((pre.sg.values[c] ** 2).mean())
    q = pd.DataFrame(dict(y=pre.year.values[c], e=(err["base"] - err["final"])[c])).groupby("y").e.mean()
    out["gain_by_year"] = {int(k): float(v) for k, v in q.items()}
    print({k: out[k] for k in ("base", "final", "null_check", "gain_by_year")})

    # predictions for the simulator (coefficients frozen from the fit period)
    f = f.copy()
    cols = BASE + final
    f[cols] = f[cols].fillna(0)
    cen = f[cols] - f.groupby("tournament_id")[cols].transform("mean")
    f["mu"] = cen.values @ np.array(out["final"]["coef"])
    cb = f[BASE] - f.groupby("tournament_id")[BASE].transform("mean")
    f["mu_base"] = cb.values @ np.array(out["base"]["coef"])
    f[["tournament_id", "tournament_name", "year", "start_date", "player_id", "player_name", "rating", "n_all", "mu", "mu_base"]].to_parquet(
        DATA / "pred.parquet", index=False)

    # variance: how much of a golfer's week carries across rounds, and do some golfers swing more than others?
    w = d.merge(f[["tournament_id", "player_id", "mu"]], on=["tournament_id", "player_id"])
    w["res"] = w.sg - R.center(w, ["mu"]).mu
    p = w[w["round"] <= 2].pivot_table(index=["year", "tournament_id", "player_id"], columns="round", values="res").dropna().reset_index()
    fm = p.year <= 2019
    out["week_var"] = float(np.cov(p[fm][1], p[fm][2])[0, 1]); out["round_var"] = float(w[(w["round"] <= 2) & (w.year <= 2019)].res.var())
    w = w.sort_values(["player_id", "start_date", "round"])
    w["sq"] = w.res ** 2
    g = w.groupby("player_id").sq
    w["pv"] = (g.cumsum() - w.sq + 100 * out["round_var"]) / (g.cumcount() + 100)
    w = w[w["round"] <= 2]
    # one value per golfer-event, taken before the event starts
    w1 = w.drop_duplicates(["tournament_id", "player_id"])[["tournament_id", "player_id", "pv"]]
    ww = w.drop(columns="pv").merge(w1, on=["tournament_id", "player_id"])
    out["volatility"] = []
    for nm, per in (("fit", FIT), ("check", CHK)):
        q = ww[ww.year.between(*per)]
        b, s = ols(np.column_stack([np.ones(len(q)), q.pv - out["round_var"]]), q.sq.values, q.tournament_id.values)
        out["volatility"].append(dict(period=nm, slope=b[1], z=b[1] / s[1]))
    print("week var", out["week_var"], "round var", out["round_var"], out["volatility"])
    w1.to_parquet(DATA / "vol.parquet", index=False)
    json.dump(out, open(DATA / "model.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
