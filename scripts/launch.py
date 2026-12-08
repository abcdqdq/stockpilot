"""User-invoked launcher: reuse a healthy local instance, otherwise run one server."""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def healthy(url):
    try:
        with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
            return json.load(response).get("version") == "1.0.0"
    except Exception:
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    os.chdir(ROOT)
    url = "http://127.0.0.1:" + str(args.port)
    if healthy(url):
        print("StockPilot already running: " + url)
        if not args.no_browser:
            webbrowser.open(url)
        sys.exit(0)
    if not (ROOT / "frontend/dist/index.html").exists():
        raise SystemExit("Build the UI first: cd frontend && npm ci && npm run build")
    if not args.no_browser:
        def open_when_ready():
            for _ in range(60):
                if healthy(url):
                    webbrowser.open(url)
                    return
                time.sleep(.5)
        threading.Thread(target=open_when_ready, daemon=True).start()
    import uvicorn
    print("StockPilot: " + url + "\nKeep this window open. Ctrl+C stops the local service.")
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port)
