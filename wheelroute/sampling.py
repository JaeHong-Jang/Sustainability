"""Distance-stratified sampling of origin-destination (O-D) pairs (Section 3.3).

Pairs are drawn at random among the nodes of the largest (weakly) connected
component of the pre-screening network (P0). A pair is kept when its
straight-line distance falls in the current distance range, a directed path
exists in P0, and neither node is already used by another pair. Sampling never
looks at slopes or at the screening result, so the same pairs serve every
elevation data source.
"""
from __future__ import annotations

import random
from math import atan2, cos, radians, sin, sqrt

import networkx as nx
import pandas as pd

from . import config

MAX_ATTEMPTS_PER_BIN = 200_000
EARTH_RADIUS_M = 6_371_000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (m) between two latitude/longitude points."""
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat / 2.0) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2.0) ** 2
    return EARTH_RADIUS_M * 2.0 * atan2(sqrt(a), sqrt(1.0 - a))


def sample_od_pairs(graph: nx.MultiDiGraph, region: str, seed: int) -> pd.DataFrame:
    """Draw 20 O-D pairs from each distance range (60 pairs in total)."""
    component = max(nx.weakly_connected_components(graph), key=len)
    # Keep the node order of the network: the random draws index into this list.
    nodes = [node for node in graph.nodes if node in component]
    rng = random.Random(seed)
    used_nodes: set[int] = set()
    pairs = []

    for label, lower_m, upper_m in config.DISTANCE_BINS:
        found = attempts = 0
        while found < config.PAIRS_PER_BIN:
            attempts += 1
            if attempts > MAX_ATTEMPTS_PER_BIN:
                raise RuntimeError(f"Could not draw {config.PAIRS_PER_BIN} pairs for {label}")
            origin, destination = rng.sample(nodes, 2)
            if origin in used_nodes or destination in used_nodes:
                continue
            a, b = graph.nodes[origin], graph.nodes[destination]
            distance = haversine_m(a["lat"], a["lon"], b["lat"], b["lon"])
            if not lower_m <= distance <= upper_m:
                continue
            if not nx.has_path(graph, origin, destination):
                continue
            used_nodes.update((origin, destination))
            found += 1
            pairs.append(
                {
                    "od_id": f"{config.OD_ID_PREFIX[region]}{len(pairs) + 1:03d}",
                    "origin": origin,
                    "destination": destination,
                    "distance_bin": label,
                    "straight_line_m": round(distance, 2),
                }
            )
    return pd.DataFrame(pairs)


def od_sample_path(region: str, seed: int):
    return config.OD_DIR / f"{region}_seed{seed}.csv"


def load_od_pairs(region: str, seed: int) -> pd.DataFrame:
    return pd.read_csv(od_sample_path(region, seed))
