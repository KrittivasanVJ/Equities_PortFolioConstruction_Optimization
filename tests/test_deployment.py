"""Deployment preparation (Streamlit Community Cloud): dependencies, paths and a fresh-clone run."""
from __future__ import annotations

import ast
import importlib.util
import re
import shutil
import sys
from pathlib import Path

import pytest

from conftest import ROOT

LOCAL_MODULES = {"portfolio", "inputs", "messages", "views"}
DISTRIBUTION = {}                       # import name -> pip name, where they differ (none so far)


def _pins(path):
    pins = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, _, version = line.partition("==")
            pins[name.strip().lower()] = version.strip()
    return pins


def _third_party_imports():
    found = {}
    for f in sorted(list((ROOT / "app").glob("*.py")) + list((ROOT / "src" / "portfolio").glob("*.py"))):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import) else
                     [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else [])
            for n in names:
                top = n.split(".")[0]
                if top not in sys.stdlib_module_names and top not in LOCAL_MODULES:
                    found.setdefault(top, set()).add(f.relative_to(ROOT).as_posix())
    return found


def test_app_requirements_cover_every_import():
    """Every third-party package imported by app/ or src/portfolio/ is pinned in app/requirements.txt (the fresh-
    clone check cannot see a missing one: it runs in a venv that already has everything installed)."""
    imports = _third_party_imports()
    assert {"numpy", "pandas", "streamlit", "altair", "yfinance"} <= set(imports)
    pins = _pins(ROOT / "app" / "requirements.txt")
    missing = {m: sorted(files) for m, files in imports.items() if DISTRIBUTION.get(m, m).lower() not in pins}
    assert not missing, f"imported but not in app/requirements.txt: {missing}"
    assert all(re.fullmatch(r"\d+(\.\d+)*", v) for v in pins.values()), pins         # every line pinned with ==


def test_app_requirements_agree_with_root():
    app_pins, root_pins = _pins(ROOT / "app" / "requirements.txt"), _pins(ROOT / "requirements.txt")
    assert {k: root_pins.get(k) for k in app_pins} == app_pins


def test_no_absolute_or_windows_paths():
    """No drive letters, backslash paths or home folders in string literals of app/ and src/portfolio/."""
    bad = []
    for f in list((ROOT / "app").glob("*.py")) + list((ROOT / "src" / "portfolio").glob("*.py")):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                v = node.value
                if re.search(r"\b[A-Za-z]:[\\/]|\\Users\\|/home/|^~/", v):
                    bad.append((f.name, v[:60]))
    assert not bad, bad


def test_committed_data_needed_by_the_app():
    for name in ["seed_prices.csv", "F-F_Research_Data_5_Factors_2x3_daily.csv", "F-F_Research_Data_Factors_daily.csv"]:
        assert (ROOT / "data" / name).is_file(), name
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    assert "data/prices.csv" in ignored and "data/app_prices.csv" in ignored and "data/seed_prices.csv" not in ignored


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git to list the files a commit would ship")
def test_fresh_clone_runs(tmp_path):
    spec = importlib.util.spec_from_file_location("check_fresh_clone", ROOT / "scripts" / "check_fresh_clone.py")
    fc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fc)
    files = fc.copy_shipped(tmp_path)
    assert "data/seed_prices.csv" in files and "app/app.py" in files
    assert not (tmp_path / "data" / "prices.csv").exists() and not (tmp_path / "data" / "app_prices.csv").exists()
    res = fc.run_apptest(tmp_path)
    assert res["visited"] == 15 and res["problems"] == [], res["problems"]
    assert Path(res["portfolio_file"]).resolve().is_relative_to(tmp_path.resolve())       # the copy's library
    assert (tmp_path / "data" / "app_prices.csv").read_bytes() == (tmp_path / "data" / "seed_prices.csv").read_bytes()
