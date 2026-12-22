import os
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = Path(os.environ.get("PGA_RAW_DIR", DATA / "raw"))
REPORTS = ROOT / "reports"
NOW_YEAR = max(2026, datetime.now(timezone.utc).year)
LAST_FULL = 2026            # newest season the factor test uses
SEASONS = range(2004, LAST_FULL + 1)
SHOT_SEASONS = range(2012, LAST_FULL + 1)
BASE = "https://github.com/array-carpenter/golfastr/releases/download"
