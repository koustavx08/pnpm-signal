from fastapi.testclient import TestClient

from signal_core.api import create_app
from signal_core.market import SyntheticSource


def test_price_history_is_aligned_labelled_and_limited_to_the_universe():
    c = TestClient(create_app(source=SyntheticSource()))
    r = c.get("/api/prices/TCS.NS").json()
    assert r["source"] == "synthetic-demo" and len(r["dates"]) == len(r["close"]) == len(r["index"]) > 100
    assert c.get("/api/prices/NOPE.NS").status_code == 404
