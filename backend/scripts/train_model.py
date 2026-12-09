"""Train the ML baseline on real NSE history and print the honest held-out report.

Usage: python scripts/train_model.py [out_path]
"""

import json
import sys

from signal_core.market import INDEX_TICKER, YFinanceSource
from signal_core.ml import MLBaseline
from signal_core.universe import UNIVERSE

src = YFinanceSource(period="5y")
index = src.history(INDEX_TICKER)
panel = {}
for t in UNIVERSE.values():
    try:
        panel[t] = src.history(t)
    except Exception as e:
        print(f"skip {t}: {e}")
m = MLBaseline()
report = m.fit(panel, index)
print(json.dumps(report, indent=2))
out = sys.argv[1] if len(sys.argv) > 1 else "model.joblib"
m.save(out)
print("saved", out, "| trusted:", m.trusted)
