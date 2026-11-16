"""Step 2. Extract node elevations from the two data sources (Sections 2.3, 3.1).

Writes to ``data/elevation``:

    <region>_glo30.csv   node_id, cell_row, cell_col, point_m, bilinear_m
    <region>_google.csv  node_id, elevation_m

Copernicus DEM GLO-30 (``--source glo30``, default)
    The tiles are downloaded to ``data/dem`` if missing. Two extraction methods
    are applied to every node:
      point sampling   elevation of the grid cell that contains the node
                       (the default behaviour of OSMnx)
      bilinear         weighted average of the four surrounding cell centres
    ``cell_row``/``cell_col`` identify the containing cell; two nodes in the
    same cell receive the same point-sampled elevation.

Google Elevation API (``--source google``)
    The API key is read from the environment variable ``GOOGLE_API_KEY``.
    Queries the node coordinates through OSMnx (coordinates rounded to six
    decimals, 512 locations per request). The API gives no version or
    acquisition date, so the values returned today may differ from those used
    in the manuscript. The retrieved values cannot be redistributed under the
    Google Maps Platform Terms of Service.

Requires: rasterio (GLO-30); osmnx 2.1.0 (Google)
"""
from __future__ import annotations

import argparse
import csv
import math
import os

import networkx as nx
import numpy as np

from wheelroute import config
from wheelroute.dem import load_dem
from wheelroute.network import load_network


# --- Copernicus DEM GLO-30 ---------------------------------------------------
def containing_cell(transform, lon: float, lat: float) -> tuple[int, int]:
    """Row and column of the grid cell that contains a point.

    rasterio's own lookup is used so that a node lying exactly on a cell
    boundary is assigned to the same cell as in OSMnx point sampling.
    """
    from rasterio.transform import rowcol

    row, column = rowcol(transform, lon, lat)
    return int(row), int(column)


def bilinear_elevation(grid: np.ndarray, transform, lon: float, lat: float) -> float:
    """Interpolate between the centres of the four cells around a point."""
    column, row = ~transform * (lon, lat)
    column, row = column - 0.5, row - 0.5  # position measured from cell centres
    col0, row0 = math.floor(column), math.floor(row)
    dx, dy = column - col0, row - row0
    z = grid[row0 : row0 + 2, col0 : col0 + 2]
    top = float(z[0, 0]) * (1 - dx) + float(z[0, 1]) * dx
    bottom = float(z[1, 0]) * (1 - dx) + float(z[1, 1]) * dx
    return top * (1 - dy) + bottom * dy


def extract_glo30(region: str, graph: nx.MultiDiGraph) -> None:
    grid, transform = load_dem(region)
    with open(config.ELEVATION_DIR / f"{region}_glo30.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["node_id", "cell_row", "cell_col", "point_m", "bilinear_m"])
        for node, data in graph.nodes(data=True):
            row, col = containing_cell(transform, data["lon"], data["lat"])
            writer.writerow(
                [
                    node, row, col,
                    repr(float(grid[row, col])),
                    repr(bilinear_elevation(grid, transform, data["lon"], data["lat"])),
                ]
            )


# --- Google Elevation API ----------------------------------------------------
def extract_google(region: str, graph: nx.MultiDiGraph, api_key: str) -> None:
    import osmnx as ox

    # OSMnx reads the coordinates from the node attributes "x" and "y".
    query = nx.MultiDiGraph()
    query.add_nodes_from((node, {"x": d["lon"], "y": d["lat"]}) for node, d in graph.nodes(data=True))
    query = ox.add_node_elevations_google(query, api_key=api_key)

    with open(config.ELEVATION_DIR / f"{region}_google.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["node_id", "elevation_m"])
        for node in graph.nodes:
            writer.writerow([node, repr(float(query.nodes[node]["elevation"]))])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--region", choices=config.REGIONS, nargs="+", default=config.REGIONS)
    parser.add_argument("--source", choices=("glo30", "google"), default="glo30")
    args = parser.parse_args()

    api_key = os.environ.get("GOOGLE_API_KEY")
    if args.source == "google" and not api_key:
        raise SystemExit("Set the environment variable GOOGLE_API_KEY to query the Google Elevation API.")

    config.ELEVATION_DIR.mkdir(parents=True, exist_ok=True)
    for region in args.region:
        graph = load_network(region)
        if args.source == "glo30":
            extract_glo30(region, graph)
        else:
            extract_google(region, graph, api_key)
        print(f"{region}: {args.source} elevations written for {graph.number_of_nodes():,} nodes")


if __name__ == "__main__":
    main()
