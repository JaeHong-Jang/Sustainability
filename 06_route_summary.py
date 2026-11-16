"""Step 6. Tables and tests on the route results (Sections 4.2, 4.3).

Reads ``results/route_results.csv`` (step 5) and writes to ``results/tables``:

    table3_rerouting.csv           Table 3
    table4_exposure_detour.csv     Table 4
    route_status_transitions.csv   status under Google vs GLO-30 (Figure 4)
    paired_detour_tests.csv        Wilcoxon signed-rank tests on detour ratios
    traversal_mcnemar.csv          exact McNemar tests on excluded-link traversal
    scenario_summary.csv           main sample, P1 and P2, all three sources
"""
from __future__ import annotations

import pandas as pd

from wheelroute import config
from wheelroute.routing import ALTERNATIVE, DISCONNECTION, ENDPOINT_REMOVAL, REROUTABLE
from wheelroute.stats import exact_mcnemar, paired_detour_test

MAIN_SOURCES = (config.GOOGLE, config.GLO30)


def select(results, region, source, scenario="P1", seed=None) -> pd.DataFrame:
    """Rows of one case; ``seed=None`` selects the main sample."""
    seed = config.SAMPLE_SEEDS[region][0] if seed is None else seed
    return results[
        (results.region == region)
        & (results.source == source)
        & (results.scenario == scenario)
        & (results.seed == seed)
    ]


def traverses(rows: pd.DataFrame) -> pd.Series:
    """True where the baseline route contains at least one excluded link (Eq. 3)."""
    return rows.n_excluded_links > 0


def status_counts(rows: pd.DataFrame) -> dict:
    return {
        "n_traversing": int(traverses(rows).sum()),
        "traversing_pct": 100 * traverses(rows).mean(),  # Equation 4
        "n_reroutable": int(rows.status.isin(REROUTABLE).sum()),
        "n_endpoint_removal": int((rows.status == ENDPOINT_REMOVAL).sum()),
        "n_directed_disconnection": int((rows.status == DISCONNECTION).sum()),
    }


def table3(results) -> pd.DataFrame:
    rows = []
    for region in config.REGIONS:
        for source in MAIN_SOURCES:
            across_samples = [
                int(traverses(select(results, region, source, seed=seed)).sum())
                for seed in config.SAMPLE_SEEDS[region]
            ]
            rows.append(
                {
                    "region": region,
                    "source": source,
                    **status_counts(select(results, region, source)),
                    "six_sample_min": min(across_samples),
                    "six_sample_max": max(across_samples),
                }
            )
    return pd.DataFrame(rows)


def table4(results) -> pd.DataFrame:
    rows = []
    for region in config.REGIONS:
        for source in MAIN_SOURCES:
            main = select(results, region, source)
            share_pct = 100 * main[traverses(main)].excluded_link_share
            detour = main[main.status == ALTERNATIVE].detour_ratio
            sample_medians = []
            for seed in config.SAMPLE_SEEDS[region]:
                sample = select(results, region, source, seed=seed)
                sample_medians.append(sample[sample.status == ALTERNATIVE].detour_ratio.median())
            for indicator, values, across in (
                ("excluded_link_share_pct", share_pct, None),
                ("detour_ratio", detour, sample_medians),
            ):
                rows.append(
                    {
                        "region": region,
                        "source": source,
                        "indicator": indicator,
                        "n_od_pairs": len(values),
                        "q1": values.quantile(0.25),
                        "median": values.median(),
                        "q3": values.quantile(0.75),
                        "max": values.max(),
                        "six_sample_median_min": min(across) if across else None,
                        "six_sample_median_max": max(across) if across else None,
                    }
                )
    return pd.DataFrame(rows)


def status_transitions(results) -> pd.DataFrame:
    """Number of O-D pairs by status under Google and under GLO-30 (Figure 4)."""

    def shown(status: pd.Series) -> pd.Series:
        return status.where(~status.isin(REROUTABLE), "reroutable")

    tables = []
    for region in config.REGIONS:
        google = select(results, region, config.GOOGLE).set_index("od_id").status
        glo30 = select(results, region, config.GLO30).set_index("od_id").status
        counts = (
            pd.DataFrame({"status_google": shown(google), "status_glo30": shown(glo30)})
            .value_counts()
            .rename("n_od_pairs")
            .reset_index()
        )
        counts.insert(0, "region", region)
        tables.append(counts)
    return pd.concat(tables, ignore_index=True)


def matched_detours(reference: pd.DataFrame, alternative: pd.DataFrame) -> pd.DataFrame:
    """Detour ratios of the O-D pairs with an alternative route under both sources."""
    keys = ["seed", "od_id"]
    a = reference[reference.status == ALTERNATIVE].set_index(keys).detour_ratio
    b = alternative[alternative.status == ALTERNATIVE].set_index(keys).detour_ratio
    return pd.concat({"reference": a, "alternative": b}, axis=1, join="inner")


def paired_detour_tests(results) -> pd.DataFrame:
    """Wilcoxon signed-rank tests of detour ratios against the Google routes."""
    p1 = results[results.scenario == "P1"]
    rows = []
    for region in config.REGIONS:
        main_seed = config.SAMPLE_SEEDS[region][0]
        region_rows = p1[p1.region == region]
        comparisons = (
            ("main sample", config.GLO30, region_rows[region_rows.seed == main_seed]),
            ("six samples pooled", config.GLO30, region_rows),
            ("main sample", config.GLO30_BILINEAR, region_rows[region_rows.seed == main_seed]),
        )
        for sample, source, rows_ in comparisons:
            pairs = matched_detours(rows_[rows_.source == config.GOOGLE], rows_[rows_.source == source])
            rows.append(
                {
                    "region": region,
                    "sample": sample,
                    "compared_source": source,
                    **paired_detour_test(pairs.reference.to_numpy(), pairs.alternative.to_numpy()),
                }
            )
    return pd.DataFrame(rows)


def traversal_mcnemar(results) -> pd.DataFrame:
    """Exact McNemar tests: does one source flag baseline routes more often?"""
    rows = []
    for region in config.REGIONS:
        google = traverses(select(results, region, config.GOOGLE).set_index("od_id"))
        for source in (config.GLO30, config.GLO30_BILINEAR):
            other = traverses(select(results, region, source).set_index("od_id")).reindex(google.index)
            only_google = int((google & ~other).sum())
            only_other = int((~google & other).sum())
            rows.append(
                {
                    "region": region,
                    "compared_source": source,
                    "n_only_google": only_google,
                    "n_only_compared": only_other,
                    "p_value": exact_mcnemar(only_google, only_other),
                }
            )
    return pd.DataFrame(rows)


def scenario_summary(results) -> pd.DataFrame:
    rows = [
        {
            "region": region,
            "scenario": scenario,
            "source": source,
            **status_counts(select(results, region, source, scenario)),
        }
        for region in config.REGIONS
        for scenario in config.SLOPE_LIMIT
        for source in config.SOURCES
    ]
    return pd.DataFrame(rows)


def main() -> None:
    results = pd.read_csv(config.RESULTS / "route_results.csv", float_precision="round_trip")
    tables = {
        "table3_rerouting": table3(results),
        "table4_exposure_detour": table4(results),
        "route_status_transitions": status_transitions(results),
        "paired_detour_tests": paired_detour_tests(results),
        "traversal_mcnemar": traversal_mcnemar(results),
        "scenario_summary": scenario_summary(results),
    }
    out = config.RESULTS / "tables"
    out.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(out / f"{name}.csv", index=False)
        print(f"\n== {name}\n{table.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
