"""Turn hole and shot files into one row per golfer per round.

Output: data/rounds.parquet
  score, sg (strokes better than the same-course round average), course, tee time wave,
  sg_ott / sg_app / sg_arg / sg_putt (shot-level, field-adjusted, 2012 on), drive (yards vs field)
"""
import sys
import numpy as np
import pandas as pd
import pyreadr
from common import RAW, DATA, SEASONS, SHOT_SEASONS

SKIP = r"Zurich Classic|Q-School|QUALIFYING|Qualifying|Presidents Cup|Ryder|World Challenge|Shootout|Shark|Grant Thornton|Match Play|Team|Showdown|Skins|Barracuda|Reno-Tahoe|International$"
LIE = {"OTB": "tee", "OFW": "fairway", "OGR": "green", "OGS": "sand", "OST": "sand",
       "ORO": "rough", "OIR": "rough", "ONA": "rough", "OTO": "rough", "OTH": "rough"}


def read(name):
    p = RAW / f"{name}.rds"
    return pyreadr.read_r(str(p))[None] if p.exists() else None


def holes(seasons):
    out = []
    for y in seasons:
        h = read(f"holes_{y}")
        if h is None:
            sys.exit(f"STOPPED: holes_{y}.rds is missing. Run fetch.py again.")
        h = h[(h["round"] <= 4) | (h["round"] == 5)]
        g = h.groupby(["year", "tournament_id", "tournament_name", "player_id", "player_name", "round"],
                      as_index=False, observed=True).agg(n=("hole", "nunique"), score=("score", "sum"),
                                                         par=("par", "sum"), pos=("position", "first"))
        order = {t: i for i, t in enumerate(pd.unique(h.tournament_id))}
        g["file_order"] = g.tournament_id.map(order).astype(int)
        out.append(g[(g.n == 18) & (g["round"] <= 4)])
    r = pd.concat(out, ignore_index=True)
    r = r[~r.tournament_name.str.contains(SKIP, regex=True)]
    return r


def shot_sg(seasons):
    base = pd.read_csv(DATA / "sg_baseline.csv")
    curves = {k: (v.distance.values, v.expected.values) for k, v in base.groupby("lie")}
    keep = ["season", "tournament_id", "player_id", "round", "course_id", "hole", "par", "yardage",
            "hole_score", "stroke", "stroke_type", "from_code", "distance", "distance_remaining", "final_stroke"]
    out = []
    for y in seasons:
        s = read(f"shots_{y}")
        if s is None:
            sys.exit(f"STOPPED: shots_{y}.rds is missing. Run fetch.py again.")
        s = s[keep].copy()
        k = ["tournament_id", "player_id", "round", "hole"]
        s["pr"] = s.tournament_id + "|" + s.player_id.astype(str)
        s["hk"] = pd.factorize(s.pr + "|" + s["round"].astype(int).astype(str) + "|" + s.hole.astype(int).astype(str))[0]
        s = s.sort_values(["hk", "stroke"], kind="stable")
        s["final_stroke"] = s.final_stroke.fillna(False).astype(bool)
        s = s[s.groupby("hk").final_stroke.transform("any")]
        cnt = s.stroke_type.isin(["STROKE", "PENALTY"]).astype(int)
        s["used"] = cnt.groupby(s.hk).cumsum() - cnt
        s["prev"] = s.groupby("hk").distance_remaining.shift()
        s = s[s.stroke_type == "STROKE"].copy()
        first = ~s.hk.duplicated()
        s["start"] = np.where(first | s.prev.isna(), s.yardage, s.prev)
        s["lie"] = s.from_code.map(LIE).fillna("recovery")
        s["exp"] = np.nan
        for lie, (d, e) in curves.items():
            m = (s.lie == lie).values
            s.loc[m, "exp"] = np.interp(s.start.values[m].astype(float), d, e)
        g = s.groupby("hk")
        nxt_e = g.exp.shift(-1)
        nxt_u = g.used.shift(-1)
        last = ~s.hk.duplicated(keep="last")
        s["sg"] = s.exp - np.where(last, 0, nxt_e) - (np.where(last, s.hole_score, nxt_u) - s.used)
        s["cat"] = np.select([s.lie == "green", (s.lie == "tee") & (s.par >= 4), s.start <= 30],
                             ["sg_putt", "sg_ott", "sg_arg"], "sg_app")
        rk = ["season", "tournament_id", "player_id", "round", "course_id"]
        n = s.groupby(rk, observed=True).hole.nunique()
        p = s.pivot_table(index=rk, columns="cat", values="sg", aggfunc="sum", observed=True).fillna(0)
        dr = s[(s.cat == "sg_ott") & (s.distance > 150)]
        p["drive"] = dr.groupby(rk, observed=True).distance.mean()
        p = p[n.reindex(p.index) == 18].reset_index()
        out.append(p)
        print(y, len(p), flush=True)
    d = pd.concat(out, ignore_index=True)
    f = ["tournament_id", "round", "course_id"]
    for c in ["sg_ott", "sg_app", "sg_arg", "sg_putt", "drive"]:
        d[c] = d[c] - d.groupby(f, observed=True)[c].transform("mean")
    return d.drop(columns="season")


def tees(seasons):
    t = pd.concat([read(f"tee_times_{y}") for y in seasons], ignore_index=True)
    t["tee_time"] = pd.to_datetime(t.tee_time, utc=True)
    return t[["tournament_id", "round", "player_id", "tee_time", "start_tee", "course_id", "group"]].drop_duplicates(
        ["tournament_id", "round", "player_id"])


# events the ID table has no date for
FIX = {"1005": "2012-04-05", "1013": "2012-06-14", "1017": "2012-07-19", "1018": "2012-08-09", "1058": "2012-01-19",
       "1192": "2013-04-11", "1200": "2013-06-13", "1204": "2013-07-18", "1206": "2013-08-08"}


def add_dates(r):
    """Seasons before 2012 have no dates: space events through the year in file order.
    They are only used to warm up the ratings."""
    e = r.groupby(["year", "tournament_id"], as_index=False).agg(d=("start_date", "first"), o=("file_order", "first"))
    e["d"] = e.d.fillna(pd.to_datetime(e.tournament_id.map(FIX)))
    out = []
    for y, g in e.groupby("year"):
        g = g.sort_values("o").reset_index(drop=True)
        guess = pd.Timestamp(f"{y}-01-05") + pd.to_timedelta((np.arange(len(g)) + 0.5) / len(g) * 330, unit="D")
        g["date_known"] = g.d.notna()
        g["start_date"] = g.d.fillna(pd.Series(guess))
        out.append(g[["tournament_id", "start_date", "date_known"]])
    return r.drop(columns="start_date").merge(pd.concat(out), on="tournament_id")


def make(seasons=SEASONS, shot_seasons=SHOT_SEASONS):
    r = holes(seasons)
    ev, pl = read("event_ids"), read("player_ids")
    for d, c in ((ev, "espn_tournament_id"), (pl, "espn_player_id")):
        d[c] = d[c].astype(str)
    r["tournament_id"] = r.tournament_id.astype(str)
    r["player_id"] = r.player_id.astype(str)
    r["round"] = r["round"].astype(int)
    r = r.merge(ev[["espn_tournament_id", "pga_tournament_id", "start_date"]].drop_duplicates("espn_tournament_id"),
                left_on="tournament_id", right_on="espn_tournament_id", how="left")
    r = r.merge(pl[["espn_player_id", "pga_player_id"]].drop_duplicates("espn_player_id"),
                left_on="player_id", right_on="espn_player_id", how="left")
    r["pga_player_id"] = r.pga_player_id.astype(str)
    t = tees(shot_seasons)
    t["player_id"] = t.player_id.astype(str)
    t["round"] = t["round"].astype(int)
    r = r.merge(t.rename(columns={"tournament_id": "pga_tournament_id", "player_id": "pga_player_id"}),
                on=["pga_tournament_id", "pga_player_id", "round"], how="left")
    s = shot_sg(shot_seasons)
    s["player_id"] = s.player_id.astype(str)
    s["round"] = s["round"].astype(int)
    s = s.rename(columns={"tournament_id": "pga_tournament_id", "player_id": "pga_player_id",
                          "course_id": "shot_course"}).drop_duplicates(["pga_tournament_id", "pga_player_id", "round"])
    r = r.merge(s, on=["pga_tournament_id", "pga_player_id", "round"], how="left")
    r["course_id"] = r.course_id.fillna(r.shot_course)
    r["start_date"] = pd.to_datetime(r.start_date)
    ck = r.course_id.fillna("x").astype(str)
    grp = [r.tournament_id, r["round"], ck]
    r["field_n"] = r.groupby(grp).score.transform("size")
    r["sg"] = r.groupby(grp).score.transform("mean") - r.score
    r = r[r.field_n >= 15]
    num = ["sg", "score", "par", "sg_ott", "sg_app", "sg_arg", "sg_putt", "drive"]
    r[num] = r[num].astype(float)
    # yardage of the course as set up that week
    cs = pd.concat([read(f"course_setup_{y}") for y in shot_seasons], ignore_index=True)
    yd = cs.groupby(["tournament_id", "round", "course_id"]).yardage.sum().groupby(["tournament_id", "course_id"]).mean()
    r = r.merge(yd.rename("yards").reset_index().rename(columns={"tournament_id": "pga_tournament_id"}),
                on=["pga_tournament_id", "course_id"], how="left")
    r = add_dates(r)
    r = r.drop(columns=["espn_tournament_id", "espn_player_id", "shot_course", "n"])
    return r


def main():
    r = make()
    r.to_parquet(DATA / "rounds.parquet", index=False)
    cov = r.groupby("year").agg(events=("tournament_id", "nunique"), rounds=("sg", "size"),
                                dates=("start_date", lambda x: x.notna().mean()),
                                shots=("sg_ott", lambda x: x.notna().mean()),
                                tee=("tee_time", lambda x: x.notna().mean()), sd=("sg", "std"))
    print(cov.round(3).to_string())
    h = r.dropna(subset=["sg_ott"])
    print("check: corr(score SG, shot SG) =", round(np.corrcoef(h.sg, h[["sg_ott", "sg_app", "sg_arg", "sg_putt"]].sum(axis=1))[0, 1], 4))


if __name__ == "__main__":
    main()
