"""Print a new server signing key for SIGNAL_SIGNING_KEY. Treat the output as a secret."""

import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signal_core import pqc

public, secret = pqc.keypair()
print(base64.b64encode(public + secret).decode("ascii"))
