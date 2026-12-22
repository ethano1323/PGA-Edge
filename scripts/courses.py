"""Match ESPN's course names to the course table (history, course fit, coordinates)."""
import difflib
import json
import os
import re
import urllib.parse
import urllib.request
import pandas as pd
from common import DATA

STOP = r"\b(the|golf|club|course|country|resort|and|at|cc|gc|g|gcc|links|national|of|stadium|championship|&|spa)\b"
ALIAS = {"nicklaus tournament": "233", "pete dye stadium": "704", "pga west stadium": "704"}


def norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    return " ".join(re.sub(STOP, " ", s).split())


def table():
    t = pd.read_csv(DATA / "courses.csv", dtype={"course_id": str})
    return t.sort_values("last_season", ascending=False)


def match(name, t=None):
    """Newest course_id whose name matches, or None."""
    t = table() if t is None else t
    low = re.sub(r"[^a-z0-9 ]", " ", str(name).lower())
    for k, v in ALIAS.items():
        if k in low:
            return v
    n = norm(name)
    if not n:
        return None
    best = (0, None)
    a = set(n.split())
    for r in t.itertuples():
        m = norm(r.course_name)
        b = set(m.split())
        if not b:
            continue
        for w in ("north", "south", "east", "west", "seaside", "plantation", "blue", "black"):   # different course, same club
            if (w in a) != (w in b) and (w in b or w in a) and a - {w} == b - {w} and w not in ("blue", "black"):
                break
        else:
            s = max(difflib.SequenceMatcher(None, n, m).ratio(), len(a & b) / max(1, len(a | b)))
            if a <= b or b <= a:
                s = max(s, 0.8 + 0.1 * len(a & b) / max(len(a), len(b)))
            if s > best[0] + 1e-9:
                best = (s, r.course_id)
    return best[1] if best[0] >= 0.75 else None


def geocode(city, state, country):
    """Coordinates of the town when the course isn't in the table (Open-Meteo, free)."""
    if not city or os.environ.get("ESPN_MOCK_DIR"):
        return None
    try:
        q = urllib.parse.urlencode(dict(name=city, count=10))
        with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{q}", timeout=20) as r:
            res = json.loads(r.read().decode()).get("results") or []
        s = str(state or "").lower()
        for g in res:
            if s and (s == str(g.get("admin1", "")).lower()):
                return g["latitude"], g["longitude"]
        us = [g for g in res if g.get("country_code") == "US"] if str(country).upper() in ("USA", "UNITED STATES") else res
        return (us[0]["latitude"], us[0]["longitude"]) if us else None
    except Exception:
        return None
