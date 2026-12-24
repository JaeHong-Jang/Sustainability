from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pyproj import Transformer
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

DATA, TABLES, FIGURES = Path("data"), Path("results/tables"), Path("results/figures")
REGIONS = ["jeju", "daejeon"]
MAIN = ["google", "glo30_point"]  # the two sources of the main comparison
SOURCES = [*MAIN, "glo30_bilinear", "glo30_mean90", "fabdem_point", "fabdem_bilinear", "srtm_bilinear"]

SLOPE_LIMIT = 0.08  # P1, P2 uses 0.12
MIN_WIDTH = 0.9  # m
DISTANCES = [(800, 1200), (1200, 1800), (1800, 2500)]  # m, straight line
EARTH = 6371000  # m


class Network:
    def __init__(self, region):
        self.region = region
        self.nodes = pd.read_csv(DATA / f"network/{region}_nodes.csv", float_precision="round_trip")
        self.links = pd.read_csv(DATA / f"network/{region}_links.csv", dtype=str, keep_default_na=False)
        self.n = len(self.nodes)
        self.lon, self.lat = self.nodes.lon.to_numpy(), self.nodes.lat.to_numpy()

        # links refer to nodes by row number from here on
        self.a = self.index(self.links.u.astype("int64"))
        self.b = self.index(self.links.v.astype("int64"))
        self.length = self.links.length_m.astype(float).to_numpy()

        highway, conveying = self.links.highway, self.links.conveying.str.lower()
        self.steps = (highway.str.contains(r"\b(?:steps|escalator)\b")
                      | ~conveying.isin(["", "no", "false", "0"])).to_numpy()
        self.width = self.walkway_width()
        self.barrier = self.steps | (self.width < MIN_WIDTH)

    def index(self, node_ids):
        return pd.Index(self.nodes.node_id).get_indexer(node_ids)

    def walkway_width(self):
        # merged ways keep several values, take the narrowest
        def number(column):
            values = self.links[column].str.extractall(r"(\d+(?:\.\d+)?)")[0].astype(float)
            return values.groupby(level=0).min().reindex(self.links.index)

        sidewalk = pd.concat([number(f"sidewalk{side}:width") for side in ["", ":left", ":right", ":both"]], axis=1)
        # width=* on roads is the carriageway, so only use it on walkways
        kind = "(?:footway|path|pedestrian|corridor|steps)"
        on_walkway = self.links.highway.str.fullmatch(f"{kind}(?:;{kind})*")
        return sidewalk.min(axis=1).fillna(number("width").where(on_walkway)).to_numpy()

    def elevation(self, source):
        # "glo30_point" is column point_m of <region>_glo30.csv
        dataset, _, method = source.partition("_")
        table = pd.read_csv(DATA / f"elevation/{self.region}_{dataset}.csv", float_precision="round_trip")
        return table[f"{method or 'elevation'}_m"].to_numpy()

    def slope(self, source):
        z = self.elevation(source)
        return (z[self.b] - z[self.a]) / self.length

    def spot_heights(self):
        # nearest surveyed point within 5 m of each node
        spots = gpd.read_file(DATA / f"survey/{self.region}_spot_heights.shp", columns=["alpt_hg"])
        gap, spot = cKDTree(spots.get_coordinates()).query(to_meters(self.lon, self.lat))
        return np.where(gap <= 5, spots.alpt_hg.astype(float).to_numpy()[spot], np.nan), spot

    def excluded(self, source):
        return self.barrier | (np.abs(self.slope(source)) > SLOPE_LIMIT)

    def graph(self, excluded=None, weight=None):
        # keep the shortest of parallel links
        links = pd.DataFrame({"a": self.a, "b": self.b, "w": self.length if weight is None else weight})
        links = links if excluded is None else links[~excluded]
        links = links.sort_values(["a", "b", "w"], kind="stable").drop_duplicates(["a", "b"])
        return csr_matrix((links.w, (links.a, links.b)), shape=(self.n, self.n)), links

    def components(self, excluded):
        # every link is in the data in both directions, so direction does not matter here
        keep = ~excluded
        graph = csr_matrix((np.ones(keep.sum()), (self.a[keep], self.b[keep])), shape=(self.n, self.n))
        return connected_components(graph, directed=False)[1]

    def pairs(self):
        pairs = pd.read_csv(DATA / f"od_pairs/{self.region}.csv")
        o, d = self.index(pairs.origin), self.index(pairs.destination)
        return o, d, blocks((self.lon[o] + self.lon[d]) / 2, (self.lat[o] + self.lat[d]) / 2)


def to_meters(lon, lat):
    return np.column_stack(Transformer.from_crs(4326, 5179, always_xy=True).transform(lon, lat))


def straight_distance(lon1, lat1, lon2, lat2):
    # haversine, coordinates in radians
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH * np.arcsin(np.sqrt(h))


def pair_distances(graph, o, d, limit=np.inf):
    def run(o, d):
        return dijkstra(graph, indices=o, limit=limit)[np.arange(len(o)), d]

    parts = np.array_split(np.arange(len(o)), len(o) // 50 + 1)
    return np.concatenate(Parallel(n_jobs=-1)(delayed(run)(o[i], d[i]) for i in parts))


def blocks(lon, lat):
    # number of the 5 km square block of each point
    x = np.radians(lon) * np.cos(np.radians(lat.mean())) * EARTH
    y = np.radians(lat) * EARTH
    return pd.factorize(pd.Series(list(zip(x // 5000, y // 5000))))[0]


def resample(block, seed, draws=2000):
    n = block.max() + 1
    return np.random.default_rng(seed).integers(0, n, (draws, n))


def bootstrap(x, block, of=None, seed=987):
    # percentage of x (among `of`) in each block resample
    of = np.ones(len(x)) if of is None else of
    draw = resample(block, seed)
    top, base = np.bincount(block, x)[draw].sum(1), np.bincount(block, of)[draw].sum(1)
    return 100 * top[base > 0] / base[base > 0]


def interval(sample):
    # 95% interval and two-sided p-value
    n = len(sample) + 1
    p = 2 * min((1 + (sample <= 1e-12).sum()) / n, (1 + (sample >= -1e-12).sum()) / n)
    low, high = np.percentile(sample, [2.5, 97.5])
    return {"low": low, "high": high, "p": min(1, p)}


def save(rows, name):
    TABLES.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows)
    table.to_csv(TABLES / f"{name}.csv", index=False)
    print(f"\n{name}\n{table.round(3).to_string(index=False)}")
