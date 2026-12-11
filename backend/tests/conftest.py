import os

# keep tests from writing bets and a signing key into backend/.cache
os.environ.setdefault("SIGNAL_BETS_DB", ":memory:")
