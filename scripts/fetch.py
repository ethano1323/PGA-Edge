"""Download the free data files (golfastr GitHub releases). Files already present are kept."""
import sys, time, urllib.request
from common import RAW, SEASONS, SHOT_SEASONS, BASE

# LIV / DP World rounds (from ESPN) and hourly weather history (from Open-Meteo), collected by a public repo
X = "https://raw.githubusercontent.com/jobro329/golf-ext-data/HEAD/data/"
EXT = {"rounds_ext.csv": X + "rounds_ext.csv", "weather_history.csv": X + "weather/history_hourly.csv"}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    want = [f"holes/holes_{y}" for y in SEASONS] + ["ids/event_ids", "ids/player_ids"]
    want += [f"{t}/{t}_{y}" for t in ("shots", "tee_times", "course_setup") for y in SHOT_SEASONS]
    for w in want:
        p = RAW / (w.split("/")[1] + ".rds")
        if p.exists() and p.stat().st_size > 1000:
            continue
        for k in range(4):
            try:
                tmp = p.with_suffix(".part")
                urllib.request.urlretrieve(f"{BASE}/{w}.rds", tmp)
                tmp.rename(p); print("got", p.name, flush=True); break
            except Exception as e:
                err = e; time.sleep(5 * (k + 1))
        else:
            sys.exit(f"STOPPED: could not download {w}.rds ({err}). Run the workflow again.")
    for name, url in EXT.items():
        if not (RAW / name).exists():
            try:
                urllib.request.urlretrieve(url, RAW / name); print("got", name)
            except Exception as e:
                sys.exit(f"STOPPED: {name} is not available ({e}). The repo that hosts it may have moved; send Claude this line.")
    print("all files present:", len(want) + len(EXT))

if __name__ == "__main__":
    main()
