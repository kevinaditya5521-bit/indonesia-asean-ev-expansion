"""Rebuild everything from the raw CSV files, in the right order.

    1. src/load_data.py           -> database (raw + analytics + views)
    2. notebooks 01 .. 05         -> executed in place with nbconvert
                                     (charts -> reports/figures, tables -> data/processed)

Run from the project root:
    .venv\\Scripts\\python src\\run_pipeline.py
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = [
    "01_eda_and_cleaning.ipynb",
    "02_market_today_and_headroom.ipynb",
    "03_forecasting.ipynb",
    "04_clustering.ipynb",
    "05_scoring_and_recommendation.ipynb",
]


def run(cmd: list[str]) -> None:
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> None:
    t0 = time.time()
    run([sys.executable, str(ROOT / "src" / "load_data.py")])
    for nb in NOTEBOOKS:
        run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
             "--inplace", "--ExecutePreprocessor.timeout=1800", str(ROOT / "notebooks" / nb)])
    print(f"Pipeline finished in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
