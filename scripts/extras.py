"""Weather, injury and grass tests on top of the nine-factor model. Output: data/extras.json"""
import json
import numpy as np
import pandas as pd
import ratings as R
from common import DATA, RAW, SHOT_SEASONS, SEASONS
from factors import CATN, ols, prepare, show
from build_rounds import read

M = json.load(open(DATA / "model.json"))["final"]


def test(d, base, new, fit, chk, y="y"):
    cols = base + new
    A = R.center(d, cols).fillna(0).values if cols else None
    Y = d[y].values; ev = d.tournament_id.values
    f, c = d.year.between(*fit).values, d.year.between(*chk).values
    b1, s1 = ols(A[f], Y[f], ev[f]); b2, s2 = ols(A[c], Y[c], ev[c]); k = len(base)
    e0 = (Y[c] - (A[c][:, :k] @ ols(A[f][:, :k], Y[f], ev[f])[0] if k else 0)) ** 2
    e1 = (Y[c] - A[c] @ b1) ** 2
    out = []
    for j, n in enumerate(new):
        i = k + j; z1, z2 = b1[i] / s1[i], b2[i] / s2[i]
        same = np.sign(z1) == np.sign(z2); dm = e0.mean() - e1.mean()
        v = "PASS" if same and min(abs(z1), abs(z2)) >= 2 and dm > 0 else "WATCH" if same and max(abs(z1), abs(z2)) >= 2 and dm >= 0 else "FAIL"
        out.append(dict(factor=n, fit=b1[i], z_fit=z1, check=b2[i], z_check=z2, dmse=dm, sd=float(A[c][:, i].std()),
                        nonzero=float((np.abs(d[n].values[c]) > 1e-9).mean()), n_check=int(c.sum()), verdict=v))
    return out


def running(d, key, val, w=None, k=30):
    """Shrunk average of val (weight w) over the golfer's rounds in EARLIER events, by key."""
    d = d.copy(); d["_w"] = 1.0 if w is None else d[w]
    d["_v"] = d[val] * d["_w"]; m = d[val].isna(); d.loc[m, ["_v", "_w"]] = 0
    e = d.groupby(key + ["start_date", "tournament_id"], as_index=False)[["_v", "_w"]].sum().sort_values("start_date")
    g = e.groupby(key)
    e["sv"], e["sw"] = g._v.cumsum() - e._v, g._w.cumsum() - e._w
    e["out"] = e.sv / (e.sw + k)
    return d.merge(e[key + ["tournament_id", "out", "sw"]], on=key + ["tournament_id"], how="left")[["out", "sw"]].values.T


def withdrawals():
    """Golfer-events that ended early: a part-finished round, a tee time never played, or round 1 only."""
    out = []
    for y in SEASONS:
        h = read(f"holes_{y}"); h = h[h["round"] <= 4]
        g = h.groupby(["tournament_id", "player_id", "round"], observed=True).hole.nunique().unstack()
        g = g.reindex(columns=[1, 2, 3, 4])
        ev = g.groupby(level=0).agg(lambda s: (s == 18).mean())
        n = g.join(ev, rsuffix="_e")
        part = ((g > 0) & (g < 18)).any(axis=1)
        no2 = g[1].eq(18) & g[2].isna() & (n["2_e"] > .8)
        no4 = g[3].eq(18) & g[4].isna() & (n["4_e"] > .9 * n["3_e"])
        # a round is "partial for everyone" when weather stopped play: ignore those events
        bad = part.groupby(level=0).transform("mean") > .15
        w = ((part | no2 | no4) & ~bad).rename("wd").reset_index()
        out.append(w)
    w = pd.concat(out); w["tournament_id"] = w.tournament_id.astype(str); w["player_id"] = w.player_id.astype(str)
    return w


def main():
    r, f, d = prepare()
    cols = M["cols"]
    d["pred"] = R.center(d, cols).fillna(0).values @ np.array(M["coef"])
    d["y"] = d.sg - d.pred          # what the nine-factor model missed
    pre = d[d["round"] <= 2]
    A, B = (2014, 2019), (2020, 2026)
    res = {}
    # ---------- WEATHER ----------
    h = pd.read_csv(RAW / "weather_history.csv", dtype={"course_id": str})
    h["t"] = pd.to_datetime(h.time_utc, utc=True)
    h = h.drop_duplicates(["course_id", "t"]).sort_values(["course_id", "t"])
    for c in ("wind_mph", "gust_mph", "precip_mm", "temp_c"):
        h[c + "5"] = h.groupby("course_id")[c].transform(lambda s: s[::-1].rolling(5, min_periods=4).mean()[::-1])
    x = d[(d.year >= 2022) & d.tee_time.notna()].copy()
    x["t"] = pd.to_datetime(x.tee_time, utc=True).dt.floor("h").astype(h.t.dtype)
    x = x.merge(h[["course_id", "t", "wind_mph5", "gust_mph5", "precip_mm5", "temp_c5"]], on=["course_id", "t"], how="inner")
    x = x.dropna(subset=["wind_mph5"])
    g = x.groupby(["tournament_id", "round", "course_id"])
    x["wmean"] = g.wind_mph5.transform("mean"); x["am12"] = np.where(x["round"] <= 2, x.am, 0)
    res["weather_cov"] = {int(k): int(v) for k, v in x.groupby("year").size().items()}
    print("weather rounds", res["weather_cov"], "mean wind", x.wind_mph5.mean(), "sd within round", (x.wind_mph5 - x.wmean).std())
    Wf, Wc = (2022, 2023), (2024, 2026)
    x["wind"] = x.wind_mph5 / 10; x["gust"] = x.gust_mph5 / 10; x["rain"] = x.precip_mm5
    x["rough_wx"] = np.maximum(x.wind_mph5 - 12, 0) / 10
    x12 = x[x["round"] <= 2]
    t = test(x12, [], ["am12"], Wf, Wc) + sum((test(x12, ["am12"], [c], Wf, Wc) for c in ("wind", "gust", "rain")), [])
    show("WEATHER 1: per 10 mph more wind than the field (mm/h for rain), beyond early tee time", t); res["w1"] = t
    # how big is the draw?
    q = x12.copy(); q["half"] = q.am12
    draw = q.groupby(["tournament_id", "half"]).agg(w=("wind", "mean"), y=("y", "mean")).unstack()
    gap = ((draw.w[1] - draw.w[0]) * 10).abs()
    res["am_pm_gap"] = dict(median=float(gap.median()), p90=float(gap.quantile(.9)))
    per = q.groupby(["tournament_id", "round", "half"]).wind.mean().unstack(); pg = (per[1] - per[0]).abs() * 10
    res["round_gap"] = dict(median=float(pg.median()), p75=float(pg.quantile(.75)), p90=float(pg.quantile(.9)))
    # both rounds together: does one half of the draw get the better of the two days?
    p = q.pivot_table(index=["tournament_id", "player_id"], columns="round", values="wind").dropna()
    tot = p.sum(axis=1); tot = tot - tot.groupby(level=0).transform("mean")
    s = tot.groupby(level=0).std() * 10
    res["draw_sd"] = dict(median=float(s.median()), p90=float(s.quantile(.9)))
    print(res["round_gap"], res["draw_sd"])
    # W2 personal wind record
    x["wdev"] = (x.wind_mph5 - 9) / 10
    x["num"], x["den"] = x.y * x.wdev, x.wdev ** 2
    e = x.groupby(["player_id", "start_date", "tournament_id"], as_index=False)[["num", "den"]].sum().sort_values("start_date")
    gg = e.groupby("player_id"); e["sl"] = (gg.num.cumsum() - e.num) / (gg.den.cumsum() - e.den + 10)
    x = x.merge(e[["player_id", "tournament_id", "sl"]], on=["player_id", "tournament_id"], how="left")
    x["wind_record"] = x.sl.fillna(0) * x.wdev
    t = test(x, ["am12", "wind"], ["wind_record"], Wf, Wc)
    # W3
    x["skill_x_wind"] = x.rating * x.wdev
    for c in ("L_drive", "L_sg_ott", "L_sg_app", "L_sg_putt"):
        x[c + "_x_wind"] = x[c] / R.SC[R.EXTRA.index(c[2:])] * x.wdev
    x["drive_x_rain"] = x.L_drive / 8 * np.minimum(x.rain, 2)
    for c in ["skill_x_wind", "L_drive_x_wind", "L_sg_ott_x_wind", "L_sg_app_x_wind", "L_sg_putt_x_wind", "drive_x_rain"]:
        t += test(x, ["am12", "wind"], [c], Wf, Wc)
    show("WEATHER 2-3", t); res["w23"] = t
    # W4 hard days
    d["over"] = d.score - d.par
    dm = d.groupby(["tournament_id", "round", d.course_id.fillna("x")]).over.transform("mean")
    d["hard"] = (dm - dm.groupby(d.tournament_id).transform("mean")).clip(-4, 4)
    d["num"], d["den"] = d.y * d.hard, d.hard ** 2
    e = d.groupby(["player_id", "start_date", "tournament_id"], as_index=False)[["num", "den"]].sum().sort_values("start_date")
    gg = e.groupby("player_id"); e["sl"] = (gg.num.cumsum() - e.num) / (gg.den.cumsum() - e.den + 80)
    d = d.merge(e[["player_id", "tournament_id", "sl"]], on=["player_id", "tournament_id"], how="left")
    d["hard_record"] = d.sl.fillna(0) * d.hard
    t = test(d, [], ["hard_record"], A, B); show("WEATHER 4: record on hard days", t); res["w4"] = t

    # ---------- INJURY ----------
    w = withdrawals()
    ev = r.drop_duplicates("tournament_id")[["tournament_id", "start_date", "year"]]
    w = w.merge(ev, on="tournament_id").sort_values(["player_id", "start_date"])
    print("withdrawals per year", w[w.year >= 2014].groupby("year").wd.sum().to_dict())
    g = w.groupby("player_id")
    w["last_wd"] = g.wd.shift().fillna(False).astype(float)
    w["wd_date"] = w.start_date.where(w.wd); w["prev_wd"] = g.wd_date.transform(lambda s: s.shift().ffill())
    w["wd60"] = ((w.start_date - w.prev_wd).dt.days <= 60).astype(float)
    rate = w[w.year >= 2014].groupby("last_wd").wd.agg(["mean", "size"])
    res["wd_rate"] = dict(after_wd=float(rate["mean"][1]), otherwise=float(rate["mean"][0]), n=int(rate["size"][1])); print(res["wd_rate"])
    pre = d[d["round"] <= 2].merge(w[["tournament_id", "player_id", "last_wd", "wd60"]], on=["tournament_id", "player_id"], how="left")
    pre["off120"] = (pre.days_off.fillna(0) > 120).astype(float)
    t = sum((test(pre, [], [c], A, B) for c in ("last_wd", "wd60", "off120")), [])
    show("INJURY", t); res["injury"] = t

    # ---------- GRASS ----------
    gr = pd.read_csv(DATA / "course_grass.csv", dtype=str)
    d = d.merge(gr[["course_id", "grass"]], on="course_id", how="left")
    print("grass known for", round(d[d.year >= 2014].grass.notna().mean(), 3)); res["grass_cov"] = float(d.grass.notna().mean())
    res["grass_rounds"] = d.grass.value_counts().to_dict(); print(res["grass_rounds"])
    # prediction rows and history rows both come from 2014 on; course history is already in the model
    d["pres"] = d.sg_putt - R.center(d, ["L_sg_putt"]).L_sg_putt
    d["grass_putt"], d["n_grass"] = running(d, ["player_id", "grass"], "pres", k=40)
    d["grass_total"], _ = running(d, ["player_id", "grass"], "y", k=60)
    allp, _ = running(d, ["player_id"], "pres", k=40)
    d["grass_putt_rel"] = d.grass_putt - allp
    d.loc[d.grass.isna(), ["grass_putt", "grass_total", "grass_putt_rel"]] = 0
    p = d[d["round"] <= 2]
    t = sum((test(p, [], [c], A, B) for c in ("grass_putt", "grass_putt_rel", "grass_total")), [])
    show("GRASS (predicting total score)", t); res["grass"] = t
    q = p.dropna(subset=["pres"]); t = test(q, [], ["grass_putt_rel"], A, B, y="pres")
    show("GRASS (predicting putting itself)", t); res["grass_putting"] = t
    # persistence: a golfer's putting edge on a grass, odd vs even years
    z = d.dropna(subset=["pres", "grass"]).copy(); z["odd"] = z.year % 2
    pl = z.groupby(["player_id", "odd"]).pres.transform("mean"); z["rel"] = z.pres - pl
    u = z.groupby(["player_id", "grass", "odd"]).rel.agg(["mean", "size"]).unstack().dropna()
    u = u[(u["size"] >= 30).all(axis=1)]
    res["grass_repeat"] = dict(corr=float(np.corrcoef(u["mean"][0], u["mean"][1])[0, 1]), n=len(u)); print("odd/even year repeat", res["grass_repeat"])
    json.dump(res, open(DATA / "extras.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
