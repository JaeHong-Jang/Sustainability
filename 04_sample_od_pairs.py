"""Step 4. Draw the six O-D samples of each region (Section 3.3).

Each sample holds 60 O-D pairs: 20 pairs in each of three straight-line
distance ranges (0.8-1.2, 1.2-1.8, 1.8-2.5 km). The first seed of each region
is the main sample; the other five are used to check that the results do not
depend on one particular sample.

Writes ``data/od_samples/<region>_seed<seed>.csv``. The samples used in the
manuscript are shipped in that folder; if a file already exists, the newly
drawn sample is compared with it and the script stops when they differ
(use ``--overwrite`` to replace it).
"""
from __future__ import annotations

import argparse

import pandas as pd

from wheelroute import config
from wheelroute.network import load_network
from wheelroute.sampling import od_sample_path, sample_od_pairs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--overwrite", action="store_true", help="replace existing samples that differ")
    args = parser.parse_args()

    config.OD_DIR.mkdir(parents=True, exist_ok=True)
    for region in config.REGIONS:
        graph = load_network(region)
        for seed in config.SAMPLE_SEEDS[region]:
            pairs = sample_od_pairs(graph, region, seed)
            path = od_sample_path(region, seed)
            if path.exists() and not args.overwrite:
                if not pd.read_csv(path).equals(pairs):
                    raise SystemExit(
                        f"{path.name}: the sample drawn now differs from the existing file. "
                        "Nothing was written; use --overwrite to replace it."
                    )
                print(f"{region} seed {seed}: identical to the existing sample")
            else:
                pairs.to_csv(path, index=False)
                print(f"{region} seed {seed}: {len(pairs)} O-D pairs written")


if __name__ == "__main__":
    main()
