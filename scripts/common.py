import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = Path(os.environ.get("PGA_RAW_DIR", DATA / "raw"))
REPORTS = ROOT / "reports"
SEASONS = range(2004, 2027)
SHOT_SEASONS = range(2012, 2027)
BASE = "https://github.com/array-carpenter/golfastr/releases/download"
