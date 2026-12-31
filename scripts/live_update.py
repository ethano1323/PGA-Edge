"""Runs through the week. Field + tee times + scores (ESPN), wind (Open-Meteo), 20,000 simulations.
Outputs: data/site.json (what the site shows), data/results/<event>.json (grading), data/forecasts/ (to score the wind forecast later)."""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import courses as C
import espn
import market
from common import DATA
from live_build import NOW, pick_event

NS = 20000
WV, RV = 0.451, 8.03                 # carry-over within a week, round-to-round variance (2014-19 fit)
IN_WEEK = 0.07                       # one stroke better than expected per round so far -> next round (score only)
AM, WIND = 0.26, -1.56               # early tee time (rounds 1-2); per 10 mph more wind than the field
SLOPE = dict(tm=0.93, cut=0.88)      # shrink where the backtest was overconfident
rng = np.random.default_rng(11)


def cut_rule(name, e, over, field):
    """(golfers who make the cut, after which round), or (0, 0) for no cut."""
    if "cut" in over:
        return int(over["cut"]), int(over.get("cut_round", 2))
    n = name.lower()
    if "masters" in n: return 50, 2
    if "u.s. open" in n: return 60, 2
    if "pga championship" in n or n in ("the open", "the open championship"): return 70, 2
    if any(k in n for k in ("arnold palmer", "genesis invitational", "memorial tournament")): return 50, 2
    if e.get("cut_count") and e.get("cut_round") and int(e["cut_round"]) in (2, 3) and int(e["cut_count"]) < field:
        return int(e["cut_count"]), int(e["cut_round"])
    if "american express" in n: return 65, 3
    return (0, 0) if field <= 85 else (65, 2)


# ---------------------------------------------------------------- weather
def wind_forecast(lat, lon):
    """Hourly wind (mph) by UTC hour, from 4 days back to 8 days ahead."""
    m = os.environ.get("ESPN_MOCK_DIR")
    if m:
        d = json.load(open(os.path.join(m, "wind.json")))
    else:
        q = urllib.parse.urlencode(dict(latitude=round(lat, 3), longitude=round(lon, 3), hourly="wind_speed_10m,wind_gusts_10m", wind_speed_unit="mph",
                                        timezone="UTC", past_days=4, forecast_days=9))
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=30) as r:
            d = json.loads(r.read().decode())
    h = d["hourly"]
    return {t[:13]: (w, g) for t, w, g in zip(h["time"], h["wind_speed_10m"], h["wind_gusts_10m"]) if w is not None}


def wind_for(tee, W):
    v = [W[k][0] for k in ((tee + timedelta(hours=i)).strftime("%Y-%m-%dT%H") for i in range(5)) if k in W]
    return float(np.mean(v)) if len(v) >= 4 else None


# ---------------------------------------------------------------- simulation
def places(tot, n, full=False):
    s = np.partition(tot, n - 1, axis=1)[:, [n - 1]]
    if full:
        return (tot <= s).mean(0)
    below = (tot < s).sum(1, keepdims=True); tied = (tot == s).sum(1, keepdims=True)
    return np.where(tot < s, 1.0, np.where(tot == s, (n - below) / tied, 0.0)).mean(0)


def shrink(p, k):
    p = np.clip(p, 1e-6, 1 - 1e-6); o = (p / (1 - p)) ** k
    return o / (1 + o)


def simulate(mu, pv, scores, done, alive, cut_n, cut_r):
    """mu: strokes better than the field per round [golfer, round]. scores: finished rounds. alive: still playing."""
    n = len(mu)
    played = np.sum(~np.isnan(scores[:, :done]), axis=1) if done else np.zeros(n)
    wv = WV / (1 + played * WV / (RV - WV))
    x = -mu[None, :, :] + (rng.standard_normal((NS, n, 1), dtype=np.float32) * np.sqrt(wv)[None, :, None]).astype(np.float32) \
        + rng.standard_normal((NS, n, 4), dtype=np.float32) * np.sqrt(np.maximum(pv - WV, 3))[None, :, None].astype(np.float32)
    x = np.rint(x)
    for k in range(done):
        v = scores[:, k]
        x[:, :, k] = np.where(np.isnan(v), 90, v - np.nanmedian(v))
    frl = places(x[:, :, 0], 1)
    out = ~alive
    if cut_n and cut_n < n:
        c = x[:, :, :cut_r].sum(2)
        if done >= cut_r:                       # the cut has been made: use who is really still playing
            made = np.broadcast_to(alive, c.shape)
        else:
            c2 = np.where(out[None], 999, c)
            made = (c2 <= np.partition(c2, cut_n - 1, axis=1)[:, [cut_n - 1]]) & alive[None]
        tot = np.where(made, x.sum(2), 900 + c)
    else:
        made = np.broadcast_to(alive, (NS, n)); tot = np.where(made, x.sum(2), 999)
    tot = tot.astype(np.float32)
    win = np.zeros((n, n), np.float32); tie = np.zeros((n, n), np.float32)
    for s in range(0, NS, 2000):
        a = tot[s:s + 2000]
        win += (a[:, :, None] < a[:, None, :]).sum(0); tie += (a[:, :, None] == a[:, None, :]).sum(0)
    return dict(win=places(tot, 1), t5=places(tot, 5), t10=places(tot, 10), t20=places(tot, 20), t5w=places(tot, 5, True), t10w=places(tot, 10, True),
                t20w=places(tot, 20, True), cut=made.mean(0), frl=frl, H=win / NS, T=tie / NS)


def discord(msg):
    u = os.environ.get("DISCORD_WEBHOOK_URL")
    print("alert:", msg.split("\n")[0])
    if u:
        try:
            req = urllib.request.Request(u, data=json.dumps({"content": msg[:1900]}).encode(), headers={"Content-Type": "application/json", "User-Agent": "pga-edge"})
            urllib.request.urlopen(req, timeout=20)
        except Exception as e:
            print("  Discord failed:", e)


def write(p, d):
    p.parent.mkdir(parents=True, exist_ok=True); json.dump(d, open(p, "w"), separators=(",", ":"))


def main():
    link = f"\n{os.environ['SITE_URL']}" if os.environ.get("SITE_URL") else ""
    try:
        market.grade(discord, NOW, link)
    except Exception as ex:                      # the tracker must never stop the prices from updating
        print(f"::warning::tracker grading failed: {type(ex).__name__} {ex}")
    try:
        e0, over, cal = pick_event()
    except Exception as ex:
        sys.exit(f"STOPPED: ESPN's calendar didn't answer ({ex}). The next run tries again.")
    if not e0:
        try:
            if NOW.month >= 11:
                cal = cal + espn.calendar("pga", NOW.year + 1)
        except Exception:
            pass
        n = min((x for x in cal if x["start"] > NOW and not espn.SKIP.search(x["name"])), key=lambda x: x["start"], default=None)
        print("No PGA Tour event in the next 8 days. Next:", n and n["name"])
        if n:
            s = DATA / "site.json"
            if s.exists() and json.load(open(s)).get("waiting") and json.load(open(s))["event"]["id"] == n["id"]:
                return
            write(s, dict(updated=NOW.isoformat(), notes=[], event=dict(id=n["id"], name=n["name"], start=n["start"].isoformat(), state="pre"),
                          waiting=f"Next event: {n['name']}, starting {n['start'].strftime('%B %d').replace(' 0', ' ')}. Prices appear once it's within 8 days and ESPN posts the field."))
        return
    rp = DATA / "ratings.json"
    R = json.load(open(rp)) if rp.exists() else None
    if not R or R["event"]["id"] != e0["id"]:
        print("Ratings aren't built for this event yet; building now.")
        import live_build
        live_build.main(); R = json.load(open(rp))
    e = espn.event("pga", e0["id"])
    P = {k: p for k, p in e["players"].items()}
    out0 = {str(x) for x in over.get("out", [])}
    if len(P) < 20:
        write(DATA / "site.json", dict(updated=NOW.isoformat(), event=dict(id=e["id"], name=e["name"], start=e0["start"].isoformat(), state=e["state"]),
                                       waiting=f"ESPN hasn't posted the field yet ({len(P)} golfers).", notes=e["notes"]))
        print("field not posted yet:", len(P)); return
    ids = sorted(P, key=lambda k: -R["players"].get(k, {}).get("mu", -9)); n = len(ids)
    S = np.full((n, 4), np.nan)
    for i, k in enumerate(ids):
        for r, v in P[k]["scores"].items():
            S[i, r - 1] = v
    cut_n, cut_r = cut_rule(e["name"], e, over, n)
    never = np.array([P[k]["status"] in ("WD", "DQ") or k in out0 or P[k]["name"] in out0 for k in ids])

    # which rounds are finished, and who is still in?
    alive = ~never
    done = 0; live_round = None
    for r in range(1, 5):
        exp = alive.copy()
        if cut_n and r > cut_r:             # after the cut: golfers with a tee time, a score, or not marked as cut
            seen = np.array([r in P[k]["scores"] or r in P[k]["thru"] or r in P[k]["tee"] for k in ids])
            stat = np.array([P[k]["status"] in ("CUT", "MDF") for k in ids])
            if seen.sum() >= 20:
                exp &= seen
            elif stat.sum() >= 10:
                exp &= ~stat
            else:                           # cut not marked anywhere yet: work it out from the scores
                c = np.nansum(S[:, :cut_r], axis=1); c[np.isnan(S[:, :cut_r]).any(axis=1) | ~alive] = 9999
                exp &= c <= np.sort(c)[cut_n - 1]
        have = ~np.isnan(S[:, r - 1])
        started = have.sum() + sum(r in P[k]["thru"] for k in ids)
        if r == 1 and have.sum() == 0 and started == 0:
            break
        # A round is over when everyone still in has a score. A golfer who quit counts as withdrawn once the next round has
        # begun, the event is over, or enough time has passed (6.5 hours after the last tee time; 8 if he shows a part round).
        last = max((P[k]["tee"][r] for k in ids if r in P[k]["tee"]), default=None)
        since = (NOW - last).total_seconds() / 3600 if last is not None else -1
        part = sum(1 for i, k in enumerate(ids) if exp[i] and not have[i] and r in P[k]["thru"])
        moved_on = e["state"] == "post" or any((r + 1) in P[k]["scores"] or (r + 1) in P[k]["thru"] for k in ids)
        over = moved_on or (part == 0 and since > 6.5) or (part <= 2 and since > 8)
        if exp.sum() and (have & exp).sum() >= 0.9 * exp.sum() and ((have | ~exp).all() or over):
            alive = exp & have; done = r
        else:
            if r > cut_r and cut_n and done >= cut_r:
                alive = exp
            live_round = r if started else None
            break
    if e["state"] == "post":
        done = max(done, int((~np.isnan(S)).any(axis=0).sum())); live_round = None
    nxt = min(done + 1, 4)

    # ratings
    pl = []
    for k in ids:
        q = R["players"].get(k)
        pl.append(q or dict(name=P[k]["name"], base=R["default_mu"], form=0, drive=0, putt=0, hist=0, fit=0, rest=0, new=0, mu=R["default_mu"], pv=RV, rounds=0, course_rounds=0, off=None))
    mu0 = np.array([q["mu"] for q in pl]); mu0 = mu0 - mu0.mean(); pv = np.array([q["pv"] for q in pl], float)

    # wind and early/late, by round
    notes = list(e["notes"]); W = {}; where = None
    try:
        t = C.table().set_index("course_id")
        for c in R["event"]["courses"]:
            i = c.get("course_id")
            if i and t.lat.get(i) == t.lat.get(i):
                where = (float(t.lat[i]), float(t.lon[i]))
                if c.get("host"): break
        if not where and R["event"]["courses"]:
            c = R["event"]["courses"][0]; where = C.geocode(c.get("city"), c.get("state"), c.get("country"))
            if where: notes.append("Wind uses the town's location, because this course isn't in the course table.")
        if where: W = wind_forecast(*where)
        else: notes.append("No location for this course, so wind is off this week.")
    except Exception as ex:
        notes.append(f"Wind forecast unavailable ({type(ex).__name__}); prices ignore wind for now.")
    wind = np.full((n, 4), np.nan); wv_fx = np.zeros((n, 4)); early = np.full((n, 4), np.nan); draw = {}
    for r in range(4):
        tee = [P[k]["tee"].get(r + 1) for k in ids]
        idx = [i for i, x in enumerate(tee) if x is not None and alive[i]]
        if len(idx) < 0.6 * alive.sum() or len(idx) < 20:
            continue
        med = sorted(tee[i] for i in idx)[len(idx) // 2]
        lead = (min(tee[i] for i in idx) - NOW).total_seconds() / 86400
        trust = 1.0 if lead <= 0 else 0.8 if lead <= 2 else 0.6      # forecasts miss: lean on them less further out
        for i in idx:
            v = wind_for(tee[i], W) if W else None
            if v is not None: wind[i, r] = v
            early[i, r] = float(tee[i] < med)
        if np.isfinite(wind[idx, r]).sum() == len(idx):
            wv_fx[idx, r] += WIND / 10 * trust * (wind[idx, r] - wind[idx, r].mean())
        if r < 2:
            wv_fx[idx, r] += AM * (early[idx, r] - early[idx, r].mean())
        a = [i for i in idx if early[i, r] == 1]; b = [i for i in idx if early[i, r] == 0]
        if a and b and np.isfinite(wind[idx, r]).all():
            draw[r + 1] = dict(early=round(float(wind[a, r].mean()), 1), late=round(float(wind[b, r].mean()), 1),
                               edge=round(float(wv_fx[a, r].mean() - wv_fx[b, r].mean()), 2))
    # how the week has gone so far
    wk = np.zeros(n)
    if done:
        tot = np.zeros(n); cnt = np.zeros(n)
        for r in range(done):
            ok = ~np.isnan(S[:, r]); ex = mu0 + wv_fx[:, r]
            res = (np.nanmean(S[:, r]) - S[:, r]) - (ex - ex[ok].mean())
            tot[ok] += res[ok]; cnt[ok] += 1
        wk = IN_WEEK * np.divide(tot, cnt, out=np.zeros(n), where=cnt > 0)
    mu = mu0[:, None] + wk[:, None] + wv_fx
    if e["state"] == "post" or done == 4:
        sim = None
    else:
        sim = simulate(mu.astype(np.float32), pv, S, done, alive, cut_n, cut_r)

    G = []
    for i, k in enumerate(ids):
        q = pl[i]
        g = dict(id=k, name=P[k]["name"], mu=round(float(mu0[i] + wk[i]), 2), sd=round(float(np.sqrt(pv[i])), 3), alive=bool(alive[i]), status=P[k]["status"],
                 why=dict(base=round(q["base"] - float(np.mean([z["base"] for z in pl])), 2), form=q["form"], drive=q["drive"], putt=q["putt"], hist=q["hist"], fit=q["fit"], rest=q["rest"],
                          new=q["new"], week=round(float(wk[i]), 2)),
                 rounds=q["rounds"], course_rounds=q["course_rounds"], scores=[None if np.isnan(v) else int(v) for v in S[i]],
                 tee=[P[k]["tee"][r].isoformat() if r in P[k]["tee"] else None for r in range(1, 5)], start=[P[k]["start"].get(r) for r in range(1, 5)],
                 wind=[None if np.isnan(v) else round(float(v), 1) for v in wind[i]], fx=[round(float(v), 2) for v in wv_fx[i]])
        if sim:
            for m in ("win", "t5", "t10", "t20", "t5w", "t10w", "t20w", "frl"):
                g[m] = round(float(sim[m][i]), 5)
            g["cut"] = round(float(shrink(sim["cut"][i], SLOPE["cut"])) if cut_n and done < cut_r else float(sim["cut"][i]), 4)
        G.append(g)
    site = dict(updated=NOW.isoformat(), notes=notes, waiting=None,
                event=dict(id=e["id"], name=e["name"], start=(e["start"] or e0["start"]).isoformat(), end=e0["end"].isoformat(), state=e["state"], detail=e["detail"],
                           courses=[dict(name=c["name"], course_id=c.get("course_id"), yards=c.get("yards"), par=c.get("par")) for c in R["event"]["courses"]],
                           cut=cut_n, cut_round=cut_r, field=n),
                done=done, next=nxt, live_round=live_round, draw=draw, data_through=R["data_through"], shots_through=R["shots_through"], ratings_built=R["built"],
                slope=SLOPE, golfers=G)
    if sim:                                 # head-to-head table: % that row beats column, and % tied, for golfers still in
        H = np.where(sim["H"] + sim["H"].T > 0, sim["H"] / np.maximum(sim["H"] + sim["H"].T, 1e-9), 0.5)
        H = shrink(H, SLOPE["tm"])
        site["h2h"] = [[int(round(v * 1000)) for v in H[i, i + 1:]] for i in range(n)]
        site["h2h_tie"] = [[int(round(v * 1000)) for v in sim["T"][i, i + 1:]] for i in range(n)]
    if sim:
        try:
            market.step(dict(now=NOW, event=dict(id=e["id"], name=e["name"], start=e0["start"], end=e0["end"]), names=[g["name"] for g in G], ids=ids, alive=alive, done=done,
                             live_round=live_round, cut_open=bool(cut_n) and done < cut_r, tee=[[P[k]["tee"].get(r) for r in range(1, 5)] for k in ids], why=[g["why"] for g in G],
                             M=dict(H=H, T=sim["T"], mu=mu, sd=np.sqrt(pv), cut=[g["cut"] for g in G], **{m: sim[m] for m in ("win", "t5", "t10", "t20", "t5w", "t10w", "t20w", "frl")})), discord, link)
        except Exception as ex:
            print(f"::warning::automatic plays failed: {type(ex).__name__} {ex}")
    # skip the save when nothing meaningful changed in the last 6 hours, so the repo doesn't fill up with copies
    try:
        old = json.load(open(DATA / "site.json"))
        key = lambda s: json.dumps([s["event"]["id"], s["event"]["state"], s["done"], s["live_round"], s["ratings_built"], s["notes"],
                                    sorted((g["id"], g["alive"], g["scores"], g["tee"], g["start"]) for g in s["golfers"])], default=str)
        near = all(abs((x or 0) - (y or 0)) < 1 for g, h in zip(site["golfers"], old["golfers"]) for x, y in zip(g["wind"], h["wind"]))
        if key(old) == key(site) and near and (NOW - datetime.fromisoformat(old["updated"])).total_seconds() < 6 * 3600 and not os.environ.get("FORCE"):
            print("no change since", old["updated"]); return
    except (FileNotFoundError, KeyError, ValueError, TypeError):
        pass
    write(DATA / "site.json", site)
    write(DATA / "results" / f"{e['id']}.json", dict(id=e["id"], name=e["name"], start=(e["start"] or e0["start"]).isoformat(), state=e["state"], done=done, cut=cut_n, cut_round=cut_r, updated=NOW.isoformat(),
          players={k: dict(name=P[k]["name"], s=[P[k]["scores"].get(r) for r in range(1, 5)], st=P[k]["status"], o=P[k]["order"], in_=bool(alive[i])) for i, k in enumerate(ids)}))
    for r, dd in draw.items():
        if r > done:
            write(DATA / "forecasts" / f"{e['id']}_r{r}_{NOW.strftime('%Y%m%d')}.json", dict(made=NOW.isoformat(), draw=dd, wind={ids[i]: float(wind[i, r - 1]) for i in range(n) if np.isfinite(wind[i, r - 1])}))

    # ---- alerts, each sent once ----
    ap = DATA / "alerts_state.json"; A = json.load(open(ap)) if ap.exists() else {}
    sent = A.setdefault(e["id"], [])
    if sim and done == 0 and "ready" not in sent and n >= 25:
        top = "\n".join(f"{i+1}. {g['name']} {g['mu']:+.2f} (win {100*g['win']:.1f}%, top 20 {100*g['t20']:.0f}%)" for i, g in enumerate(sorted(G, key=lambda g: -g["win"])[:8]))
        discord(f"⛳ **{e['name']}**: prices are ready ({n} golfers)\n{top}{link}"); sent.append("ready")
    for r, dd in draw.items():
        if r > done and abs(dd["early"] - dd["late"]) >= 3 and f"draw{r}" not in sent and e["state"] != "post":
            w = "late" if dd["edge"] < 0 else "early"
            discord(f"💨 **{e['name']} R{r}**: wind {dd['early']} mph early vs. {dd['late']} mph late. The {w} tee times are worth {abs(dd['edge']):.2f} strokes.{link}"); sent.append(f"draw{r}")
    if sim and done and f"r{done}" not in sent:
        mv = sorted([g for g in G if g["alive"]], key=lambda g: -g["win"])[:6]
        discord(f"📋 **{e['name']}**: round {done} is final. Round {nxt} prices are ready.\n" + "\n".join(f"{g['name']}: win {100*g['win']:.1f}%" for g in mv) + link); sent.append(f"r{done}")
    if e["state"] == "post" and "final" not in sent:
        discord(f"🏁 **{e['name']}** is final. A tracker recap follows once Kalshi settles its markets, usually within a few hours.{link}"); sent.append("final")
    write(ap, A)
    print(f"{e['name']}: state {e['state']}, rounds done {done}, live round {live_round}, field {n}, alive {int(alive.sum())}, cut {cut_n}@R{cut_r}, wind rounds {sorted(draw)}, notes {notes}")
    if sim:
        print("sum of win / top 20 / cut:", round(sum(g['win'] for g in G), 3), round(sum(g['t20'] for g in G), 2), round(sum(g['cut'] for g in G), 1))


if __name__ == "__main__":
    main()
