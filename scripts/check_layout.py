"""Stop early with one clear line if a file didn't make it into the repo."""
import sys
from common import ROOT
NEED = ["index.html", "requirements.txt", "data/history.parquet", "data/courses.csv", "data/production.json", "data/sg_baseline.csv", "scripts/build_rounds.py",
        "scripts/courses.py", "scripts/espn.py", "scripts/live_build.py", "scripts/live_update.py", "scripts/market.py", "scripts/ratings.py"]
miss = [f for f in NEED if not (ROOT / f).exists()]
if miss:
    sys.exit("STOPPED: missing from the repo: " + ", ".join(miss) + ". Upload it into that folder.")
if (ROOT / "data/history.parquet").stat().st_size < 3_000_000:
    sys.exit("STOPPED: data/history.parquet looks cut off. Upload it again.")
if "n_tot" not in (ROOT / "scripts/ratings.py").read_text():
    sys.exit("STOPPED: scripts/ratings.py is the old version. Upload the new one.")
if "data/plays.json" not in (ROOT / "index.html").read_text():
    sys.exit("STOPPED: index.html is the old version. Upload the new one.")
print("layout ok")
