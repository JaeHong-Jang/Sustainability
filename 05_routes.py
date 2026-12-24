import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.sparse.csgraph import dijkstra

from common import DATA, REGIONS, SOURCES, Network, pair_distances, save


def trace(graph, pairs):
    # shortest path of each O-D pair as (pair, from node, to node)
    steps = []
    for i, o, d in pairs:
        before = dijkstra(graph, indices=o, return_predecessors=True)[1]
        while d != o:
            steps.append((i, before[d], d))
            d = before[d]
    return steps


excluded = []
for region in REGIONS:
    net = Network(region)
    o, d, block = net.pairs()
    n = len(o)

    # baseline routes in P0
    graph, links = net.graph()
    chunks = np.array_split(np.column_stack([np.arange(n), o, d]), 200)
    steps = np.concatenate(Parallel(n_jobs=-1)(delayed(trace)(graph, chunk) for chunk in chunks))
    link_of = pd.Series(links.index, index=pd.MultiIndex.from_frame(links[["a", "b"]]))
    pair, link = steps[:, 0], link_of[list(zip(steps[:, 1], steps[:, 2]))].to_numpy()
    base = np.bincount(pair, net.length[link])
    np.savez_compressed(DATA / f"od_pairs/{region}_routes.npz", pair=pair.astype("int16"), link=link.astype("int32"))

    result = pd.DataFrame({"block": block, "baseline_m": base})
    for source in SOURCES:
        out = net.excluded(source)
        part = net.components(out)
        has_link = np.zeros(net.n, bool)
        has_link[net.a[~out]] = has_link[net.b[~out]] = True

        hit = np.bincount(pair, out[link]) > 0
        lost = part[o] != part[d]
        removed = ~(has_link[o] & has_link[d])
        status = np.select([removed, lost, hit], ["endpoint removal", "disconnection", "alternative"], "baseline")

        # detour ratio, only pairs with an alternative route need a new search
        again = hit & ~lost
        detour = np.where(lost, np.nan, 1.0)
        detour[again] = pair_distances(net.graph(out)[0], o[again], d[again]) / base[again]

        result[f"{source}_status"] = status
        result[f"{source}_share"] = np.bincount(pair, out[link] * net.length[link]) / base
        result[f"{source}_detour"] = detour
        excluded.append({"region": region, "source": source, "links": out.sum()})
        print(region, source, "traversing", hit.sum(), "disconnected", lost.sum())
    result.to_csv(f"results/routes_{region}.csv.gz", index=False)
save(excluded, "table5_excluded_links")
