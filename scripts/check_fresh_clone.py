"""Check that the app runs from a fresh clone: only the files git would ship, no local caches.

1. Copies the repository's files to a temporary folder: everything tracked by git plus new files that are not
   ignored (`git ls-files --cached --others --exclude-standard`), i.e. what a commit would contain. Ignored files
   such as data/prices.csv, data/app_prices.csv and .venv/ are left out.
2. In a separate Python process started in that folder (so the copy's own src/ and app/ are imported), runs the app
   with streamlit's AppTest: every portfolio through every tab, plus one backtest each, with yfinance.download
   disabled; the app must seed data/app_prices.csv from the committed data/seed_prices.csv.
3. Starts `streamlit run app/app.py` headless from the copy, waits for /_stcore/health and checks the log.

Run:  .venv/Scripts/python.exe scripts/check_fresh_clone.py   (exit code 0 = all checks passed)
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DRIVER = r'''
import json, sys
import yfinance
def _no_network(*a, **k):
    raise RuntimeError("fresh-clone check: downloads are disabled")
yfinance.download = _no_network
from streamlit.testing.v1 import AppTest
out = {"problems": [], "visited": 0}
at = AppTest.from_file("app/app.py", default_timeout=180)
at.run()
for choice in ["GMVP", "Mean-variance", "Minimum-norm"]:
    at.radio(key="portfolio").set_value(choice).run()
    for tab in ["Weights", "Risk and return", "Charts", "Data", "Backtest"]:
        at.session_state["main_tab"] = tab
        at.run()
        if tab == "Backtest":
            at.button(key="bt_run").click().run()
        out["visited"] += 1
        if at.exception or at.error:
            out["problems"].append([choice, tab, [e.value[:300] for e in at.exception], [e.value for e in at.error]])
import portfolio
out["portfolio_file"] = portfolio.__file__
print("RESULT " + json.dumps(out))
'''


def shipped_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT,
                         capture_output=True, check=True).stdout.decode("utf-8")
    return [f for f in out.split("\0") if f and (ROOT / f).is_file()]


def copy_shipped(dest):
    files = shipped_files()
    for f in files:
        target = Path(dest) / f
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, target)
    return files


def clean_env():
    env = dict(os.environ)
    env.pop("PORTFOLIO_APP_CACHE", None)                    # the app must find its own cache in the copy
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_apptest(dest, python=sys.executable):
    """Drive the copied app with AppTest in a fresh process; returns the driver's result dict."""
    proc = subprocess.run([python, "-c", DRIVER], cwd=dest, env=clean_env(), capture_output=True, text=True,
                          timeout=900)
    line = next((l for l in proc.stdout.splitlines() if l.startswith("RESULT ")), None)
    if line is None:
        raise RuntimeError(f"AppTest driver failed (exit {proc.returncode}):\n{proc.stdout[-2000:]}\n"
                           f"{proc.stderr[-2000:]}")
    return json.loads(line[len("RESULT "):])


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_server(dest, python=sys.executable, wait=60):
    """Start `streamlit run app/app.py` headless from the copy; returns (healthy, log text)."""
    port = _free_port()
    log_path = Path(dest) / "streamlit.log"
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen([python, "-m", "streamlit", "run", "app/app.py", "--server.headless", "true",
                                 "--server.port", str(port), "--browser.gatherUsageStats", "false"],
                                cwd=dest, env=clean_env(), stdout=log, stderr=subprocess.STDOUT)
        healthy = False
        try:
            for _ in range(wait):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as r:
                        healthy = r.read().decode().strip() == "ok"
                except OSError:
                    pass
                if healthy:
                    break
                time.sleep(1)
            time.sleep(1)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
    return healthy, log_path.read_text(encoding="utf-8", errors="replace")


def main():
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        files = copy_shipped(tmp)
        dest = Path(tmp)
        absent = [p for p in ["data/prices.csv", "data/app_prices.csv", ".venv"] if (dest / p).exists()]
        print(f"copied {len(files)} files; not shipped (as intended): data/prices.csv, data/app_prices.csv, .venv"
              + (f"  ** but found {absent}" if absent else ""))
        res = run_apptest(dest)
        seeded = (dest / "data" / "app_prices.csv").read_bytes() == (dest / "data" / "seed_prices.csv").read_bytes()
        from_copy = Path(res["portfolio_file"]).resolve().is_relative_to(dest.resolve())
        print(f"AppTest: {res['visited']} portfolio x tab visits (with one backtest each), problems: {res['problems']}")
        print(f"library imported from the copy: {from_copy}; app cache seeded from data/seed_prices.csv: {seeded}")
        healthy, log = run_server(dest)
        bad = [l for l in log.splitlines() if any(w in l for w in ("Error", "Traceback", "Exception", "Warning"))]
        print(f"streamlit run from the copy: health ok = {healthy}; problem lines in the log: {bad}")
    ok = not absent and not res["problems"] and seeded and from_copy and healthy and not bad
    print(f"fresh-clone check {'passed' if ok else 'FAILED'} in {time.time() - t0:.0f} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
