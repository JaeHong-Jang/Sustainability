"""Compare the regenerated tables with the values printed in the manuscript.

Run after steps 3, 6 and 7. Every value of Tables 1-4 and the statistics quoted
in Sections 4.1-4.3 is looked up in ``results/tables`` and compared with the
number in the manuscript at the precision printed there. Exits with status 1
if any value differs.
"""
from __future__ import annotations

import sys

import pandas as pd

from wheelroute import config

TABLES = config.RESULTS / "tables"
G, P, B = config.GOOGLE, config.GLO30, config.GLO30_BILINEAR
checks: list[tuple[str, float, float, int]] = []  # (label, manuscript, regenerated, decimals)


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / f"{name}.csv")


def pick(frame: pd.DataFrame, column: str, **where) -> float:
    """Value of ``column`` in the single row matching the ``where`` conditions."""
    for key, value in where.items():
        frame = frame[frame[key] == value]
    if len(frame) != 1:
        raise LookupError(f"{where} matched {len(frame)} rows")
    return float(frame[column].iloc[0])


def expect(label: str, manuscript: float, regenerated: float, decimals: int = 0) -> None:
    checks.append((label, manuscript, regenerated, decimals))


def compare(name: str, columns: list[str], decimals: list[int], rows: dict) -> None:
    """Check several columns of a table; ``rows`` maps row keys to manuscript values."""
    frame = table(name)
    for key, values in rows.items():
        where = dict(key)
        for column, digits, value in zip(columns, decimals, values):
            label = f"{name} | {' '.join(str(v) for v in where.values())} | {column}"
            expect(label, value, pick(frame, column, **where), digits)


def row(**where) -> tuple:
    return tuple(where.items())


# --- Table 1 -----------------------------------------------------------------
compare(
    "table1_accessibility_tags", ["n_links", "share_pct"], [0, 2],
    {
        row(region="jeju", tag="surface"): (10060, 8.58),
        row(region="jeju", tag="wheelchair"): (214, 0.18),
        row(region="jeju", tag="smoothness"): (24, 0.02),
        row(region="jeju", tag="highway=steps"): (240, 0.20),
        row(region="jeju", tag="width"): (1852, 1.58),
        row(region="daejeon", tag="surface"): (19088, 14.61),
        row(region="daejeon", tag="wheelchair"): (116, 0.09),
        row(region="daejeon", tag="smoothness"): (758, 0.58),
        row(region="daejeon", tag="highway=steps"): (890, 0.68),
        row(region="daejeon", tag="width"): (130, 0.10),
    },
)

# --- Table 2 (and the bilinear totals of Section 4.3) --------------------------
compare(
    "table2_excluded_links", ["steps", "slope", "width", "n_excluded", "exclusion_rate_pct"], [0, 0, 0, 0, 1],
    {
        row(region="jeju", scenario="P1", source=G): (240, 5018, 0, 5258, 4.5),
        row(region="jeju", scenario="P1", source=P): (240, 11566, 0, 11806, 10.1),
        row(region="jeju", scenario="P2", source=G): (240, 1442, 0, 1682, 1.4),
        row(region="jeju", scenario="P2", source=P): (240, 5216, 0, 5456, 4.7),
        row(region="daejeon", scenario="P1", source=G): (890, 12508, 0, 13398, 10.3),
        row(region="daejeon", scenario="P1", source=P): (890, 23928, 0, 24818, 19.0),
        row(region="daejeon", scenario="P2", source=G): (890, 5350, 0, 6240, 4.8),
        row(region="daejeon", scenario="P2", source=P): (890, 14354, 0, 15244, 11.7),
    },
)
compare(
    "table2_excluded_links", ["n_excluded"], [0],
    {
        row(region="jeju", scenario="P1", source=B): (8518,),
        row(region="daejeon", scenario="P1", source=B): (20998,),
    },
)

# --- Section 4.1: agreement of the links over 8 % ------------------------------
compare(
    "slope_agreement",
    ["n_google", "n_compared", "n_both", "both_share_of_google_pct", "both_share_of_compared_pct", "jaccard"],
    [0, 0, 0, 1, 1, 3],
    {
        row(region="jeju", compared_source=P): (5144, 11702, 3372, 65.6, 28.8, 0.250),
        row(region="daejeon", compared_source=P): (12642, 24340, 7472, 59.1, 30.7, 0.253),
    },
)
compare(
    "slope_agreement", ["jaccard"], [3],
    {
        row(region="jeju", compared_source=B): (0.368,),
        row(region="daejeon", compared_source=B): (0.325,),
    },
)
compare(
    "disagreement_by_length", ["only_glo30_pct"], [1],
    {
        row(region="jeju", length_range="< 30 m"): (17.8,),
        row(region="jeju", length_range="30-60 m"): (9.2,),
        row(region="jeju", length_range="60-100 m"): (4.7,),
        row(region="jeju", length_range=">= 100 m"): (1.7,),
        row(region="daejeon", length_range="< 30 m"): (21.5,),
        row(region="daejeon", length_range="30-60 m"): (14.3,),
        row(region="daejeon", length_range="60-100 m"): (8.1,),
        row(region="daejeon", length_range=">= 100 m"): (3.7,),
    },
)
compare(
    "disagreement_by_length",
    ["only_google_pct", "share_of_all_only_glo30_pct", "share_of_network_pct"], [1, 1, 1],
    {
        row(region="jeju", length_range="< 30 m"): (3.4, 51.3, 20.4),
        row(region="daejeon", length_range="< 30 m"): (6.0, 53.7, 32.3),
    },
)

# --- Section 4.3: extraction method --------------------------------------------
compare(
    "same_cell_links", ["share_of_network_pct"], [1],
    {row(region="jeju", length_range="all"): (8.8,), row(region="daejeon", length_range="all"): (14.7,)},
)
compare(
    "same_cell_links", ["share_of_same_cell_pct"], [1],
    {row(region="jeju", length_range="< 30 m"): (95.0,), row(region="daejeon", length_range="< 30 m"): (95.1,)},
)
compare(
    "extraction_method_difference",
    ["n_nodes", "elevation_mean_abs_diff_m", "slope_mean_abs_diff_pct_points", "n_links_8pct_exceedance_changed"],
    [0, 2, 1, 0],
    {
        row(region="jeju", scope="sample"): (12876, 0.55, 1.7, 295),
        row(region="daejeon", scope="sample"): (13071, 0.76, 3.3, 595),
    },
)
compare(
    "extraction_method_difference", ["elevation_mean_abs_diff_m", "slope_mean_abs_diff_pct_points"], [2, 1],
    {
        row(region="jeju", scope="entire network"): (0.55, 1.7),
        row(region="daejeon", scope="entire network"): (0.78, 3.3),
    },
)

# --- Table 3 -----------------------------------------------------------------
compare(
    "table3_rerouting",
    ["n_traversing", "traversing_pct", "n_reroutable", "n_endpoint_removal", "n_directed_disconnection",
     "six_sample_min", "six_sample_max"],
    [0, 1, 0, 0, 0, 0, 0],
    {
        row(region="jeju", source=G): (16, 26.7, 57, 1, 2, 7, 20),
        row(region="jeju", source=P): (53, 88.3, 48, 1, 11, 45, 53),
        row(region="daejeon", source=G): (33, 55.0, 53, 2, 5, 27, 38),
        row(region="daejeon", source=P): (60, 100.0, 41, 10, 9, 57, 60),
    },
)

# --- Table 4 -----------------------------------------------------------------
compare(
    "table4_exposure_detour", ["n_od_pairs", "q1", "median", "q3", "max"], [0, 1, 1, 1, 1],
    {
        row(region="jeju", source=G, indicator="excluded_link_share_pct"): (16, 1.5, 3.8, 5.8, 13.8),
        row(region="jeju", source=P, indicator="excluded_link_share_pct"): (53, 2.1, 5.7, 8.4, 18.9),
        row(region="daejeon", source=G, indicator="excluded_link_share_pct"): (33, 1.4, 3.5, 7.4, 51.5),
        row(region="daejeon", source=P, indicator="excluded_link_share_pct"): (60, 3.7, 6.9, 11.1, 52.1),
    },
)
compare(
    "table4_exposure_detour",
    ["n_od_pairs", "q1", "median", "q3", "max", "six_sample_median_min", "six_sample_median_max"],
    [0, 3, 3, 3, 3, 3, 3],
    {
        row(region="jeju", source=G, indicator="detour_ratio"): (13, 1.026, 1.035, 1.060, 1.230, 1.027, 1.109),
        row(region="jeju", source=P, indicator="detour_ratio"): (41, 1.077, 1.120, 1.213, 4.121, 1.116, 1.159),
        row(region="daejeon", source=G, indicator="detour_ratio"): (26, 1.007, 1.032, 1.115, 2.408, 1.025, 1.109),
        row(region="daejeon", source=P, indicator="detour_ratio"): (41, 1.092, 1.236, 1.389, 3.136, 1.122, 1.254),
    },
)

# --- Sections 4.2-4.3: paired tests ---------------------------------------------
compare(
    "paired_detour_tests", ["n_pairs", "n_alternative_longer", "median_difference", "p_value"], [0, 0, 2, 3],
    {row(region="jeju", sample="main sample", compared_source=P): (11, 9, 0.13, 0.032)},
)
compare(
    "paired_detour_tests", ["n_pairs", "n_alternative_longer", "median_difference"], [0, 0, 2],
    {row(region="daejeon", sample="main sample", compared_source=P): (19, 16, 0.16)},
)
compare(
    "paired_detour_tests", ["n_pairs", "n_alternative_longer"], [0, 0],
    {
        row(region="jeju", sample="six samples pooled", compared_source=P): (64, 50),
        row(region="daejeon", sample="six samples pooled", compared_source=P): (108, 91),
    },
)
compare(
    "paired_detour_tests", ["n_pairs", "p_value"], [0, 3],
    {
        row(region="jeju", sample="main sample", compared_source=B): (12, 0.400),
        row(region="daejeon", sample="main sample", compared_source=B): (22, 0.085),
    },
)
compare(
    "traversal_mcnemar", ["n_only_google", "n_only_compared"], [0, 0],
    {
        row(region="jeju", compared_source=B): (0, 21),
        row(region="daejeon", compared_source=B): (1, 25),
    },
)

# --- Section 4.3: bilinear interpolation and P2 ----------------------------------
compare(
    "scenario_summary", ["n_traversing", "n_reroutable"], [0, 0],
    {
        row(region="jeju", scenario="P1", source=B): (37, 54),
        row(region="daejeon", scenario="P1", source=B): (57, 45),
        row(region="jeju", scenario="P2", source=G): (2, 58),
        row(region="daejeon", scenario="P2", source=G): (14, 58),
        row(region="jeju", scenario="P2", source=P): (44, 54),
        row(region="daejeon", scenario="P2", source=P): (55, 54),
    },
)
compare(
    "scenario_summary", ["n_traversing"], [0],
    {
        row(region="jeju", scenario="P2", source=B): (16,),
        row(region="daejeon", scenario="P2", source=B): (45,),
    },
)

# --- p-values reported as "below 0.001" -----------------------------------------
tests = table("paired_detour_tests")
mcnemar = table("traversal_mcnemar")
small_p = {
    "Wilcoxon, Daejeon, main sample": pick(tests, "p_value", region="daejeon", sample="main sample", compared_source=P),
    "Wilcoxon, Jeju, six samples pooled": pick(tests, "p_value", region="jeju", sample="six samples pooled", compared_source=P),
    "Wilcoxon, Daejeon, six samples pooled": pick(tests, "p_value", region="daejeon", sample="six samples pooled", compared_source=P),
    "McNemar, Jeju, Google vs bilinear": pick(mcnemar, "p_value", region="jeju", compared_source=B),
    "McNemar, Daejeon, Google vs bilinear": pick(mcnemar, "p_value", region="daejeon", compared_source=B),
}

# --- Section 4.3: threshold sweep -------------------------------------------------
gap = table("threshold_sweep_gap")
for region, value in (("jeju", 6.7), ("daejeon", 1.7)):
    above_4 = gap[(gap.region == region) & (gap.slope_limit_pct > 4)]
    expect(f"threshold sweep | {region} | smallest gap above 4 %", value, above_4.gap_pct_points.min(), 1)


def main() -> int:
    failures = 0
    for label, manuscript, regenerated, decimals in checks:
        # Equal when the regenerated value rounds to the printed one
        # (a value ending in ...5 may be printed rounded either way).
        if abs(regenerated - manuscript) > 0.5 * 10**-decimals + 1e-9:
            failures += 1
            print(f"DIFFERENT  {label}: manuscript {manuscript}, regenerated {regenerated:.6g}")
    for label, p_value in small_p.items():
        if not p_value < 0.001:
            failures += 1
            print(f"DIFFERENT  {label}: manuscript p < 0.001, regenerated p = {p_value:.4g}")

    total = len(checks) + len(small_p)
    print(f"{total - failures} of {total} manuscript values reproduced")

    at_4 = gap[gap.slope_limit_pct == 4].set_index("region").gap_pct_points
    print(
        "note: at exactly 4 % the six-sample ranges of the two sources touch "
        f"(gap {at_4['jeju']:.1f} points in Jeju, {at_4['daejeon']:.1f} in Daejeon); "
        "the 6.7 and 1.7 points in the manuscript are the smallest gaps for thresholds above 4 %."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
