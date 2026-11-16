"""Run the analysis (steps 3-8) and compare the results with the manuscript.

Steps 1 and 2 are not run here: they download the network and the elevations,
which are provided in ``data``.

The Google elevations are not distributed (see README.md). Without them the
analysis steps 3, 5 and 7 cannot run; this script then works from the tables
shipped in ``results``: it rebuilds the summary tables (step 6), compares them
with the manuscript and redraws the figures.

Use ``--skip-maps`` when rasterio or the GLO-30 tiles are not available
(Figure 2 is then not drawn).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from wheelroute import config
from wheelroute.network import google_elevation_path

ROOT = Path(__file__).resolve().parent
NEEDS_GOOGLE = ("03_link_screening.py", "05_route_analysis.py", "07_threshold_sweep.py")
STEPS = (
    "03_link_screening.py",
    "04_sample_od_pairs.py",
    "05_route_analysis.py",
    "06_route_summary.py",
    "07_threshold_sweep.py",
    "check_manuscript_values.py",
    "08_figures.py",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-maps", action="store_true", help="do not draw Figure 2")
    args = parser.parse_args()

    steps = STEPS
    if not all(google_elevation_path(region).exists() for region in config.REGIONS):
        print(
            "Google elevations not found in data/elevation: steps 3, 5 and 7 are skipped\n"
            "and the shipped tables in results/ are used instead (see README.md)."
        )
        steps = [step for step in STEPS if step not in NEEDS_GOOGLE]

    for step in steps:
        command = [sys.executable, step]
        if step == "08_figures.py" and args.skip_maps:
            command.append("--skip-maps")
        print(f"\n===== {step} =====", flush=True)
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
