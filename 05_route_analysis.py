"""Step 5. Route status of every O-D pair after link screening (Section 3.3).

For each O-D pair the baseline route (shortest path in the pre-screening
network P0) is compared with the screened network of each elevation data
source. The cases evaluated are:

    all six samples   P1 (8 %)   Google, GLO-30 point sampling
    main sample       P1 (8 %)   GLO-30 bilinear interpolation
    main sample       P2 (12 %)  Google, GLO-30 point sampling, GLO-30 bilinear

Writes ``results/route_results.csv`` with one row per O-D pair and case.
Step 6 summarises this file into the tables and tests of the manuscript.
"""
from __future__ import annotations

import pandas as pd

from wheelroute import config, screening
from wheelroute.network import link_slopes, load_elevation, load_network
from wheelroute.routing import baseline_route, evaluate_route
from wheelroute.sampling import load_od_pairs


def cases_for(seed: int, main_seed: int) -> list[tuple[str, str]]:
    """(scenario, source) combinations evaluated for a sample."""
    cases = [("P1", config.GOOGLE), ("P1", config.GLO30)]
    if seed == main_seed:
        cases.append(("P1", config.GLO30_BILINEAR))
        cases += [("P2", source) for source in config.SOURCES]
    return cases


def analyse_region(region: str) -> list[dict]:
    graph = load_network(region)
    fixed = screening.fixed_exclusions(graph)

    # Screened network of every scenario and source, built once.
    screened = {}
    for source in config.SOURCES:
        slopes = link_slopes(graph, load_elevation(region, source))
        for scenario, limit in config.SLOPE_LIMIT.items():
            excluded = screening.excluded_links(graph, slopes, limit, fixed)
            screened[scenario, source] = screening.screened_network(graph, excluded)

    rows = []
    main_seed = config.SAMPLE_SEEDS[region][0]
    for seed in config.SAMPLE_SEEDS[region]:
        pairs = load_od_pairs(region, seed)
        for pair in pairs.to_dict("records"):
            route = baseline_route(graph, pair["origin"], pair["destination"])
            for scenario, source in cases_for(seed, main_seed):
                rows.append(
                    {
                        "region": region,
                        "seed": seed,
                        "scenario": scenario,
                        "source": source,
                        "od_id": pair["od_id"],
                        "distance_bin": pair["distance_bin"],
                        **evaluate_route(graph, screened[scenario, source], route),
                    }
                )
        print(f"{region} seed {seed}: done")
    return rows


def main() -> None:
    rows = [row for region in config.REGIONS for row in analyse_region(region)]
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    path = config.RESULTS / "route_results.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    print(f"wrote {path} ({len(rows):,} rows)")


if __name__ == "__main__":
    main()
