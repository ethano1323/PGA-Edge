"""Walk forward through every event. Before each event, compute each golfer's rating and every
candidate factor from EARLIER events only. Output: data/features.parquet (one row per golfer per event)."""
import sys
import numpy as np
import pandas as pd
from common import DATA

CATS = ["sg_ott", "sg_app", "sg_arg", "sg_putt"]
EXTRA = CATS + ["drive"]


class Params(dict):
    __getattr__ = dict.__getitem__


DEFAULT = Params(H=270, k=6, kf=1, m=-0.4, kc=40, kch=40, lam=400)


def load():
    r = pd.read_parquet(DATA / "rounds.parquet")
    r = r.sort_values(["start_date", "tournament_id", "player_id", "round"], kind="stable").reset_index(drop=True)
    return r


def walk(r, P=DEFAULT, light=False, last_year=2026):
    """Rows with ext=True (LIV, DP World) feed the ratings but are never scored or used for course factors."""
    if "ext" not in r:
        r = r.assign(ext=False)
    r = r[r.year <= last_year]
    r = r.reset_index(drop=True)
    ext = r.ext.values.astype(bool)
    days = (r.start_date - pd.Timestamp("2000-01-01")).dt.days.values.astype(float)
    pid, pidx = pd.factorize(r.player_id)
    rnd = r["round"].values
    sg = r.sg.values
    X = r[EXTRA].values
    course = pd.factorize(r.course_id)[0]          # -1 when unknown
    grp = r.groupby(["tournament_id", "round", r.course_id.fillna("x")], sort=False).ngroup().values
    ev = pd.factorize(r.tournament_id)[0]
    bounds = np.flatnonzero(np.r_[True, ev[1:] != ev[:-1], True])
    prior = {}         # golfers already on tour in the first season start at 0, later arrivals at P.m
    first_year = r.year.min()
    hist = {}          # player -> dict of growing arrays
    cres = {}          # (player, course) -> [sum residual, n]
    cfit = {}          # course -> [XtX, Xty]
    rows = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        idx = np.arange(a, b)
        t0 = days[a]
        ps = pid[idx]
        up = np.unique(ps)
        feat = {}
        for p in up:
            h = hist.get(p)
            if p not in prior:
                prior[p] = 0.0 if r.year.values[a] == first_year else (P.get("mx", P.m) if ext[a] else P.m)
            if h is None:
                feat[p] = dict(rating=prior[p], strength=prior[p], n=0.0, n_all=0, n_tot=0, thin=1.0)
                continue
            d = np.concatenate(h["d"]); y = np.concatenate(h["y"])
            w = 0.5 ** ((t0 - d) / P.H)
            W = w.sum()
            rt = (w @ y + P.k * prior[p]) / (W + P.k)
            # strength (light shrinkage) sets how hard the field is; rating (more shrinkage) makes the prediction
            f = dict(n_tot=len(y), rating=rt, strength=(w @ y + P.kf * prior[p]) / (W + P.kf), n=W, n_all=len(y), thin=10 / (10 + W))
            if not light:
                res = y - rt
                age = np.arange(len(y))[::-1]
                for hl in (6, 12, 24, 48):
                    q = 0.5 ** (age / hl) * (t0 - d < 270)
                    f[f"form{hl}"] = (q @ res) / (q.sum() + 0.5 * hl)
                q60 = (t0 - d < 60)
                f["r60"] = q60.sum()
                Z = np.concatenate(h["x"])
                ok = ~np.isnan(Z[:, 0])
                zz, ww, aa = Z[ok], w[ok], age[ok]
                if ok.any():
                    long = (ww[:, None] * np.nan_to_num(zz)).sum(0) / (ww.sum() + P.kc)
                    q = 0.5 ** (np.arange(ok.sum())[::-1] / 16) * ((t0 - d[ok]) < 270)
                    rec = (q[:, None] * (np.nan_to_num(zz) - long)).sum(0) / (q.sum() + 8)
                else:
                    long = rec = np.zeros(5)
                for j, c in enumerate(EXTRA):
                    f["L_" + c] = long[j]
                    f["F_" + c] = rec[j]
                f["days_off"] = t0 - d[-1]
                f["ev5w"] = len(np.unique(d[t0 - d <= 35]))
                f["last_week"] = float(t0 - d[-1] <= 8)
                le = d == d[-1]
                f["last_res"] = res[le].mean()
                f["last_mc"] = float(le.sum() <= 2)
            feat[p] = f
        rat = np.array([feat[p]["rating"] for p in ps])
        g = grp[idx]
        ug, gi = np.unique(g, return_inverse=True)
        st = np.array([feat[p]["strength"] for p in ps])
        fm = (np.bincount(gi, st) / np.bincount(gi))[gi]
        fr = (np.bincount(gi, rat) / np.bincount(gi))[gi]
        adj = sg[idx] + fm
        Lx = None
        if not light:
            Lm = np.array([[feat[p].get("L_" + c, 0.0) for c in EXTRA] for p in ps])
            fl = np.column_stack([np.bincount(gi, Lm[:, j]) / np.bincount(gi) for j in range(5)])[gi]
            Lx = Lm - fl
        # rows for scoring
        seen = {}
        for ii, i in enumerate(idx):
            p = ps[ii]
            if p in seen or ext[a]:
                continue
            seen[p] = 1
            c = course[i]
            f = dict(feat[p])
            f["row"] = i
            if not light:
                # course history: average residual at this course in earlier years
                s, n = cres.get((p, c), (0.0, 0)) if c >= 0 else (0.0, 0)
                f["ch"] = s / (n + P.kch); f["ch_n"] = n
                cf = cfit.get(c)
                f["fit"] = 0.0
                if cf is not None and c >= 0:
                    f["fit"] = float(Lx[ii] / SC @ np.linalg.solve(cf[0] + P.lam * np.eye(5), cf[1]))
                    f["fit_n"] = cf[2]
            rows.append(f)
        # ---- update after the event ----
        order = np.argsort(ps, kind="stable")
        sp = ps[order]
        cut = np.flatnonzero(np.r_[True, sp[1:] != sp[:-1], True])
        xadj = None
        if not light:
            xadj = X[idx] + fl
            resid = sg[idx] - (rat - fr)
        for s0, s1 in zip(cut[:-1], cut[1:]):
            o = order[s0:s1]
            p = sp[s0]
            h = hist.setdefault(p, dict(d=[], y=[], x=[], e=[]))
            h["d"].append(days[idx[o]]); h["y"].append(adj[o]); h["e"].append(ext[idx[o]])
            if not light:
                h["x"].append(xadj[o])
        if not light:
            for ii, i in enumerate(idx):
                c = course[i]
                if c < 0:
                    continue
                q = cres.setdefault((ps[ii], c), [0.0, 0]); q[0] += resid[ii]; q[1] += 1
            for c in np.unique(course[idx]):
                m = course[idx] == c
                if c < 0:
                    continue
                A = Lx[m] / SC
                q = cfit.setdefault(c, [np.zeros((5, 5)), np.zeros(5), 0])
                q[0] += A.T @ A; q[1] += A.T @ resid[m]; q[2] += 1
    f = pd.DataFrame(rows)
    info = r.loc[f.row, ["year", "tournament_id", "tournament_name", "player_id", "player_name", "start_date",
                         "course_id", "yards", "par"]].reset_index(drop=True)
    return pd.concat([info, f.drop(columns="row").reset_index(drop=True)], axis=1)


SC = np.array([0.35, 0.4, 0.2, 0.3, 8.0])  # typical spread of long-run skill, used only for scaling


def center(d, cols):
    g = [d.tournament_id, d["round"], d.course_id.fillna("x")]
    return d[cols] - d.groupby(g)[cols].transform("mean")


def tune(r):
    """Choose the rating settings on the FIT period only (rounds 1-2, 2014-2019)."""
    best = None
    y = r[(r.year.between(2014, 2019)) & (r["round"] <= 2)][["tournament_id", "player_id", "round", "course_id", "sg"]]
    for H in (270, 365, 540):
        for kf in (1, 3):
            for m in (-0.4, -1.0, -1.6):
                for k in (6, 12, 20):
                    f = walk(r, Params(DEFAULT, H=H, k=k, kf=kf, m=m), light=True, last_year=2019)
                    d = y.merge(f[["tournament_id", "player_id", "rating", "thin"]], on=["tournament_id", "player_id"])
                    A = center(d, ["rating", "thin"]).values
                    b = np.linalg.lstsq(A, d.sg.values, rcond=None)[0]
                    mse = np.mean((d.sg - A @ b) ** 2)
                    print(f"mse={mse:.4f} H={H} kf={kf} m={m} k={k} slope={b[0]:.3f} thin={b[1]:.3f}", flush=True)
                    if best is None or mse < best[0]:
                        best = (mse, dict(H=H, kf=kf, m=m, k=k))
    print("chosen", best)


if __name__ == "__main__":
    r = load()
    if "tune" in sys.argv:
        tune(r)
        sys.exit()
    f = walk(r)
    f.to_parquet(DATA / "features.parquet", index=False)
    print(f.shape)
