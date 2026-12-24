import gzip
import os
from urllib.request import urlretrieve

import numpy as np
import pandas as pd
import rasterio
from rasterio.merge import merge
from rasterio.transform import rowcol
from scipy.ndimage import uniform_filter

from common import DATA, REGIONS, Network

TILES = {"jeju": ["N33E126", "N34E126"], "daejeon": ["N36E127"]}
DEM = DATA / "dem"
GLO30 = "https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif"
SRTM = "https://elevation-tiles-prod.s3.amazonaws.com/skadi/{}/{}.hgt.gz"


def download(url, path):
    if not path.exists():
        print("downloading", path.name)
        urlretrieve(url, path)
    return path


def bilinear(grid, row, col):
    # weighted mean of the four cell centers around each point
    r, c = np.floor(row).astype(int), np.floor(col).astype(int)
    y, x = row - r, col - c
    z = np.pad(grid, 1, mode="edge")[1:, 1:]
    return (z[r, c] * (1 - x) + z[r, c + 1] * x) * (1 - y) + (z[r + 1, c] * (1 - x) + z[r + 1, c + 1] * x) * y


def read_tiles(paths, net):
    # merged tiles, the cell of each node and its position between cell centers
    grid, transform = merge([rasterio.open(path) for path in paths])
    grid = np.where(grid[0] < -1000, 0, grid[0].astype(float))  # no data over the sea
    cell = np.array(rowcol(transform, net.lon, net.lat))
    col, row = ~transform * (net.lon, net.lat)
    return grid, cell, row - 0.5, col - 0.5


def glo30(net):
    names = [f"Copernicus_DSM_COG_10_{t[:3]}_00_{t[3:]}_00_DEM" for t in TILES[net.region]]
    grid, cell, row, col = read_tiles([download(GLO30.format(n), DEM / f"{n}.tif") for n in names], net)
    table = {"cell_row": cell[0], "cell_col": cell[1], "point_m": grid[*cell], "bilinear_m": bilinear(grid, row, col)}

    # 3 x 3 cell means (about 90 m), then the same with the windows shifted by 0-2 cells
    mean = uniform_filter(grid, 3)
    for i in range(3):
        for j in range(3):
            name = "mean90_m" if i == j == 0 else f"mean90_{i}{j}_m"
            table[name] = bilinear(mean[i::3, j::3], (row - i) / 3, (col - j) / 3)
    return table


def fabdem(net):
    # tiles have to be put in data/dem first, see README
    grid, cell, row, col = read_tiles([DEM / f"{t}_FABDEM_V1-2.tif" for t in TILES[net.region]], net)
    return {"point_m": grid[*cell], "bilinear_m": bilinear(grid, row, col)}


def srtm(net):
    # 1 arc-second tiles, 3601 x 3601 cells sharing their edge rows, north to south
    z = []
    for tile in TILES[net.region][::-1]:
        path = download(SRTM.format(tile[:3], tile), DEM / f"{tile}.hgt.gz")
        z.append(np.frombuffer(gzip.open(path).read(), ">i2").reshape(3601, 3601).astype(float))
    grid = np.vstack([*(tile[:-1] for tile in z[:-1]), z[-1]])
    top, left = int(TILES[net.region][-1][1:3]) + 1, int(TILES[net.region][0][4:])
    return {"bilinear_m": bilinear(np.where(grid < -1000, 0, grid), (top - net.lat) * 3600, (net.lon - left) * 3600)}


def google(net):
    # OSMnx queries the node coordinates, rounded to 6 decimals, 512 per request
    import networkx as nx
    import osmnx as ox

    G = nx.MultiDiGraph()
    G.add_nodes_from((n, {"x": x, "y": y}) for n, x, y in net.nodes.itertuples(index=False))
    G = ox.elevation.add_node_elevations_google(G, api_key=os.environ["GOOGLE_API_KEY"])
    return {"elevation_m": [z for _, z in G.nodes(data="elevation")]}


DEM.mkdir(parents=True, exist_ok=True)
for region in REGIONS:
    net = Network(region)
    sources = [glo30, srtm]
    if any(DEM.glob("*FABDEM*")):
        sources.append(fabdem)
    if "GOOGLE_API_KEY" in os.environ:
        sources.append(google)
    for source in sources:
        table = pd.DataFrame({"node_id": net.nodes.node_id, **source(net)})
        table.to_csv(DATA / f"elevation/{region}_{source.__name__}.csv", index=False)
        print(region, source.__name__, len(table), "nodes")
