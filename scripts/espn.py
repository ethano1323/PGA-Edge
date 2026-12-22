"""ESPN's public golf data: calendar, field, tee times, scores. No key needed.

Two endpoints are read, because each has something the other lacks:
  leaderboard  field, status (cut / WD), next tee time, start hole, course, cut rule
  scoreboard   every round's score and tee time, playoff order
ESPN_MOCK_DIR=<folder> reads saved files instead (tests)."""
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
      "Accept": "application/json"}
SKIP = re.compile(r"zurich|team|match play|stableford|barracuda|ryder|presidents|q-school|grant thornton|hero world|skins|showdown|hero cup|shootout", re.I)
OFFSET = {"EST": -5, "EDT": -4, "CST": -6, "CDT": -5, "MST": -7, "MDT": -6, "PST": -8, "PDT": -7, "HST": -10, "AKST": -9, "AKDT": -8,
          "AST": -4, "ADT": -3, "GMT": 0, "UTC": 0, "BST": 1, "IST": 1, "WEST": 1, "WET": 0, "CET": 1, "CEST": 2, "JST": 9, "KST": 9, "SGT": 8}


def get(url, tries=3):
    mock = os.environ.get("ESPN_MOCK_DIR")
    if mock:
        m = re.search(r"event=(\d+)", url)
        name = ("leaderboard_" if "leaderboard" in url else "event_") + m.group(1) if m else re.search(r"golf/(\w+)/scoreboard", url).group(1) + "_cal"
        p = os.path.join(mock, name + ".json")
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        return json.load(open(p))
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            err = e
            time.sleep(2 * (k + 1))
    raise err


def when(s):
    """'2026-02-05T18:15Z' or 'Thu Feb 05 10:15:00 PST 2026' -> aware UTC datetime, else None."""
    if not s:
        return None
    s = str(s)
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    m = re.match(r"\w{3} (\w{3} \d{1,2} \d\d:\d\d:\d\d) ([A-Z]{3,4}) (\d{4})", s)
    if m and m.group(2) in OFFSET:
        d = datetime.strptime(f"{m.group(1)} {m.group(3)}", "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)
        return datetime.fromtimestamp(d.timestamp() - OFFSET[m.group(2)] * 3600, timezone.utc)
    return None


def calendar(tour, year):
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/golf/{tour}/scoreboard?dates={year}")
    out = []
    for lg in d.get("leagues", []):
        for c in lg.get("calendar", []):
            if isinstance(c, dict):
                i = str(c.get("id") or (c.get("event") or {}).get("id") or "")
                a, b = when(c.get("startDate")), when(c.get("endDate"))
                if i and a:
                    out.append(dict(id=i, name=c.get("label") or c.get("name") or "", start=a, end=b or a, tour=tour))
    return out


def _find(d, eid):
    ev = [e for e in d.get("events", []) if str(e.get("id")) == str(eid)] if "events" in d else ([d] if str(d.get("id")) == str(eid) else [])
    if not ev:
        raise ValueError(f"ESPN did not return event {eid}")
    return ev[0]


def _par(s):
    s = str(s or "").strip().upper()
    return 0 if s == "E" else int(s) if re.match(r"^[+-]?\d+$", s) else None


def _status(c):
    st = c.get("status") or {}
    t = st.get("type") or {}
    raw = " ".join(str(x) for x in (t.get("name"), t.get("description"), t.get("shortDetail"), st.get("displayValue"),
                                    (st.get("position") or {}).get("displayName"))).upper()
    if re.search(r"WITHDR|\bWD\b|\bW/D\b", raw): return "WD"
    if re.search(r"DISQ|\bDQ\b", raw): return "DQ"
    if re.search(r"\bMDF\b", raw): return "MDF"
    if re.search(r"\bCUT\b|_CUT", raw): return "CUT"
    return ""


def _competitors(ev):
    """Rounds, tee times and order for each golfer from either endpoint."""
    out = {}
    comp = (ev.get("competitions") or [{}])[0]
    for c in comp.get("competitors", []):
        a = c.get("athlete") or {}
        pid = str(c.get("id") or a.get("id") or "")
        name = a.get("displayName") or a.get("fullName")
        if not pid or not name:
            continue
        st = c.get("status") or {}
        p = out.setdefault(pid, dict(id=pid, name=name, scores={}, par={}, thru={}, tee={}, start={}, status=_status(c),
                                     order=c.get("order") or c.get("sortOrder")))
        cur = st.get("period")
        for ls in c.get("linescores") or []:
            k = ls.get("period")
            if k not in (1, 2, 3, 4):
                continue
            h = ls.get("linescores") or []
            v = ls.get("value")
            done = len(h) == 18 or (not h and v and 54 < v < 100 and ((cur and k < cur) or st.get("thru") == 18 or _state(ev) == "post"
                                                                     or (ls.get("inScore") and ls.get("outScore"))))
            if done and v and 54 < v < 100:
                p["scores"][k] = int(v)
                q = _par(ls.get("displayValue"))
                if q is not None:
                    p["par"][k] = int(v) - q
            elif h:
                p["thru"][k] = len(h)
            if h:
                p["start"][k] = 10 if h[0].get("period") == 10 else 1
            t = when(ls.get("teeTime"))
            if not t:
                for cat in ((ls.get("statistics") or {}).get("categories") or []):
                    for s in cat.get("stats") or []:
                        t = t or when(s.get("displayValue") if ":" in str(s.get("displayValue")) else None)
            if t:
                p["tee"][k] = t
        if st.get("teeTime"):
            k = int(cur or 1)
            t = when(st["teeTime"])
            if t and k in (1, 2, 3, 4):
                p["tee"].setdefault(k, t)
                if st.get("startHole"):
                    p["start"].setdefault(k, int(st["startHole"]))
                if 0 < (st.get("thru") or 0) < 18:
                    p["thru"].setdefault(k, int(st["thru"]))
    if any(1 in p["start"] or 2 in p["start"] for p in out.values()) and len({p["start"].get(1) for p in out.values()} - {None}) != 1:
        for p in out.values():              # two-tee starts swap sides between rounds 1 and 2
            for x, y in ((1, 2), (2, 1)):
                if x in p["start"] and y not in p["start"]:
                    p["start"][y] = 11 - p["start"][x]
    return out


def _state(ev):
    comp = (ev.get("competitions") or [{}])[0]
    for s in (ev.get("status"), comp.get("status")):
        v = ((s or {}).get("type") or {}).get("state")
        if v:
            return v
    return "pre"


def event(tour, eid):
    """One event, both endpoints merged. Works if either one answers."""
    urls = (f"https://site.web.api.espn.com/apis/site/v2/sports/golf/leaderboard?league={tour}&event={eid}",
            f"https://site.api.espn.com/apis/site/v2/sports/golf/{tour}/scoreboard?event={eid}")
    evs, notes = [], []
    for u in urls:
        try:
            evs.append(_find(get(u), eid))
        except Exception as e:
            notes.append(f"{'leaderboard' if 'leaderboard' in u else 'scoreboard'}: {type(e).__name__} {e}")
    if not evs:
        raise RuntimeError("; ".join(notes))
    P = {}
    for ev in evs:
        for pid, p in _competitors(ev).items():
            q = P.setdefault(pid, p)
            if q is not p:
                for f in ("scores", "par", "thru", "tee", "start"):
                    for k, v in p[f].items():
                        q[f].setdefault(k, v)
                q["status"] = q["status"] or p["status"]
                q["order"] = q["order"] or p["order"]
    e = evs[0]
    comp = (e.get("competitions") or [{}])[0]
    courses = next((x.get("courses") for x in evs if x.get("courses")), None) or []
    tn = next((x.get("tournament") for x in evs if x.get("tournament")), None) or {}
    states = [_state(x) for x in evs]
    st = "post" if "post" in states else "in" if "in" in states else "pre"
    detail = ((comp.get("status") or {}).get("type") or {}).get("detail") or ""
    return dict(id=str(eid), tour=tour, name=e.get("name") or e.get("shortName"), start=when(e.get("date")), end=when(e.get("endDate")),
                state=st, detail=detail, players=P, notes=notes, major=bool(tn.get("major")),
                cut_round=tn.get("cutRound"), cut_count=tn.get("cutCount"),
                courses=[dict(name=c.get("name"), yards=c.get("totalYards"), par=c.get("shotsToPar"), host=bool(c.get("host")),
                              city=(c.get("address") or {}).get("city"), state=(c.get("address") or {}).get("state"),
                              country=(c.get("address") or {}).get("country")) for c in courses])


def rounds_table(e):
    """Finished rounds as rows for the ratings (used when the shot-level file isn't out yet, and for LIV / DP World)."""
    return [dict(year=e["start"].year, tournament_id=e["id"], tournament_name=e["name"], player_id=p["id"], player_name=p["name"],
                 round=k, score=float(v), par=float(p["par"].get(k, 72)), start_date=e["start"].strftime("%Y-%m-%d"), tour=e["tour"])
            for p in e["players"].values() for k, v in p["scores"].items()]
