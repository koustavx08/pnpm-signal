"""Custom ML forecast model: P(stock beats the Nifty over the next 20 trading days).

A deliberately small, regularised logistic regression on point-in-time features,
trained on a panel of NSE stocks, validated with a purged chronological split.
Equities are close to efficient, so predictions are shrunk toward 0.5 and bounded
to [0.35, 0.65]. The model is only `trusted` if it beats a constant 0.5 forecaster
on held-out data; otherwise the desk falls back to the transparent heuristic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

HORIZON = 20
FEATURES = ["ex_mom_21", "ex_mom_63", "ex_mom_126", "vol_63", "vol_ratio", "dd_252", "trend_50_200"]


def feature_frame(p: pd.Series, i: pd.Series) -> pd.DataFrame:
    df = pd.concat([p, i], axis=1, keys=["p", "i"]).dropna()
    p, i = df["p"], df["i"]
    r = p.pct_change()
    f = pd.DataFrame(index=df.index)
    for n in (21, 63, 126):
        f[f"ex_mom_{n}"] = p.pct_change(n) - i.pct_change(n)
    f["vol_63"] = r.rolling(63).std() * np.sqrt(252)
    f["vol_ratio"] = r.rolling(21).std() / r.rolling(63).std()
    f["dd_252"] = p / p.rolling(252, min_periods=126).max() - 1
    f["trend_50_200"] = p.rolling(50).mean() / p.rolling(200, min_periods=126).mean() - 1
    return f[FEATURES].replace([np.inf, -np.inf], np.nan)


def labels(p: pd.Series, i: pd.Series, h: int = HORIZON) -> pd.Series:
    df = pd.concat([p, i], axis=1, keys=["p", "i"]).dropna()
    fwd = (df["p"].shift(-h) / df["p"] - 1) - (df["i"].shift(-h) / df["i"] - 1)
    return (fwd > 0).astype(float).where(fwd.notna())


def build_dataset(panel: dict[str, pd.Series], index: pd.Series, stride: int = 5) -> pd.DataFrame:
    rows = []
    for t, s in panel.items():
        f, y = feature_frame(s, index), labels(s, index)
        d = f.join(y.rename("y")).dropna().iloc[::stride]
        d["ticker"] = t
        rows.append(d)
    if not rows:
        return pd.DataFrame(columns=FEATURES + ["y", "ticker"])
    out = pd.concat(rows)
    out.index.name = "date"
    return out.sort_index()


class MLBaseline:
    def __init__(self, shrink: float = 0.5, C: float = 0.1) -> None:
        self.shrink = shrink
        self.pipe = Pipeline([("scale", StandardScaler()), ("lr", LogisticRegression(C=C, max_iter=1000))])
        self.report: dict = {"n_train": 0}
        self.trusted = False
        self.fitted = False

    def _shrunk(self, raw: np.ndarray) -> np.ndarray:
        return np.clip(0.5 + self.shrink * (raw - 0.5), 0.35, 0.65)

    def fit(self, panel: dict[str, pd.Series], index: pd.Series, test_frac: float = 0.3) -> dict:
        ds = build_dataset(panel, index)
        if len(ds) < 200 or ds["y"].nunique() < 2:
            self.report = {"error": "not enough data", "n": len(ds)}
            return self.report
        dates = ds.index.unique().sort_values()
        cutoff = dates[int(len(dates) * (1 - test_frac))]
        purge = cutoff - pd.tseries.offsets.BDay(HORIZON)  # labels look HORIZON days ahead: no leakage
        tr, te = ds[ds.index <= purge], ds[ds.index > cutoff]
        if len(tr) < 100 or len(te) < 50 or tr["y"].nunique() < 2 or te["y"].nunique() < 2:
            self.report = {"error": "split too small", "n_train": len(tr), "n_test": len(te)}
            return self.report
        self.pipe.fit(tr[FEATURES], tr["y"])
        p_te = self._shrunk(self.pipe.predict_proba(te[FEATURES])[:, 1])
        y = te["y"].to_numpy()
        brier = float(np.mean((p_te - y) ** 2))
        brier_const = float(np.mean((0.5 - y) ** 2))
        auc = float(roc_auc_score(y, p_te))
        self.report = {
            "n_train": len(tr),
            "n_test": len(te),
            "tickers": len(panel),
            "train_end": str(purge.date()),
            "test_start": str(cutoff.date()),
            "brier": round(brier, 4),
            "brier_const_0.5": round(brier_const, 4),
            "auc": round(auc, 3),
            "beats_baseline": brier < brier_const and auc > 0.52,
        }
        self.trusted = bool(self.report["beats_baseline"])
        # refit on everything for deployment; the held-out report above remains the honest estimate
        self.pipe.fit(ds[FEATURES], ds["y"])
        self.fitted = True
        return self.report

    def predict(self, p: pd.Series, i: pd.Series) -> float | None:
        if not self.fitted:
            return None
        f = feature_frame(p, i).iloc[[-1]]
        if f.isna().any(axis=None):
            return None
        return float(self._shrunk(self.pipe.predict_proba(f[FEATURES])[:, 1])[0])

    def save(self, path: str) -> None:
        import joblib

        joblib.dump({"pipe": self.pipe, "report": self.report, "trusted": self.trusted, "shrink": self.shrink}, path)

    @classmethod
    def load(cls, path: str) -> MLBaseline:
        import joblib

        d = joblib.load(path)
        m = cls(shrink=d["shrink"])
        m.pipe, m.report, m.trusted, m.fitted = d["pipe"], d["report"], d["trusted"], True
        return m
