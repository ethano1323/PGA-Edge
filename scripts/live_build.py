"""Weekly/daily ratings build for the site. Output: data/ratings.json (every active golfer, priced for this week's course).

History through 2025 ships in data/history.parquet. Newer seasons come from golfastr (scores daily, shots on Mondays);
any finished event golfastr doesn't have yet, plus LIV and DP World, comes straight from ESPN."""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import build_rounds
import courses as C
import espn
import ratings as R
from common import BASE, DATA, RAW, NOW_YEAR

NOW = datetime.fromisoformat(os.environ["PGA_NOW"]).astimezone(timezone.utc) if os.environ.get("PGA_NOW") else datetime.now(timezone.utc)
KEEP = ["year", "tournament_id", "tournament_name", "player_id", "player_name", "round", "sg", "score", "par", "start_date",
        "course_id", "sg_ott", "sg_app", "sg_arg", "sg_putt", "drive", "yards", "tour"]
RV = 8.03


def pick_event():
    """This week's PGA Tour event: in progress, or the next one starting within 8 days."""
    over = {}
    p = DATA / "overrides.json"
    if p.exists():
        over = json.load(open(p))
    cal = {}
    for y in {NOW.year, (NOW + timedelta(days=8)).year}:
        for e in espn.calendar("pga", y):
            cal[e["id"]] = e
    if over.get("event_id"):
        e = cal.get(str(over["event_id"]))
        if e:
            return e, over, list(cal.values())
    ok = [e for e in cal.values() if not espn.SKIP.search(e["name"]) and e["start"] - timedelta(days=8) <= NOW <= e["end"] + timedelta(hours=34)]
    ok.sort(key=lambda e: e["start"])
    live = [e for e in ok if e["start"] <= NOW]
    same = live or ok[:1] + [e for e in ok[1:] if (e["start"] - ok[0]["start"]).days < 2]
    if len(same) > 1:                     # opposite-field week: take the event with the stronger field
        same.sort(key=lambda e: -strength(e["id"]))
    return (same[0] if same else None), over, list(cal.values())


def strength(eid):
    try:
        old = json.load(open(DATA / "ratings.json"))["players"]
        f = espn.event("pga", eid)["players"]
        v = sorted((old[p]["base"] for p in f if p in old), reverse=True)[:30]
        return float(np.mean(v)) if v else -9
    except Exception:
        return -9


def download(seasons):
    RAW.mkdir(parents=True, exist_ok=True)
    have = []
    for y in seasons:
        ok = True
        for t in ("holes", "shots", "tee_times", "course_setup"):
            p = RAW / f"{t}_{y}.rds"
            if os.environ.get("PGA_RAW_DIR") and p.exists():
                continue
            try:
                urllib.request.urlretrieve(f"{BASE}/{t}/{t}_{y}.rds", p)
            except Exception as e:
                print(f"  {t}_{y}: not available ({e})"); ok = False
        if ok:
            have.append(y)
    for t in ("event_ids", "player_ids"):
        p = RAW / f"{t}.rds"
        if not (os.environ.get("PGA_RAW_DIR") and p.exists()):
            urllib.request.urlretrieve(f"{BASE}/ids/{t}.rds", p)
    return have


def from_espn(known, cal_pga):
    """Finished events from the last 120 days that aren't in the data yet. Saved in data/espn_rounds.csv."""
    p = DATA / "espn_rounds.csv"
    cols = ["year", "tournament_id", "tournament_name", "player_id", "player_name", "round", "score", "par", "start_date", "tour"]
    old = pd.read_csv(p, dtype={"tournament_id": str, "player_id": str}) if p.exists() else pd.DataFrame(columns=cols)
    known = known | set(old.tournament_id)
    todo = list(cal_pga)
    for tour in ("eur", "liv"):
        for y in {NOW.year, (NOW - timedelta(days=120)).year}:
            try:
                todo += espn.calendar(tour, y)
            except Exception as e:
                print(f"  {tour} calendar {y}: {e}")
    new, seen = [], set()
    for e in todo:
        if e["id"] in known or e["id"] in seen or espn.SKIP.search(e["name"]) or not (NOW - timedelta(days=120) < e["end"] < NOW - timedelta(hours=20)):
            continue
        seen.add(e["id"])
        try:
            x = espn.event(e["tour"], e["id"])
            rows = espn.rounds_table(x)
            if x["state"] == "post" and sum(q["round"] == 1 for q in rows) >= 25:
                new += rows; print(f"  ESPN: added {e['name']} ({e['tour']}), {len(rows)} rounds")
        except Exception as ex:
            print(f"  ESPN: {e['name']}: {ex}")
    if new:
        old = pd.concat([old, pd.DataFrame(new)[cols]], ignore_index=True)
        old.to_csv(p, index=False)
    return old


def all_rounds(cal):
    h = pd.read_parquet(DATA / "history.parquet")
    h["course_id"] = h.course_id.astype(object).where(h.course_id.notna(), None)
    first = int(h[h.tour == "pga"].year.max()) + 1
    yrs = download(range(first, NOW_YEAR + 1))
    parts = [h]
    if yrs:
        r = build_rounds.make(yrs, yrs)
        dates = {e["id"]: e["start"].strftime("%Y-%m-%d") for e in cal}
        m = ~r.date_known & r.tournament_id.isin(dates)
        r.loc[m, "start_date"] = pd.to_datetime(r.tournament_id[m].map(dates))
        parts.append(r.assign(tour="pga")[KEEP])
    a = pd.concat(parts, ignore_index=True)
    x = from_espn(set(a.tournament_id), [e for e in cal if e["tour"] == "pga"])
    if len(x):
        x = x[~x.tournament_id.isin(a.tournament_id)].copy()
        g = x.groupby(["tournament_id", "round"]).score
        x["sg"] = g.transform("mean") - x.score
        x = x[g.transform("size") >= 15]
        a = pd.concat([a, x.reindex(columns=KEEP)], ignore_index=True)
    a["start_date"] = pd.to_datetime(a.start_date)
    a["ext"] = a.tour != "pga"
    return a


def main():
    e, over, cal = pick_event()
    if not e:
        print("No PGA Tour event in the next 8 days. Nothing to build."); return
    print("event:", e["id"], e["name"], e["start"].date())
    a = all_rounds(cal)
    a = a[a.start_date < pd.Timestamp(e["start"].date())]                 # nothing from this week or later
    a = a.sort_values(["start_date", "tournament_id", "player_id", "round"], kind="stable").reset_index(drop=True)
    print("rounds:", len(a), "| latest PGA event:", a[~a.ext].tournament_name.iloc[-1], a[~a.ext].start_date.max().date(),
          "| latest with shot data:", a[a.sg_ott.notna()].start_date.max().date())
    info = espn.event("pga", e["id"])
    t = C.table()
    cs = []
    for c in info["courses"]:
        i = C.match(c["name"], t)
        cs.append(dict(c, course_id=i))
        print("course:", c["name"], "->", i or "not in the course table (no course history or fit)")
    ids = list(dict.fromkeys([c["course_id"] for c in cs if c["course_id"]])) or [None]
    act = a[a.start_date >= pd.Timestamp(e["start"].date()) - pd.Timedelta(days=900)].drop_duplicates("player_id", keep="last")[["player_id", "player_name"]]
    miss = [(p["id"], p["name"]) for p in info["players"].values() if p["id"] not in set(act.player_id)]
    act = pd.concat([act, pd.DataFrame(miss, columns=["player_id", "player_name"])], ignore_index=True)
    prod = json.load(open(DATA / "production.json"))
    cols = prod["cols"]; b = np.array(prod["coef"])
    # one dummy "event" per course, all on the same start date and never fed back into the ratings
    f = None
    for i in ids:
        d = act.assign(year=e["start"].year, tournament_id=f"now{i}", tournament_name="now", round=1, sg=0.0, start_date=pd.Timestamp(e["start"].date()),
                       course_id=i, ext=False, tour="pga")
        z = R.walk(pd.concat([a, d], ignore_index=True), last_year=e["start"].year + 1)
        n = z[z.tournament_id == f"now{i}"].set_index("player_id")
        if f is None:
            f = n; past = z[z.tournament_id != f"now{i}"]; f["ch_all"] = f.ch.fillna(0); f["fit_all"] = f.fit.fillna(0); f["chn"] = f.ch_n.fillna(0)
        else:
            f["ch_all"] += n.ch.fillna(0).reindex(f.index); f["fit_all"] += n.fit.fillna(0).reindex(f.index); f["chn"] += n.ch_n.fillna(0).reindex(f.index)
    f["ch"], f["fit"] = f.ch_all / len(ids), f.fit_all / len(ids)       # multi-course weeks: the average of the courses
    f["long_off"] = (f.days_off.fillna(400) > 42).astype(float); f["rookie"] = (f.n_all < 60).astype(float)
    f["last_week"] = f.last_week.fillna(0)
    f[cols] = f[cols].fillna(0)
    # personal scoring spread: squared misses in rounds 1-2 of every past event since 2014, shrunk by 100 rounds
    q = past[past.year >= 2014].copy()
    q["long_off"] = (q.days_off.fillna(400) > 42).astype(float); q["rookie"] = (q.n_all < 60).astype(float); q[cols] = q[cols].fillna(0)
    q["mu"] = q[cols].values @ b
    w = a[(a.year >= 2014) & ~a.ext].merge(q[["tournament_id", "player_id", "mu"]], on=["tournament_id", "player_id"])
    w["res"] = w.sg - (w.mu - w.groupby(["tournament_id", "round", w.course_id.fillna("x")]).mu.transform("mean"))
    v = (w.res ** 2).groupby(w.player_id).agg(["sum", "size"])
    pv = ((v["sum"] + 100 * RV) / (v["size"] + 100)).reindex(f.index).fillna(RV)
    X = f[cols].values * b
    P = {}
    for k, (pid, row) in enumerate(f.iterrows()):
        g = dict(zip(cols, X[k]))
        P[pid] = dict(name=row.player_name, base=round(float(g["rating"] + g["thin"]), 3), form=round(float(g["form12"] + g["last_res"]), 3),
                      drive=round(float(g["F_sg_ott"]), 3), putt=round(float(g["F_sg_putt"]), 3), hist=round(float(g["ch"]), 3), fit=round(float(g["fit"]), 3),
                      rest=round(float(g["long_off"] + g["last_week"]), 3), new=round(float(g["rookie"]), 3), mu=round(float(X[k].sum()), 3),
                      pv=round(float(pv[pid]), 2), rounds=int(row.n_tot if row.n_tot == row.n_tot else 0), course_rounds=int(row.chn),
                      off=int(row.days_off) if row.days_off == row.days_off else None)
    default = float(-0.4 * b[cols.index("rating")] + b[cols.index("thin")] + b[cols.index("rookie")])
    out = dict(event=dict(id=e["id"], name=info["name"], start=e["start"].isoformat(), end=e["end"].isoformat(), courses=cs), built=NOW.isoformat(),
               data_through=str(a[~a.ext].start_date.max().date()), shots_through=str(a[a.sg_ott.notna()].start_date.max().date()),
               default_mu=round(default, 3), players=P)
    json.dump(out, open(DATA / "ratings.json", "w"), separators=(",", ":"))
    print("golfers rated:", len(P), "| top 5:", [(p["name"], p["mu"]) for p in sorted(P.values(), key=lambda p: -p["mu"])[:5]])


if __name__ == "__main__":
    main()
