"""Container HEALTHCHECK: GET /health on the port the app listens on."""

import os
import sys
import urllib.request

port = os.environ.get("PORT", "7860")
try:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=4) as response:
        sys.exit(0 if response.status == 200 else 1)
except Exception:
    sys.exit(1)
