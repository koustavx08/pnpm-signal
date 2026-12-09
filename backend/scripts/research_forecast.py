"""Forecast research: does ANY model beat a coin flip out of sample? Honest walk-forward evaluation.

Panel: Nifty 50 constituents, ~10 years daily. Target: beats the cross-sectional MEDIAN stock over the
next 20 trading days (removes market-wide moves). Features: price/volume signals, ranked per date.
Evaluation: 5 expanding-window walk-forward folds, purged by the label horizon. Writes forecast_report.json.
    python scripts/research_forecast.py
"""

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signal_core.universe import SECTOR, TICKERS

warnings.filterwarnings("ignore")
H = 20
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "panel10y.pkl"
OUT = Path(__file__).resolve().parents[1] / "forecast_report.json"


def load():
    if CACHE.exists():
        return pd.read_pickle(CACHE)
    raw = yf.download(TICKERS + ["^NSEI"], period="10y", auto_adjust=True, progress=False, group_by="column")
    CACHE.parent.mkdir(exist_ok=True)
    raw.to_pickle(CACHE)
    return raw


def build(raw):
    close, vol = raw["Close"], raw["Volume"]
    idx = close["^NSEI"]
    stocks = [t for t in TICKERS if t in close and close[t].notna().sum() > 800]
    feats = {}
    for t in stocks:
        p, v = close[t], vol[t]
        r = p.pct_change()
        f = pd.DataFrame(index=close.index)
        for n in (5, 21, 63, 126):
            f[f"mom_{n}"] = p.pct_change(n)
            f[f"exmom_{n}"] = p.pct_change(n) - idx.pct_change(n)
        f["vol_63"] = r.rolling(63).std()
        f["vol_ratio"] = r.rolling(21).std() / r.rolling(63).std()
        f["dd_252"] = p / p.rolling(252, min_periods=126).max() - 1
        f["trend"] = p.rolling(50).mean() / p.rolling(200, min_periods=126).mean() - 1
        f["volu_ratio"] = v.rolling(21).mean() / v.rolling(126).mean()
        f["rev_5"] = -p.pct_change(5)
        fwd = p.shift(-H) / p - 1
        f["fwd"] = fwd
        f["ticker"] = t
        f["sector"] = SECTOR.get(t, "Other")
        feats[t] = f
    df = pd.concat(feats.values()).replace([np.inf, -np.inf], np.nan)
    df.index.name = "date"
    df = df.reset_index()
    cols = [c for c in df.columns if c not in {"date", "fwd", "ticker", "sector"}]
    # sector-relative momentum, then rank every feature within each date (cross-sectional)
    df["sec_rel_mom_63"] = df["exmom_63"] - df.groupby(["date", "sector"])["exmom_63"].transform("mean")
    cols.append("sec_rel_mom_63")
    for c in cols:
        df[c] = df.groupby("date")[c].rank(pct=True) - 0.5
    med = df.groupby("date")["fwd"].transform("median")
    df["y"] = (df["fwd"] > med).astype(float).where(df["fwd"].notna())
    df = df.dropna(subset=cols + ["y"])
    return df[df["date"].dt.dayofweek == 0], cols  # weekly sampling keeps rows near-independent


def folds(dates, k=5, first=0.4):
    u = np.array(sorted(dates.unique()))
    cuts = [int(len(u) * (first + (1 - first) * j / k)) for j in range(k + 1)]
    for a, b in zip(cuts[:-1], cuts[1:]):
        yield u[: max(0, a - 1)], u[a:b]  # one-step purge handled below via gap


def evaluate(df, cols, make):
    res = []
    for _train_dates, test_dates in folds(df["date"]):
        gap = pd.Timestamp(test_dates[0]) - pd.Timedelta(days=int(H * 1.5))  # purge: labels look H days ahead
        tr = df[df["date"] <= gap]
        te = df[df["date"].isin(test_dates)]
        m = make()
        m.fit(tr[cols], tr["y"])
        p = np.clip(0.5 + 0.5 * (m.predict_proba(te[cols])[:, 1] - 0.5), 0.35, 0.65)
        y = te["y"].to_numpy()
        res.append(
            {
                "n": len(te),
                "auc": float(roc_auc_score(y, p)),
                "brier": float(np.mean((p - y) ** 2)),
                "brier_const": float(np.mean((0.5 - y) ** 2)),
                "test_start": str(pd.Timestamp(test_dates[0]).date()),
            }
        )
    return res


def reliability(df, cols, make):
    tr_dates = sorted(df["date"].unique())
    cut = tr_dates[int(len(tr_dates) * 0.7)]
    tr, te = df[df["date"] <= cut - pd.Timedelta(days=30)], df[df["date"] > cut]
    m = make()
    m.fit(tr[cols], tr["y"])
    p = m.predict_proba(te[cols])[:, 1]
    bins = pd.cut(p, [0, 0.45, 0.48, 0.5, 0.52, 0.55, 1])
    t = (
        pd.DataFrame({"p": p, "y": te["y"].to_numpy(), "b": bins})
        .groupby("b", observed=True)
        .agg(n=("y", "size"), predicted=("p", "mean"), actual=("y", "mean"))
    )
    return [
        {"bin": str(i), "n": int(r.n), "predicted": round(float(r.predicted), 3), "actual": round(float(r.actual), 3)}
        for i, r in t.iterrows()
    ]


MODELS = {
    "logistic": lambda: Pipeline([("s", StandardScaler()), ("m", LogisticRegression(C=0.05, max_iter=1000))]),
    "gradient_boosting": lambda: HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.03, max_iter=150, l2_regularization=5.0, random_state=0
    ),
}

if __name__ == "__main__":
    raw = load()
    df, cols = build(raw)
    print(f"{df['ticker'].nunique()} stocks, {len(df)} weekly rows, {df['date'].min().date()} to {df['date'].max().date()}")
    report = {
        "target": f"beats the median Nifty 50 stock over {H} trading days",
        "rows": len(df),
        "stocks": int(df["ticker"].nunique()),
        "models": {},
    }
    for name, mk in MODELS.items():
        fo = evaluate(df, cols, mk)
        aucs = [f["auc"] for f in fo]
        wins = sum(f["brier"] < f["brier_const"] for f in fo)
        summary = {
            "folds": fo,
            "auc_mean": round(float(np.mean(aucs)), 4),
            "auc_std": round(float(np.std(aucs)), 4),
            "folds_beating_coin_flip": f"{wins}/{len(fo)}",
            "reliability": reliability(df, cols, mk),
        }
        summary["verdict"] = "predictive skill" if np.mean(aucs) > 0.525 and wins >= 4 else "no reliable skill"
        report["models"][name] = summary
        print(
            name,
            "AUC",
            summary["auc_mean"],
            "+/-",
            summary["auc_std"],
            "beats 50% in",
            summary["folds_beating_coin_flip"],
            "->",
            summary["verdict"],
        )
    report["conclusion"] = (
        "A model is only switched on when it beats a constant 50% forecast in at least 4 of 5 walk-forward folds with mean AUC above 0.525. "  # noqa: E501
        "Otherwise the desk abstains: forecasts stay near 50% and move only on verified evidence."
    )
    OUT.write_text(json.dumps(report, indent=1))
    print("wrote", OUT)
