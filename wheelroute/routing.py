"""Baseline routes and route status after link screening (Section 3.3)."""
from __future__ import annotations

import networkx as nx

from .network import Link

# Route status of an O-D pair after screening (Figure 3).
RETAINED = "baseline_retained"  # baseline route has no excluded link
ALTERNATIVE = "alternative_route"  # excluded link traversed, another route exists
ENDPOINT_REMOVAL = "endpoint_removal"  # origin or destination lost all its links
DISCONNECTION = "directed_disconnection"  # both endpoints remain, no directed path
REROUTABLE = (RETAINED, ALTERNATIVE)


def baseline_route(graph: nx.MultiDiGraph, origin: int, destination: int) -> list[Link]:
    """Shortest path by total link length in the pre-screening network (P0).

    Returned as a list of links. Where two consecutive nodes are joined by
    several links, the shortest one is used (ties: first key in text order).
    """
    nodes = nx.shortest_path(graph, origin, destination, weight="length")
    route = []
    for u, v in zip(nodes[:-1], nodes[1:]):
        key = min(graph[u][v], key=lambda k: (graph[u][v][k]["length"], repr(k)))
        route.append((u, v, key))
    return route


def evaluate_route(
    graph: nx.MultiDiGraph,
    screened: nx.MultiDiGraph,
    route: list[Link],
) -> dict:
    """Compare one baseline route with the screened network.

    Returns the exposure of the baseline route to excluded links (Equation 6),
    the route status after screening, and the detour ratio (Equation 5) when a
    route remains.
    """
    origin, destination = route[0][0], route[-1][1]
    base_length = excluded_length = 0.0
    n_excluded = 0
    for u, v, key in route:
        length = graph[u][v][key]["length"]
        base_length += length
        if not screened.has_edge(u, v, key):
            excluded_length += length
            n_excluded += 1

    route_length = None
    if origin not in screened or destination not in screened:
        status = ENDPOINT_REMOVAL
    else:
        try:
            route_length = float(
                nx.shortest_path_length(screened, origin, destination, weight="length")
            )
            status = ALTERNATIVE if n_excluded else RETAINED
        except nx.NetworkXNoPath:
            status = DISCONNECTION

    return {
        "baseline_length_m": base_length,
        "n_excluded_links": n_excluded,
        "excluded_length_m": excluded_length,
        "excluded_link_share": excluded_length / base_length,
        "status": status,
        "screened_length_m": route_length,
        "detour_ratio": None if route_length is None else route_length / base_length,
    }
