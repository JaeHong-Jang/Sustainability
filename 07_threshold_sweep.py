"""Step 7. Excluded-link traversal as the slope threshold varies (Section 4.3).

The slope threshold is varied from 4 % to 16 % in steps of 0.25 % while the
step and width criteria are kept. For every threshold, the share of O-D pairs
whose baseline route contains at least one excluded link is computed for each
of the six samples (Google and GLO-30 point sampling).

A baseline route does not depend on the threshold, so one number per route is
enough: the steepest absolute slope among its links. The route traverses an
excluded link at a given threshold when it contains a step or narrow link, or
when that steepest slope exceeds the threshold.

Writes to ``results/tables``:

    threshold_sweep.csv       share of traversing O-D pairs by threshold and sample
    threshold_sweep_gap.csv   gap between the six-sample ranges at each threshold
"""
from __future__ import annotations

import pandas as pd

from wheelroute import config, screening
from wheelroute.network import link_slopes, load_elevation, load_network
from wheelroute.routing import baseline_route
from wheelroute.sampling import load_od_pairs

SWEEP_SOURCES = (config.GOOGLE, config.GLO30)


def sweep_region(region: str) -> list[dict]:
    graph = load_network(region)
    fixed = screening.fixed_exclusions(graph)
    slopes = {
        source: link_slopes(graph, load_elevation(region, source)) for source in SWEEP_SOURCES
    }

    rows = []
    for seed in config.SAMPLE_SEEDS[region]:
        pairs = load_od_pairs(region, seed)
        routes = [baseline_route(graph, o, d) for o, d in zip(pairs.origin, pairs.destination)]
        always_excluded = [any(link in fixed for link in route) for route in routes]
        for source in SWEEP_SOURCES:
            steepest = [max(abs(slopes[source][link]) for link in route) for route in routes]
            for limit_pct in config.SWEEP_LIMITS_PCT:
                # limit_pct * 4 is a whole number, so the limit is the exact
                # decimal fraction (e.g. 8 % -> 0.08, as in P1).
                limit = round(limit_pct * 4) / 400
                n = sum(fixed_hit or slope > limit for fixed_hit, slope in zip(always_excluded, steepest))
                rows.append(
                    {
                        "region": region,
                        "seed": seed,
                        "source": source,
                        "slope_limit_pct": limit_pct,
                        "n_traversing": n,
                        "traversing_pct": 100 * n / len(routes),
                    }
                )
    return rows


def range_gap(sweep: pd.DataFrame) -> pd.DataFrame:
    """Gap between the six-sample ranges of the two sources at each threshold.

    gap = lowest GLO-30 share among the six samples
          - highest Google share among the six samples
    A gap of zero means the two ranges touch; a negative gap means they overlap.
    """
    grouped = sweep.groupby(["region", "slope_limit_pct", "source"]).traversing_pct
    low, high = grouped.min().unstack("source"), grouped.max().unstack("source")
    gap = pd.DataFrame(
        {
            "google_max_pct": high[config.GOOGLE],
            "glo30_min_pct": low[config.GLO30],
            "gap_pct_points": low[config.GLO30] - high[config.GOOGLE],
        }
    )
    return gap.reset_index()


def main() -> None:
    sweep = pd.DataFrame([row for region in config.REGIONS for row in sweep_region(region)])
    gap = range_gap(sweep)
    out = config.RESULTS / "tables"
    out.mkdir(parents=True, exist_ok=True)
    sweep.to_csv(out / "threshold_sweep.csv", index=False)
    gap.to_csv(out / "threshold_sweep_gap.csv", index=False)
    for region in config.REGIONS:
        smallest = gap[gap.region == region].nsmallest(2, "gap_pct_points")
        print(f"{region}: smallest gaps between the six-sample ranges")
        print(smallest.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
