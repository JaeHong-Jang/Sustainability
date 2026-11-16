"""Load the pedestrian network and compute link slopes.

The network is a directed multigraph: every walkway is stored as two directed
links, and two nodes may be joined by more than one link (distinguished by
``key``). A link is identified by the tuple ``(u, v, key)``.
"""
from __future__ import annotations

import networkx as nx
import pandas as pd

from . import config

Link = tuple[int, int, int]

# OSM tags kept on each link. Empty cells mean the tag was not recorded.
TAG_COLUMNS = (
    "highway",
    "width",
    "sidewalk:width",
    "sidewalk:left:width",
    "sidewalk:right:width",
    "sidewalk:both:width",
    "conveying",
    "surface",
    "wheelchair",
    "smoothness",
)


def _read_csv(path, **kwargs) -> pd.DataFrame:
    # "round_trip" parses every decimal string to exactly the float that wrote it.
    return pd.read_csv(path, float_precision="round_trip", **kwargs)


def load_network(region: str) -> nx.MultiDiGraph:
    """Return the pre-screening network (P0) of a region.

    Nodes carry ``lon`` and ``lat``; links carry ``length`` (m) and the recorded
    OSM tags as text. Nodes and links are inserted in file order. That order
    fixes the O-D samples and the tie-breaking between equally long routes, so
    the files must not be re-sorted.
    """
    nodes = _read_csv(config.NETWORK_DIR / f"{region}_nodes.csv")
    links = _read_csv(
        config.NETWORK_DIR / f"{region}_links.csv",
        dtype={column: str for column in ("osm_way_id", *TAG_COLUMNS)},
        keep_default_na=False,
    )

    graph = nx.MultiDiGraph()
    for node, lon, lat in zip(nodes["node_id"], nodes["lon"], nodes["lat"]):
        graph.add_node(int(node), lon=float(lon), lat=float(lat))
    for row in links.to_dict("records"):
        tags = {tag: row[tag] for tag in TAG_COLUMNS if row[tag]}
        graph.add_edge(
            int(row["u"]), int(row["v"]), key=int(row["key"]),
            length=float(row["length_m"]), **tags,
        )
    return graph


def google_elevation_path(region: str):
    return config.ELEVATION_DIR / f"{region}_google.csv"


def load_elevation(region: str, source: str) -> dict[int, float]:
    """Return node elevations (m) of one elevation data source."""
    if source == config.GOOGLE:
        path = google_elevation_path(region)
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing. Google elevations are not distributed with this "
                "package; see 'Google elevations' in README.md."
            )
        table = _read_csv(path)
        column = "elevation_m"
    else:
        table = _read_csv(config.ELEVATION_DIR / f"{region}_glo30.csv")
        column = {config.GLO30: "point_m", config.GLO30_BILINEAR: "bilinear_m"}[source]
    return dict(zip(table["node_id"].astype(int), table[column].astype(float)))


def load_glo30_cells(region: str) -> dict[int, tuple[int, int]]:
    """Return the GLO-30 grid cell (row, column) that contains each node."""
    table = _read_csv(config.ELEVATION_DIR / f"{region}_glo30.csv")
    return {
        int(node): (int(row), int(col))
        for node, row, col in zip(table["node_id"], table["cell_row"], table["cell_col"])
    }


def link_slopes(graph: nx.MultiDiGraph, elevation: dict[int, float]) -> dict[Link, float]:
    """Signed slope of every link (Equation 1): elevation difference / length.

    The slope is positive when the destination node is higher than the origin
    node, so the two directions of a walkway have opposite signs.
    """
    return {
        (u, v, key): (elevation[v] - elevation[u]) / length
        for u, v, key, length in graph.edges(keys=True, data="length")
    }
