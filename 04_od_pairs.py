import numpy as np
import pandas as pd

from common import DATA, DISTANCES, REGIONS, Network, straight_distance

N, SEED = 10_000, 20261222
DRAWS = 2_000_000

(DATA / "od_pairs").mkdir(exist_ok=True)

for region in REGIONS:
    net = Network(region)
    rng = np.random.default_rng(SEED)

    # both ends in the largest connected component
    component = net.components(np.zeros(len(net.links), bool))
    nodes = np.flatnonzero(component == np.bincount(component).argmax())
    lon, lat = np.radians(net.lon[nodes]), np.radians(net.lat[nodes])

    pairs = []
    for i, (low, high) in enumerate(DISTANCES):
        need = N // 3 + (i < N % 3)
        while need:
            o, d = rng.integers(len(nodes), size=(2, DRAWS))
            distance = straight_distance(lon[o], lat[o], lon[d], lat[d])
            k = np.flatnonzero((distance >= low) & (distance <= high) & (o != d))[:need]
            pairs.append(pd.DataFrame({"origin": net.nodes.node_id.values[nodes[o[k]]],
                                       "destination": net.nodes.node_id.values[nodes[d[k]]],
                                       "distance_m": distance[k].round(2)}))
            need -= len(k)

    pairs = pd.concat(pairs)
    assert not pairs.duplicated(["origin", "destination"]).any()
    pairs.to_csv(DATA / f"od_pairs/{region}.csv", index=False)
    print(region, len(pairs), "pairs")
