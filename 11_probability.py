import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.optimize import isotonic_regression
from scipy.sparse.csgraph import dijkstra

from common import MAIN, REGIONS, SLOPE_LIMIT, Network, bootstrap, interval, save, to_meters

DRAWS, SEED = 1000, 20261221


def node_pairs(net):
    # slopes between nodes 30-300 m apart along nearly straight walkways, to fit the probabilities
    xy = to_meters(net.lon, net.lat)
    height, spot = net.spot_heights()
    nodes = np.flatnonzero(np.isfinite(height))
    graph, found = net.graph()[0], []
    for start in np.array_split(nodes, len(nodes) // 300 + 1):
        distance = dijkstra(graph, indices=start, limit=300)[:, nodes]
        i, j = np.nonzero(np.isfinite(distance))
        found.append(np.column_stack([start[i], nodes[j], distance[i, j]]))
    a, b, distance = np.concatenate(found).T
    a, b = a.astype(int), b.astype(int)
    straight = np.hypot(*(xy[a] - xy[b]).T)
    k = (a < b) & (spot[a] != spot[b]) & (distance >= 30) & (distance <= 1.15 * straight)
    a, b, distance = a[k], b[k], distance[k]
    table = {s: np.abs(net.elevation(s)[b] - net.elevation(s)[a]) / distance for s in MAIN}
    return pd.DataFrame({"steep": np.abs(height[b] - height[a]) / distance > SLOPE_LIMIT, **table})


def count_lost(net, p, zone, o, d, draws):
    lost = np.zeros(len(o))
    for i in draws:
        random = np.random.default_rng([SEED, i]).random(zone.max() + 1)
        part = net.components((random[zone] < p) | net.barrier)
        lost += part[o] != part[d]
    return lost


# Table 6, links excluded with the probability that the surveyed slope is over 8%
nets = [Network(region) for region in REGIONS]
fit, rows = pd.concat(node_pairs(net) for net in nets), []
for net in nets:
    xy = to_meters(net.lon, net.lat)
    o, d, block = net.pairs()
    middle = (xy[net.a] + xy[net.b]) / 2 // 500  # links in a 500 m cell share one random number
    zone = np.unique(middle.astype(int), axis=0, return_inverse=True)[1].ravel()
    lost = {}
    for s in MAIN:
        known = fit.iloc[np.argsort(fit[s].to_numpy())]
        slope = np.abs(net.slope(s))
        p = np.interp(slope, known[s], isotonic_regression(known.steep.astype(float)).x)
        p = np.where(net.length < 30, slope > SLOPE_LIMIT, p)

        batches = np.array_split(np.arange(DRAWS), 20)
        lost[s] = sum(Parallel(n_jobs=-1)(delayed(count_lost)(net, p, zone, o, d, batch) for batch in batches)) / DRAWS
    rows.append({"region": net.region, "rule": "excluded by probability", **{s: 100 * x.mean() for s, x in lost.items()},
                 "p": interval(bootstrap(lost["glo30_point"] - lost["google"], block))["p"]})
save(rows, "table6_probability")
