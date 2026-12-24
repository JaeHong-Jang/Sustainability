import numpy as np
from joblib import Parallel, delayed
from scipy.sparse.csgraph import dijkstra

from common import DISTANCES, MAIN, REGIONS, Network, save, straight_distance

# every O-D pair within 0.8-2.5 km, 29.3 million in Jeju and 135.2 million in Daejeon
EDGES = [DISTANCES[0][0]] + [high for _, high in DISTANCES]


def count(graph, key, out, part, lon, lat, inside, origins):
    n = len(lon)
    total = np.zeros((len(DISTANCES), 5), dtype="int64")  # pairs, traversing x 2, disconnected x 2
    for o in origins:
        distance = straight_distance(lon[o], lat[o], lon, lat)
        ends = np.flatnonzero((distance >= EDGES[0]) & (distance <= EDGES[-1]) & inside)
        if len(ends) == 0:
            continue

        # does the route to each node contain an excluded link
        up = dijkstra(graph, indices=o, return_predecessors=True)[1]
        nodes = np.flatnonzero(up >= 0)
        hit = np.zeros((2, n), bool)
        hit[:, nodes] = out[:, np.searchsorted(key, up[nodes] * n + nodes)]
        up[up < 0] = o
        while (up != o).any():
            hit |= hit[:, up]
            up = up[up]

        lost = part[:, ends] != part[:, [o]]
        ring = np.searchsorted(EDGES[1:-1], distance[ends])
        for column, x in enumerate([np.ones(len(ends)), *hit[:, ends], *lost]):
            total[:, column] += np.bincount(ring, x, len(DISTANCES)).astype("int64")
    return total


rows = []
for region in REGIONS:
    net = Network(region)
    graph, links = net.graph()
    excluded = [net.excluded(source) for source in MAIN]
    component = net.components(np.zeros(len(net.links), bool))
    inside = component == np.bincount(component).argmax()

    args = (graph, (links.a * net.n + links.b).to_numpy(), np.array([x[links.index] for x in excluded]),
            np.array([net.components(x) for x in excluded]), np.radians(net.lon), np.radians(net.lat), inside)
    chunks = np.array_split(np.random.default_rng(0).permutation(np.flatnonzero(inside)), 400)
    total = sum(Parallel(n_jobs=-1)(delayed(count)(*args, chunk) for chunk in chunks))

    # the three distance ranges weigh the same
    percent = (100 * total[:, 1:] / total[:, :1]).mean(axis=0)
    for i, source in enumerate(MAIN):
        rows.append({"region": region, "source": source, "pairs": total[:, 0].sum(),
                     "traversing": percent[i], "disconnected": percent[i + 2]})
save(rows, "all_pairs")
