"""Automatic plays. Reads live golf prices from Kalshi's public API (free, no key), compares them with the model,
logs every qualifying bet in data/plays.json, sends it to Discord, and grades it from Kalshi's own settlement.

A play is logged once, at the price seen when it was confirmed, and it always counts. Nothing is removed later."""
import json
import math
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
import numpy as np
from common import DATA

BASES = ["https://api.elections.kalshi.com/trade-api/v2", "https://external-api.kalshi.com/trade-api/v2"]
SERIES = dict(KXPGATOUR="win", KXPGATOP5="t5", KXPGATOP10="t10", KXPGATOP20="t20", KXPGAMAKECUT="cut", KXPGAR1LEAD="frl", KXPGAH2H="h2h", KXPGA3BALL="b3")
NAME = dict(tm="Tournament matchup", rm="Round matchup", b3="3-ball", t5="Top 5", t10="Top 10", t20="Top 20", cut="Make cut", miss="Miss cut", win="Winner", frl="Round 1 leader")
BAR = dict(tm=.10, rm=.10, b3=.10, t5=.15, t10=.15, t20=.15, cut=.15, miss=.15, win=.25, frl=.25)
LOG = .05                          # matchups from 5% are logged without an alert, to learn where the bar belongs
FEE = .07                          # Kalshi's trading fee: 7% x price x (1 - price)
UNIT = 10                          # at least this many dollars must be on offer at the price
FILE = DATA / "plays.json"


# ------------------------------------------------------------ Kalshi
def get(path, **q):
    m = os.environ.get("ESPN_MOCK_DIR")
    if m:
        p = os.path.join(m, "kalshi_" + (q.get("series_ticker") or "tickers") + ".json")
        d = json.load(open(p)) if os.path.exists(p) else {"markets": []}
        if q.get("tickers"):
            d = {"markets": [x for x in d["markets"] if x["ticker"] in q["tickers"].split(",")]}
        return d
    err = None
    for k in range(5):
        try:
            u = BASES[k % 2 if k > 1 else 0] + path + "?" + urllib.parse.urlencode(q)
            with urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "pga-edge"}), timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            err = e; time.sleep(2 * (k + 1))
    raise err


def series(s):
    out, cur = [], None
    for _ in range(10):
        q = dict(series_ticker=s, status="open", limit=1000)
        if cur: q["cursor"] = cur
        d = get("/markets", **q); out += d.get("markets") or []; cur = d.get("cursor")
        if not cur: break
        time.sleep(.4)
    return out


def num(x, *keys):
    for k in keys:
        v = x.get(k)
        if v not in (None, ""):
            v = float(v)
            return v / 100 if not k.endswith(("_dollars", "_fp")) and "price" not in k and v > 1 else v
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).replace("ø", "o").replace("Ø", "O").replace("æ", "ae").replace("ł", "l"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", re.sub(r"[^a-z ]", " ", s)).split())


STOP = {"the", "championship", "tournament", "classic", "presented", "by", "pres", "of", "at", "in", "a", "and"}


def same_event(text, name):
    t = [w for w in norm(re.split(r"presented by|pres\. by", name, flags=re.I)[0]).split() if w not in STOP]
    have = set(norm(text).split())
    return bool(t) and sum(w in have for w in t) >= .6 * len(t)


class Field:
    def __init__(self, names):
        self.n = [norm(x) for x in names]
        self.key = {}
        for i, x in enumerate(self.n):
            w = x.split()
            self.key.setdefault((w[0][:1], w[-1]), []).append(i)

    def find(self, text):
        """The golfer the contract is about, or None. Only the words before the verb are read ("Dylan Wu beats Andrew Putnam..."),
        so an unknown spelling is skipped rather than mistaken for his opponent."""
        text = re.sub(r"^\s*will\s+", "", str(text), flags=re.I)
        text = re.split(r"\s+(?:beats?|wins?|finish(?:es)?|makes?|leads?|vs\.?|to|is|be|in)\b", text, flags=re.I)[0].split(":")[-1]
        t = norm(text); w = t.split()
        if t in self.n:
            return self.n.index(t)
        if 2 <= len(w) <= 4:                         # nicknames and initials, only when it can't be anyone else
            c = self.key.get((w[0][:1], w[-1]), [])
            if len(c) == 1:
                return c[0]
        return None


def round_of(m):
    t = " ".join(str(m.get(k) or "") for k in ("title", "yes_sub_title", "subtitle", "rules_primary"))
    q = re.search(r"\b([1-4])(?:st|nd|rd|th) round\b", t, re.I) or re.search(r"\bround ([1-4])\b", t, re.I) or re.search(r"\d\dR([1-4])", str(m.get("event_ticker") or ""))
    return int(q.group(1)) if q else None


def tie_value(m):
    """What a tied head-to-head pays, read from the contract. Unknown counts as nothing, which understates our edge."""
    t = (str(m.get("rules_primary") or "") + " " + str(m.get("rules_secondary") or "")).lower()
    return .5 if "tie" in t and re.search(r"1/n|50/50|\$?0?\.50|split|equally|50 ?%|50 cents", t) else 0.0


def quotes(ev_name, ev_end, F, now):
    """Every open Kalshi market for this event as [{m, ids, pick, cost, ...}]. Junk quotes are dropped."""
    out, seen, junk = [], 0, 0
    for s, kind in SERIES.items():
        groups = {}
        for x in series(s):
            groups.setdefault(x.get("event_ticker"), []).append(x)
        for tk, ms in groups.items():
            who = [F.find(x.get("yes_sub_title") or "") for x in ms]
            who = [w if w is not None else F.find(x.get("title") or "") for w, x in zip(who, ms)]
            text = " ".join(str(ms[0].get(k) or "") for k in ("title", "subtitle", "rules_primary"))
            if not same_event(text, ev_name) or sum(w is not None for w in who) < .6 * len(ms):
                continue
            close = str(ms[0].get("close_time") or "")
            if close and datetime.fromisoformat(close.replace("Z", "+00:00")) > ev_end + timedelta(days=45):
                continue                             # same name, next year's edition
            r = None; grp = [w for w in dict.fromkeys(who) if w is not None]
            if kind in ("h2h", "b3"):
                r = round_of(ms[0])
                if len(grp) != (2 if kind == "h2h" else 3) or (kind == "b3" and not r):
                    continue
            for x, w in zip(ms, who):
                if w is None or x.get("status") not in ("active", "open", None):
                    continue
                seen += 1
                bid, ask = num(x, "yes_bid_dollars", "yes_bid"), num(x, "yes_ask_dollars", "yes_ask")
                if not bid or not ask or ask >= .995 or ask - bid > .06 or ask / bid > 1.6 or ask < .008:
                    junk += 1; continue
                base = dict(tk=x["ticker"], pick=w, r=r, mid=(bid + ask) / 2, tie=tie_value(x) if kind == "h2h" else 0)
                m = ("rm" if r else "tm") if kind == "h2h" else kind
                sz = num(x, "yes_ask_size_fp", "yes_ask_size"); sb = num(x, "yes_bid_size_fp", "yes_bid_size")
                if sz is None or sz * ask >= UNIT:
                    out.append(dict(base, m=m, side="yes", ids=grp if r or m == "tm" else [w], price=ask))
                if m == "cut" and (sb is None or sb * (1 - bid) >= UNIT):
                    out.append(dict(base, m="miss", side="no", ids=[w], price=1 - bid, mid=1 - base["mid"]))
    return out, seen, junk


# ------------------------------------------------------------ model values
def Phi(z):
    return .5 * (1 + math.erf(z / math.sqrt(2)))


def pmf(mu, sd):
    k = np.arange(-25, 26)
    return np.array([Phi((x + .5 + mu) / sd) - Phi((x - .5 + mu) / sd) for x in k])


def pair(a, b):
    c = 1 - np.cumsum(b)
    return float((a * np.maximum(c, 0)).sum()), float((a * b).sum())


def three(P):
    T = [np.maximum(1 - np.cumsum(p), 0) for p in P]; s = []
    for i in range(3):
        j, k = [x for x in range(3) if x != i]
        s.append(float((P[i] * (T[j] * T[k] + (P[j] * T[k] + T[j] * P[k]) / 2 + P[j] * P[k] / 3)).sum()))
    s = np.array(s) ** .95
    return s / s.sum()


def value(q, M):
    """(fair value of the contract, chance to use for a sportsbook price as win, push)"""
    m, i = q["m"], q["pick"]
    if m == "tm":
        j = [x for x in q["ids"] if x != i][0]
        w, t = M["H"][i][j] * (1 - M["T"][i][j]), M["T"][i][j]
        return w + q["tie"] * t, w, t
    if m == "rm":
        j = [x for x in q["ids"] if x != i][0]; r = q["r"] - 1
        w, t = pair(pmf(M["mu"][i][r], M["sd"][i]), pmf(M["mu"][j][r], M["sd"][j]))
        return w + q["tie"] * t, w, t
    if m == "b3":
        w = float(three([pmf(M["mu"][x][q["r"] - 1], M["sd"][x]) for x in q["ids"]])[q["ids"].index(i)]); return w, w, 0
    if m in ("t5", "t10", "t20"):
        return M[m + "w"][i], M[m][i], 0             # Kalshi pays ties in full; most books cut them (dead heat)
    if m == "miss":
        return 1 - M["cut"][i], 1 - M["cut"][i], 0
    return M[m][i], M[m][i], 0


def american(b):
    return int(math.ceil(b * 100 - 1e-9)) if b >= 1 else -int(math.floor(100 / b + 1e-9))


def amtxt(a):
    return f"+{a}" if a > 0 else f"−{-a}"


# ------------------------------------------------------------ log, alert, grade
def load():
    return json.load(open(FILE)) if FILE.exists() else dict(plays=[], pending={}, note=None)


def save(D):
    s = json.dumps(D, separators=(",", ":"), default=float)   # build it fully first, then swap it in: the log is never half-written
    tmp = FILE.with_suffix(".tmp"); tmp.write_text(s); tmp.replace(FILE)


def label(p):
    o = [p["names"][str(x)] for x in p["ids"] if x != p["pick"]]
    return NAME[p["m"]] + (f" R{p['r']}" if p["r"] else "") + (" vs. " + " and ".join(o) if o else "")


def send(head, lines, tail, discord):
    msg = head
    for ln in lines:
        if len(msg) + len(ln) > 1750:
            discord(msg); time.sleep(1); msg = head.split("\n")[0] + " (continued)"
        msg += "\n" + ln
    discord(msg + tail)


def step(ctx, discord, link=""):
    """One check. ctx: event, names, ids, M (model), alive, tee (UTC datetimes by round), done, live_round, now, cut_open."""
    D = load(); now, ev = ctx["now"], ctx["event"]
    F = Field(ctx["names"]); ids = ctx["ids"]
    try:
        Q, seen, junk = quotes(ev["name"], ev["end"], F, now)
    except Exception as e:
        D["note"] = f"Automatic prices unavailable right now ({type(e).__name__}). The next check tries again."; D["checked"] = now.isoformat(); save(D)
        print("market:", D["note"], e); return
    have = {(p["tk"], p["side"]) for p in D["plays"]}
    first = min((t[0] for t in ctx["tee"] if t[0]), default=ev["start"] + timedelta(hours=6))
    early = now < ev["start"] - timedelta(hours=48)
    new, pend = [], {}
    for q in Q:
        k = (q["tk"], q["side"])
        # tournament-long bets: before round 1 only, from Tuesday. Round bets: before every golfer in it tees off.
        if q["r"]:
            t = [ctx["tee"][i][q["r"] - 1] for i in q["ids"]]
            ok = q["r"] == ctx["done"] + 1 and not early and all(x and x > now + timedelta(minutes=10) for x in t)
            lock = min((x for x in t if x), default=None)
        else:
            ok = ctx["done"] == 0 and not ctx["live_round"] and now < first - timedelta(minutes=10) and not early; lock = first
            if q["m"] in ("cut", "miss"): ok = ok and ctx["cut_open"]
            if q["m"] == "frl": ok = ok and all(ctx["tee"][i][0] for i in q["ids"])
        if k in have:
            if lock and now < lock:                  # keep the latest price, to see whether the market moved toward us
                for p in D["plays"]:
                    if (p["tk"], p["side"]) == k: p["last"] = round(q["mid"], 4)
            continue
        if not ok or not all(ctx["alive"][i] for i in q["ids"]):
            continue
        v, w, push = map(float, value(q, ctx["M"])); c = q["price"] + FEE * q["price"] * (1 - q["price"]); e = v / c - 1
        matchup = q["m"] in ("tm", "rm", "b3")
        kind = "play" if e >= BAR[q["m"]] else "log" if matchup and e >= LOG else None
        if not kind:
            continue
        key = "|".join(k)
        was = D["pending"].get(key)
        if not was or (now - datetime.fromisoformat(was)).total_seconds() < 600:
            pend[key] = was or now.isoformat(); continue      # first sighting: it has to hold up at the next check
        lose = 1 - w - push
        new.append(dict(tk=q["tk"], side=q["side"], ev=ev["id"], evn=ev["name"], start=ev["start"].isoformat(), m=q["m"], r=q["r"],
                        ids=[ids[i] for i in q["ids"]], names={ids[i]: ctx["names"][i] for i in q["ids"]}, pick=ids[q["pick"]], cost=round(c, 4), odds=american((1 - c) / c),
                        p=round(v, 4), e=round(e, 4), kind=kind, mid=round(q["mid"], 4), last=round(q["mid"], 4), at=american((BAR[q["m"]] + lose) / w) if w > 0 else None,
                        why=ctx["why"][q["pick"]], t=now.isoformat(), lock=lock.isoformat() if lock else None))
    D["pending"] = pend; D["plays"] += new; D["checked"] = now.isoformat(); D["seen"] = seen
    D["note"] = None if seen else "No automatic prices are posted for this event yet."
    save(D)                                           # logged before it's sent, so an alert can never go out untracked
    pl = sorted([p for p in new if p["kind"] == "play"], key=lambda p: -p["e"])
    print(f"market: {seen} prices, {junk} too thin to use, {len(new)} logged ({len(pl)} plays), {len(pend)} waiting for confirmation")
    if pl:
        send(f"🟢 **{ev['name']}**: {len(pl)} new play{'s' if len(pl) > 1 else ''}, all logged in the tracker",
             [f"**{p['names'][p['pick']]} {amtxt(p['odds'])}** · {label(p)} · EV {100*p['e']:+.0f}% · your books: {amtxt(p['at'])} or better{' · ⚠ check news' if p['e'] > (.4 if p['m'] in ('tm','rm','b3') else 1) else ''}" for p in pl], link, discord)


def espn_value(p, R):
    """Fallback grading from the scores, if Kalshi hasn't settled three days after the event."""
    P = R["players"]; me = P.get(p["pick"]); S = [P.get(i) for i in p["ids"]]
    if any(x is None for x in S): return None
    tot = lambda x, k: sum(x["s"][:k]) if all(v is not None for v in x["s"][:k]) else None
    if me["s"][0] is None: return p["cost"]           # never teed off: money back
    m = p["m"]
    if m in ("rm", "b3", "frl"):
        r = p["r"] or 1; f = [x["s"][r - 1] for x in (P.values() if m == "frl" else S)]; f = [v for v in f if v is not None]; a = me["s"][r - 1]
        if a is None or a != min(f): return 0.0
        n = f.count(a); return 1 / n if n == 1 or m != "rm" else None
    cr = R.get("cut_round") or 0; made = lambda x: not cr or (len(x["s"]) > cr and x["s"][cr] is not None)
    if m in ("cut", "miss"): return float(made(me) == (m == "cut"))
    if m == "tm":
        o = [x for x in S if x is not me][0]
        if made(me) != made(o): return float(made(me))
        k = 4 if made(me) else cr; a, b = tot(me, k), tot(o, k)
        return None if a is None or b is None or a == b else float(a < b)
    a = tot(me, 4)
    if a is None: return 0.0
    if m == "win": return float(me["o"] == 1)
    f = sorted(x for x in (tot(v, 4) for v in P.values()) if x is not None); return float(a <= f[min(int(m[1:]), len(f)) - 1])


def grade(discord, now, link=""):
    D = load(); op = [p for p in D["plays"] if "u" not in p and (not p.get("lock") or datetime.fromisoformat(p["lock"]) < now)]
    if not op: return
    tks = sorted({p["tk"] for p in op}); S = {}
    try:
        for i in range(0, len(tks), 40):
            for x in get("/markets", tickers=",".join(tks[i:i + 40]), limit=1000).get("markets") or []:
                v = num(x, "settlement_value_dollars")
                res = str(x.get("result") or "").lower()
                if x.get("status") in ("settled", "finalized", "determined") or res in ("yes", "no"):
                    v = v if v is not None else 1.0 if res == "yes" else 0.0 if res == "no" else None
                    if v is not None: S[x["ticker"]] = v
    except Exception as e:
        print("market: settlements unavailable", type(e).__name__, e)
    done = set()
    for p in op:
        v = S.get(p["tk"]); src = "kalshi"
        if v is not None and p["side"] == "no": v = 1 - v
        if v is None:
            f = DATA / "results" / f"{p['ev']}.json"
            if (now - datetime.fromisoformat(p["start"])).days >= 7 and f.exists():
                R = json.load(open(f))
                if R["state"] == "post":
                    v = espn_value(p, R); src = "scores"
                    v = p["cost"] if v is None else v      # a tie or a missing score: money back
        if v is not None:
            p.update(v=round(v, 4), u=round(v / p["cost"] - 1, 4), src=src, graded=now.isoformat()); done.add(p["ev"])
    if not done: return
    save(D); print("market: graded", len([p for p in op if "u" in p]), "bets")
    for ev in done:
        a = [p for p in D["plays"] if p["ev"] == ev and p["kind"] == "play"]
        if a and all("u" in p for p in a) and ev not in D.setdefault("recap", []):
            T = [p for p in D["plays"] if p["kind"] == "play" and "u" in p]; u, U = sum(p["u"] for p in a), sum(p["u"] for p in T)
            best = sorted(a, key=lambda p: -p["u"])[:3]
            discord(f"📊 **{a[0]['evn']}** tracker: {len(a)} plays, {sum(p['u'] > 0 for p in a)} won, **{u:+.1f}u** (ROI {100*u/len(a):+.0f}%)\nBest: " + ", ".join(f"{p['names'][p['pick']]} {NAME[p['m']]} {p['u']:+.1f}u" for p in best) + f"\nAll events: {len(T)} plays, {U:+.1f}u (ROI {100*U/len(T):+.1f}%){link}")
            D["recap"].append(ev); save(D)
