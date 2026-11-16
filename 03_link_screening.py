"""Step 3. Link screening by elevation data source (Sections 2.2, 3.2, 4.1, 4.3).

Writes to ``results/tables``:

    table1_accessibility_tags.csv   Table 1
    table2_excluded_links.csv       Table 2 (plus the bilinear variant)
    slope_agreement.csv             links over 8 %: counts, overlap, Jaccard index
    disagreement_by_length.csv      links over 8 % under one source only, by length
    same_cell_links.csv             links whose endpoints share a GLO-30 cell
    extraction_method_difference.csv  point sampling vs bilinear interpolation
"""
from __future__ import annotations

import random

import pandas as pd

from wheelroute import config, screening
from wheelroute.network import link_slopes, load_elevation, load_glo30_cells, load_network
from wheelroute.stats import jaccard

P1_LIMIT = config.SLOPE_LIMIT["P1"]


def accessibility_tags(region, graph) -> list[dict]:
    """Table 1: number of links on which each accessibility tag is recorded."""
    total = graph.number_of_edges()
    counts = {
        "surface": sum("surface" in tags for *_, tags in graph.edges(data=True)),
        "wheelchair": sum("wheelchair" in tags for *_, tags in graph.edges(data=True)),
        "smoothness": sum("smoothness" in tags for *_, tags in graph.edges(data=True)),
        "highway=steps": sum(
            "steps" in screening.tag_values(tags.get("highway")) for *_, tags in graph.edges(data=True)
        ),
        "width": sum("width" in tags for *_, tags in graph.edges(data=True)),
    }
    return [
        {"region": region, "tag": tag, "n_links": n, "share_pct": 100 * n / total}
        for tag, n in counts.items()
    ]


def excluded_link_counts(region, graph, slopes) -> list[dict]:
    """Table 2: excluded links by scenario, source and condition (Equation 2)."""
    total = graph.number_of_edges()
    fixed = screening.fixed_exclusions(graph)
    rows = []
    for scenario, limit in config.SLOPE_LIMIT.items():
        for source in config.SOURCES:
            reasons = list(screening.excluded_links(graph, slopes[source], limit, fixed).values())
            rows.append(
                {
                    "region": region,
                    "scenario": scenario,
                    "source": source,
                    **{reason: reasons.count(reason) for reason in screening.REASONS},
                    "n_excluded": len(reasons),
                    "exclusion_rate_pct": 100 * len(reasons) / total,
                }
            )
    return rows


def steep_links(slopes: dict) -> set:
    """Links whose absolute slope exceeds 8 % (steps included)."""
    return {link for link, slope in slopes.items() if abs(slope) > P1_LIMIT}


def slope_agreement(region, slopes) -> list[dict]:
    """Agreement between Google and each GLO-30 variant on links over 8 %."""
    google = steep_links(slopes[config.GOOGLE])
    rows = []
    for source in (config.GLO30, config.GLO30_BILINEAR):
        other = steep_links(slopes[source])
        both = google & other
        rows.append(
            {
                "region": region,
                "compared_source": source,
                "n_google": len(google),
                "n_compared": len(other),
                "n_both": len(both),
                "both_share_of_google_pct": 100 * len(both) / len(google),
                "both_share_of_compared_pct": 100 * len(both) / len(other),
                "jaccard": jaccard(google, other),
            }
        )
    return rows


def disagreement_by_length(region, graph, slopes) -> list[dict]:
    """Share of links over 8 % under one source only, within each length range."""
    google = steep_links(slopes[config.GOOGLE])
    glo30 = steep_links(slopes[config.GLO30])
    only_glo30, only_google = glo30 - google, google - glo30
    lengths = {(u, v, k): length for u, v, k, length in graph.edges(keys=True, data="length")}
    rows = []
    for label, lower, upper in config.LENGTH_RANGES:
        in_range = {link for link, length in lengths.items() if lower <= length < upper}
        rows.append(
            {
                "region": region,
                "length_range": label,
                "n_links": len(in_range),
                "share_of_network_pct": 100 * len(in_range) / len(lengths),
                "only_glo30_pct": 100 * len(only_glo30 & in_range) / len(in_range),
                "only_google_pct": 100 * len(only_google & in_range) / len(in_range),
                "share_of_all_only_glo30_pct": 100 * len(only_glo30 & in_range) / len(only_glo30),
            }
        )
    return rows


def same_cell_links(region, graph) -> list[dict]:
    """Links whose two endpoints fall in the same GLO-30 cell (slope = 0)."""
    cells = load_glo30_cells(region)
    same = [length for u, v, length in graph.edges(data="length") if cells[u] == cells[v]]
    rows = [
        {
            "region": region,
            "length_range": "all",
            "n_same_cell": len(same),
            "share_of_network_pct": 100 * len(same) / graph.number_of_edges(),
            "share_of_same_cell_pct": 100.0,
        }
    ]
    for label, lower, upper in config.LENGTH_RANGES:
        n = sum(lower <= length < upper for length in same)
        rows.append(
            {
                "region": region,
                "length_range": label,
                "n_same_cell": n,
                "share_of_network_pct": 100 * n / graph.number_of_edges(),
                "share_of_same_cell_pct": 100 * n / len(same),
            }
        )
    return rows


def _stable_sample(items: list, size: int, seed: int) -> list:
    """Random sample of a list that keeps the original order of the items."""
    chosen = sorted(random.Random(seed).sample(range(len(items)), size))
    return [items[i] for i in chosen]


def extraction_method_difference(region, graph, slopes) -> list[dict]:
    """Mean absolute difference between point sampling and bilinear interpolation.

    Reported for a sample (5,000 nodes and 5,000 directed links; elevations are
    compared on the sampled nodes plus the endpoints of the sampled links) and
    for the entire network.
    """
    point = load_elevation(region, config.GLO30)
    bilinear = load_elevation(region, config.GLO30_BILINEAR)
    slope_point, slope_bilinear = slopes[config.GLO30], slopes[config.GLO30_BILINEAR]

    # Nodes and links are ordered by the text form of their IDs before sampling;
    # the sample depends on this order.
    nodes = sorted(graph.nodes, key=repr)
    links = sorted(graph.edges(keys=True), key=lambda link: tuple(repr(x) for x in link))
    sample_nodes = _stable_sample(nodes, config.EXTRACTION_SAMPLE_SIZE, config.EXTRACTION_SAMPLE_SEED)
    sample_links = _stable_sample(links, config.EXTRACTION_SAMPLE_SIZE, config.EXTRACTION_SAMPLE_SEED + 1)
    compared_nodes = set(sample_nodes) | {u for u, _, _ in sample_links} | {v for _, v, _ in sample_links}

    rows = []
    for scope, node_set, link_set in (
        ("sample", compared_nodes, sample_links),
        ("entire network", nodes, links),
    ):
        rows.append(
            {
                "region": region,
                "scope": scope,
                "n_nodes": len(node_set),
                "n_links": len(link_set),
                "elevation_mean_abs_diff_m": sum(abs(bilinear[n] - point[n]) for n in node_set) / len(node_set),
                "slope_mean_abs_diff_pct_points": 100
                * sum(abs(slope_bilinear[l] - slope_point[l]) for l in link_set)
                / len(link_set),
                "n_links_8pct_exceedance_changed": sum(
                    (abs(slope_point[l]) > P1_LIMIT) != (abs(slope_bilinear[l]) > P1_LIMIT) for l in link_set
                ),
            }
        )
    return rows


def main() -> None:
    tables = {
        name: []
        for name in (
            "table1_accessibility_tags",
            "table2_excluded_links",
            "slope_agreement",
            "disagreement_by_length",
            "same_cell_links",
            "extraction_method_difference",
        )
    }
    for region in config.REGIONS:
        graph = load_network(region)
        slopes = {
            source: link_slopes(graph, load_elevation(region, source)) for source in config.SOURCES
        }
        print(f"{region}: {graph.number_of_nodes():,} nodes, {graph.number_of_edges():,} directed links")
        tables["table1_accessibility_tags"] += accessibility_tags(region, graph)
        tables["table2_excluded_links"] += excluded_link_counts(region, graph, slopes)
        tables["slope_agreement"] += slope_agreement(region, slopes)
        tables["disagreement_by_length"] += disagreement_by_length(region, graph, slopes)
        tables["same_cell_links"] += same_cell_links(region, graph)
        tables["extraction_method_difference"] += extraction_method_difference(region, graph, slopes)

    out = config.RESULTS / "tables"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
        print(f"wrote {out / name}.csv")


if __name__ == "__main__":
    main()
