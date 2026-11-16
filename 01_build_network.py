"""Step 1. Download the OSM pedestrian networks (Section 2.2).

Builds the walking network inside the administrative boundary of each region
with OSMnx and writes it to ``data/network``:

    <region>_nodes.csv        node_id, lon, lat
    <region>_links.csv        u, v, key, length_m, osm_way_id, accessibility tags
    <region>_link_shapes.csv  link geometry (WKT), used only to draw Figure 2

NOTE  OpenStreetMap changes over time. Running this script today downloads the
current map, not the snapshots analysed in the manuscript (Jeju: 31 January
2026, Daejeon: 20 March 2026). The files shipped in ``data/network`` are those
snapshots; run this script only to rebuild the network for a new date or a new
region, and expect every downstream number to change if you do.

Requires: osmnx 2.1.0
"""
from __future__ import annotations

import argparse
import csv

import osmnx as ox

from wheelroute import config
from wheelroute.network import TAG_COLUMNS

# Accessibility tags that OSMnx does not keep by default.
EXTRA_WAY_TAGS = [tag for tag in TAG_COLUMNS if tag != "highway"]


def download_network(region: str):
    """Walking network inside the administrative boundary of a region."""
    ox.settings.useful_tags_way = list(
        dict.fromkeys([*ox.settings.useful_tags_way, *EXTRA_WAY_TAGS])
    )
    boundary = ox.geocode_to_gdf(config.PLACE_QUERY[region]).geometry.iloc[0]
    return ox.graph_from_polygon(
        boundary,
        network_type="walk",
        simplify=True,  # merge nodes that are not intersections or dead ends
        retain_all=True,  # keep every component, not only the largest one
        truncate_by_edge=False,
    )


def _cell(value) -> str:
    """Tag value as text; ways merged by simplification are joined with ';'."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ";".join(str(item) for item in value)
    return str(value)


def write_network(graph, region: str) -> None:
    config.NETWORK_DIR.mkdir(parents=True, exist_ok=True)

    with open(config.NETWORK_DIR / f"{region}_nodes.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["node_id", "lon", "lat"])
        for node, data in graph.nodes(data=True):
            writer.writerow([node, repr(float(data["x"])), repr(float(data["y"]))])

    with open(config.NETWORK_DIR / f"{region}_links.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["u", "v", "key", "length_m", "osm_way_id", *TAG_COLUMNS])
        for u, v, key, data in graph.edges(keys=True, data=True):
            writer.writerow(
                [u, v, key, repr(float(data["length"])), _cell(data.get("osmid"))]
                + [_cell(data.get(tag)) for tag in TAG_COLUMNS]
            )

    # One shape per walkway (the two directions share it).
    drawn = set()
    with open(config.NETWORK_DIR / f"{region}_link_shapes.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["u", "v", "wkt"])
        for u, v, data in graph.edges(data=True):
            pair = tuple(sorted((u, v)))
            if pair not in drawn and data.get("geometry") is not None:
                writer.writerow([u, v, data["geometry"].wkt])
            drawn.add(pair)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--region", choices=config.REGIONS, nargs="+", default=config.REGIONS)
    parser.add_argument(
        "--overwrite", action="store_true",
        help="replace the snapshot files in data/network",
    )
    args = parser.parse_args()

    for region in args.region:
        if (config.NETWORK_DIR / f"{region}_links.csv").exists() and not args.overwrite:
            print(f"{region}: snapshot already present, skipped (use --overwrite to replace)")
            continue
        graph = download_network(region)
        write_network(graph, region)
        print(f"{region}: {graph.number_of_nodes():,} nodes, {graph.number_of_edges():,} directed links")


if __name__ == "__main__":
    main()
