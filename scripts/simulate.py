"""Turn ratings into probabilities for every market and check them on 2020-2026.
Coefficients are frozen from 2014-2019. Output: data/markets.json"""
import json
import numpy as np
import pandas as pd
from scipy.special import ndtr
import ratings as R
from common import DATA
from factors import FIT, CHK, CATN, ols, prepare

NS = 10000
M = json.load(open(DATA / "model.json"))
WV, RV = M["week_var"], M["round_var"]
rng = np.random.default_rng(7)


def cut_rule(name, year):
    if "Masters" in name: return 50
    if "U.S. Open" in name: return 60
    if "PGA Championship" in name or "Open Championship" in name or name == "The Open": return 70
    return 70 if year <= 2019 else 65


def places(score, n):
    """Share of a place in the top n for each golfer (dead heats split), score = lower is better, sims in rows."""
    s = np.sort(score, axis=1)
    k = min(n, score.shape[1])
    line = s[:, [k - 1]]
    below = (score < line).sum(1, keepdims=True)
    tied = (score == line).sum(1, keepdims=True)
    return np.where(score < line, 1.0, np.where(score == line, (k - below) / tied, 0.0))


def sim(mu, pv, cut):
    n = len(mu)
    wk = rng.standard_normal((NS, n), dtype=np.float32) * np.sqrt(WV)
    sd = np.sqrt(np.maximum(pv - WV, 3)).astype(np.float32)
    x = np.rint(-(mu.astype(np.float32) + wk)[:, None, :] + rng.standard_normal((NS, 4, n), dtype=np.float32) * sd)
    r12 = x[:, 0] + x[:, 1]
    tot = r12 + x[:, 2] + x[:, 3]
    made = np.ones_like(tot, bool)
    if cut and cut < n:
        made = r12 <= np.partition(r12, cut - 1, axis=1)[:, [cut - 1]]
        tot = np.where(made, tot, 900 + r12)
    return tot, made


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def slope(p, y, ev):
    """Calibration slope on the log-odds scale: 1 = right, below 1 = overconfident."""
    p = np.clip(p, 1e-4, 1 - 1e-4)
    X = np.column_stack([np.ones(len(p)), np.log(p / (1 - p))])
    b = np.array([0.0, 1.0])
    for _ in range(30):
        q = 1 / (1 + np.exp(-X @ b))
        b += np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X, X.T @ (y - q))
    return float(b[1])


def zdiff(a, b, ev):
    d = pd.Series(np.asarray(a) - np.asarray(b)).groupby(np.asarray(ev)).sum()
    return float(d.sum() / np.sqrt((d ** 2).sum()))


def main():
    r, f, d = prepare()
    pred = pd.read_parquet(DATA / "pred.parquet").merge(pd.read_parquet(DATA / "vol.parquet"), on=["tournament_id", "player_id"], how="left")
    pred["pv"] = pred.pv.fillna(RV)
    rr = r[r.year >= CHK[0]]
    W = rr.pivot_table(index=["tournament_id", "player_id"], columns="round", values="score")
    rel = rr.assign(v=-rr.sg).pivot_table(index=["tournament_id", "player_id"], columns="round", values="v")
    pos = rr.groupby(["tournament_id", "player_id"]).pos.first()
    fin, mat = [], []
    nev = 0
    for tid, g in pred[pred.year >= CHK[0]].groupby("tournament_id"):
        g = g.set_index("player_id")
        w = W.loc[tid].reindex(columns=[1, 2, 3, 4]).reindex(g.index)
        rl = rel.loc[tid].reindex(columns=[1, 2, 3, 4]).reindex(g.index)
        ok = w[1].notna()
        g, w, rl = g[ok], w[ok], rl[ok]
        n1, n3, n4 = len(w), w[3].notna().sum(), w[4].notna().sum()
        if n1 < 25 or n4 < 0.7 * n3 or "TOUR Championship" in g.tournament_name.iloc[0]:
            continue
        nev += 1
        cut = cut_rule(g.tournament_name.iloc[0], g.year.iloc[0]) if n3 < 0.9 * n1 else None
        done = w.notna().all(axis=1)
        tot = np.where(done, w.sum(axis=1), 9999 - 0 * w[1]).astype(float)
        act = {n: np.where(done, places(tot[None], n)[0], 0) for n in (5, 10, 20)}
        win = (pos.loc[tid].reindex(g.index).astype(float).values == 1).astype(float)
        out = {"tournament_id": tid, "year": g.year.values, "player": g.player_name.values, "win": win, "cut": w[3].notna().values.astype(float),
               "has_cut": cut is not None, "t5": act[5], "t10": act[10], "t20": act[20]}
        sims = {}
        for nm in ("mu", "mu_base"):
            t, made = sim(g[nm].values, g.pv.values if nm == "mu" else np.full(n1, RV), cut)
            sims[nm] = t
            out["p_win_" + nm] = places(t, 1).mean(0)
            for n in (5, 10, 20):
                out[f"p_t{n}_{nm}"] = places(t, n).mean(0)
            out["p_cut_" + nm] = made.mean(0)
        fin.append(pd.DataFrame(out))
        # tournament matchups: each golfer against his nearest neighbours by long-run skill, which is how books pair them
        o = np.argsort(-g.mu_base.values)
        # tournament score with the usual book rule: making the cut beats missing it
        s36 = rl[[1, 2]].sum(axis=1, min_count=2).values
        s72 = rl.sum(axis=1, min_count=4).values
        lev = np.where(done, w.sum(axis=1), np.where(w[2].notna(), 900 + w[[1, 2]].sum(axis=1), np.nan))
        for gap in (1, 2, 3):
            i, j = o[:-gap], o[gap:]
            v = ~np.isnan(lev[i]) & ~np.isnan(lev[j]) & (lev[i] != lev[j]) & (w[3].notna().values[i] == done.values[i]) & (w[3].notna().values[j] == done.values[j])
            q = {"tournament_id": tid, "year": g.year.iloc[0], "y": (lev[i] < lev[j])[v].astype(float)}
            for nm, t in sims.items():
                a, b = (t[:, i] < t[:, j]).mean(0), (t[:, i] > t[:, j]).mean(0)
                q["p_" + nm] = (a / (a + b))[v]
            mat.append(pd.DataFrame(q))
    fin = pd.concat(fin); mat = pd.concat(mat)
    res = dict(events=nev, finish=[], calib={})
    print("events simulated", nev)
    for k, nm in (("win", "Winner"), ("t5", "Top 5"), ("t10", "Top 10"), ("t20", "Top 20"), ("cut", "Make cut")):
        z = fin[fin.has_cut] if k == "cut" else fin
        y = z[k].values
        p, b = z[f"p_{k}_mu"].values, z[f"p_{k}_mu_base"].values
        row = dict(market=nm, n=len(z), hit=y.mean(), ll_model=ll(p, y).mean(), ll_base=ll(b, y).mean(),
                   ll_none=ll(np.full(len(y), y.mean()), y).mean(), z=zdiff(ll(b, y), ll(p, y), z.tournament_id), slope=slope(p, y, None))
        res["finish"].append(row)
        q = pd.qcut(p, 10, duplicates="drop")
        c = pd.DataFrame(dict(p=p, y=y)).groupby(q, observed=True).agg(p=("p", "mean"), y=("y", "mean"), n=("y", "size"))
        res["calib"][nm] = c.round(4).values.tolist()
    print(pd.DataFrame(res["finish"]).round(4).to_string(index=False))
    for k in ("Winner", "Top 20", "Make cut"):
        print(k, [(round(a * 100, 1), round(b * 100, 1)) for a, b, _ in res["calib"][k]])

    y, p, b = mat.y.values, mat.p_mu.values, mat.p_mu_base.values
    def pairs(y, p, b, ev, name):
        pk = np.abs(p - .5)
        rows = [dict(market=name, bucket="all", n=len(y), pick_wins=np.mean((p > .5) == (y == 1)), said=np.maximum(p, 1 - p).mean(),
                     base_wins=np.mean((b > .5) == (y == 1)), z=zdiff(ll(b, y), ll(p, y), ev), slope=slope(np.r_[p, 1 - p], np.r_[y, 1 - y], None))]
        for lo, hi in ((0, .03), (.03, .06), (.06, .1), (.1, .15), (.15, .5)):
            m = (pk >= lo) & (pk < hi)
            if m.sum() > 100:
                rows.append(dict(market=name, bucket=f"{50+lo*100:.0f}-{50+hi*100:.0f}%", n=int(m.sum()), pick_wins=np.mean((p > .5)[m] == (y[m] == 1)), said=np.maximum(p, 1 - p)[m].mean()))
        return rows
    res["matchups"] = pairs(y, p, b, mat.tournament_id, "Tournament matchup")

    # ---- round bets: real pairings, prices made just before each round ----
    d = d.merge(pred[["tournament_id", "player_id", "mu", "mu_base", "pv"]], on=["tournament_id", "player_id"])
    d["m"] = R.center(d, ["mu"]).mu; d["mb"] = R.center(d, ["mu_base"]).mu_base
    d["res"] = d.sg - d.m
    L = R.center(d, ["L_" + c for c in CATN])
    for c in CATN:
        d["r_" + c] = d[c] - L["L_" + c]
    d = d.sort_values(["tournament_id", "player_id", "round"])
    k = d.groupby(["tournament_id", "player_id"])
    pc = []
    for c in ["res"] + ["r_" + c for c in CATN]:
        d["p_" + c] = k[c].transform(lambda s: s.shift().expanding().mean()); pc.append("p_" + c)
    d["nocat"] = d[pc[1]].isna().astype(float)
    d["p_only"] = np.where(d.nocat == 1, d.p_res, 0)
    use = [c for c in pc[1:]] + ["p_only"]
    d[use] = d[use].fillna(0)
    d["am12"] = np.where(d["round"] <= 2, d.am, 0)
    A = R.center(d, use + ["am12"]).values
    m = d.year.between(*FIT).values
    b_in, s_in = ols(A[m], (d.sg - d.m).values[m], d.tournament_id.values[m])
    res["round_coef"] = dict(zip(use + ["am12"], zip(b_in.tolist(), (b_in / s_in).tolist())))
    print("round model", res["round_coef"])
    d["now"] = d.m + A @ b_in
    c = d[(d.year >= CHK[0]) & d.group.notna()]
    sdr = np.sqrt(RV)
    P2, P3 = [], []
    for (tid, rd, gr), g in c.groupby(["tournament_id", "round", "group"]):
        if len(g) not in (2, 3) or g.course_id.nunique() > 1:
            continue
        s, now, mb, pv = g.score.values, g.now.values, g.mb.values, g.pv.fillna(RV).values
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if s[i] == s[j]:
                    P2.append((tid, rd, np.nan, 0, 0)); continue
                P2.append((tid, rd, float(s[i] < s[j]), ndtr((now[i] - now[j]) / np.sqrt(pv[i] + pv[j])), ndtr((mb[i] - mb[j]) / (sdr * 2 ** .5))))
        if len(g) == 3:
            P3.append((tid, rd, s, now, pv, mb))
    P2 = pd.DataFrame(P2, columns=["ev", "rd", "y", "p", "b"])
    res["round_tie"] = float(P2.y.isna().mean())
    P2 = P2.dropna()
    res["round2"] = pairs(P2.y.values, P2.p.values, P2.b.values, P2.ev, "Round matchup (tie = void)")
    for nm, q in (("Rounds 1-2", P2[P2.rd <= 2]), ("Rounds 3-4", P2[P2.rd > 2])):
        res["round2"] += pairs(q.y.values, q.p.values, q.b.values, q.ev, nm)[:1]
    e = rng.standard_normal((4000, 3))
    rows = []
    for tid, rd, s, now, pv, mb in P3:
        won = s == s.min()
        a = won / won.sum()
        def pr(mu, v):
            x = np.rint(-mu + e * np.sqrt(v)); w = x == x.min(1, keepdims=True); return (w / w.sum(1, keepdims=True)).mean(0)
        p1, p0 = pr(now, pv), pr(mb, np.full(3, RV))
        rows += [(tid, a[i], p1[i], p0[i]) for i in range(3)]
    q = pd.DataFrame(rows, columns=["ev", "y", "p", "b"])
    res["three"] = dict(n=len(P3), z=zdiff(ll(q.b.values, q.y.values), ll(q.p.values, q.y.values), q.ev), slope=slope(q.p.values, q.y.values, None),
                        fav_said=float(q.groupby(np.arange(len(q)) // 3).apply(lambda g: g.p.max(), include_groups=False).mean()),
                        fav_hit=float(q.groupby(np.arange(len(q)) // 3).apply(lambda g: g.y[g.p.idxmax()], include_groups=False).mean()))
    print(pd.DataFrame(res["matchups"] + res["round2"]).round(4).to_string(index=False)); print("3-ball", res["three"], "round ties", res["round_tie"])
    json.dump(res, open(DATA / "markets.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
