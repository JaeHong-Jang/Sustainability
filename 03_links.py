import random

import numpy as np
import pandas as pd

from common import DATA, MAIN, MIN_WIDTH, REGIONS, SLOPE_LIMIT, Network, save

LENGTHS = {"< 30": (0, 30), "30-60": (30, 60), "60-100": (60, 100), ">= 100": (100, np.inf)}  # m
SAMPLE, SEED = 5000, 20260712


def sample(ids, seed):
    # sort by text id first so that the draw does not depend on file order
    order = sorted(range(len(ids)), key=lambda i: ids[i])
    return [order[i] for i in random.Random(seed).sample(range(len(ids)), SAMPLE)]


tags, excluded, agreement, by_length, methods = [], [], [], [], []
for region in REGIONS:
    net = Network(region)
    links = net.links
    print(region, net.n, "nodes", len(links), "links", np.isfinite(net.width).sum(), "with a walkway width")
    sizes = np.bincount(net.components(np.zeros(len(links), bool)))
    print("largest component", round(100 * sizes.max() / net.n, 1), "% of nodes")

    # Table 1, accessibility tags
    has = {tag: links[tag] != "" for tag in ["surface", "wheelchair", "smoothness", "width"]}
    has["highway=steps"] = links.highway.str.contains(r"\bsteps\b")
    tags += [{"region": region, "tag": tag, "links": x.sum(), "percent": 100 * x.mean()} for tag, x in has.items()]

    # Table 2, a link that is a step and too steep counts as a step
    slope = {s: np.abs(net.slope(s)) for s in [*MAIN, "glo30_bilinear"]}
    for scenario, limit in {"P1": SLOPE_LIMIT, "P2": 0.12}.items():
        for source in MAIN:
            steep = (slope[source] > limit) & ~net.steps
            narrow = (net.width < MIN_WIDTH) & ~net.steps & ~steep
            total = net.steps.sum() + steep.sum() + narrow.sum()
            excluded.append({"region": region, "scenario": scenario, "source": source, "steps": net.steps.sum(),
                             "slope": steep.sum(), "width": narrow.sum(), "excluded": total,
                             "percent": 100 * total / len(links)})

    # links over 8% under both sources
    google = slope["google"] > SLOPE_LIMIT
    for source in ["glo30_point", "glo30_bilinear"]:
        other = slope[source] > SLOPE_LIMIT
        both = (google & other).sum()
        agreement.append({"region": region, "source": source, "google": google.sum(), "source_links": other.sum(),
                          "both": both, "percent_of_google": 100 * both / google.sum(),
                          "percent_of_source": 100 * both / other.sum(), "jaccard": both / (google | other).sum()})

    # Figure 4, and links with both ends in one GLO-30 cell (slope 0)
    glo30 = slope["glo30_point"] > SLOPE_LIMIT
    cell = pd.read_csv(DATA / f"elevation/{region}_glo30.csv")[["cell_row", "cell_col"]].to_numpy()
    same_cell = (cell[net.a] == cell[net.b]).all(axis=1)
    print("both ends in one cell", round(100 * same_cell.mean(), 1), "% of links")
    for name, (low, high) in LENGTHS.items():
        k = (net.length >= low) & (net.length < high)
        by_length.append({"region": region, "length_m": name, "percent_of_links": 100 * k.mean(),
                          "only_glo30": 100 * (glo30 & ~google)[k].mean(),
                          "only_google": 100 * (google & ~glo30)[k].mean(),
                          "share_of_only_glo30": 100 * k[glo30 & ~google].mean(),
                          "share_of_same_cell": 100 * k[same_cell].mean()})

    # point sampling against bilinear interpolation
    some_links = sample(list(zip(links.u, links.v, links.key)), SEED + 1)
    some_nodes = sample(net.nodes.node_id.astype(str), SEED)
    some_nodes = np.unique(np.r_[some_nodes, net.a[some_links], net.b[some_links]])
    dz = np.abs(net.elevation("glo30_bilinear") - net.elevation("glo30_point"))
    ds = 100 * np.abs(net.slope("glo30_bilinear") - net.slope("glo30_point"))
    changed = glo30 != (slope["glo30_bilinear"] > SLOPE_LIMIT)
    for scope, i, j in [("sample", some_nodes, some_links), ("all", slice(None), slice(None))]:
        methods.append({"region": region, "scope": scope, "nodes": len(dz[i]), "links": len(ds[j]),
                        "elevation_m": dz[i].mean(), "slope_pp": ds[j].mean(), "changed_8pct": changed[j].sum()})

save(tags, "table1_tags")
save(excluded, "table2_excluded_links")
save(agreement, "link_agreement")
save(by_length, "figure4_link_length")
save(methods, "point_vs_bilinear")
