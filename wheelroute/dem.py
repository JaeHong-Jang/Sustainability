"""Copernicus DEM GLO-30 tiles (used by steps 2 and 8)."""
from __future__ import annotations

import urllib.request

from . import config


def load_dem(region: str):
    """Return the elevation grid of a region and its affine transform.

    Missing tiles are downloaded to ``data/dem``. Regions covered by more than
    one tile are merged into a single grid.
    """
    import rasterio
    from rasterio.merge import merge

    config.DEM_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for tile in config.DEM_TILES[region]:
        path = config.DEM_DIR / f"{tile}.tif"
        if not path.exists():
            print(f"downloading {tile} ...")
            partial = path.with_suffix(".part")  # renamed only when complete
            urllib.request.urlretrieve(config.DEM_TILE_URL.format(tile=tile), partial)
            partial.replace(path)
        paths.append(path)

    tiles = [rasterio.open(path) for path in paths]
    try:
        if len(tiles) == 1:
            return tiles[0].read(1), tiles[0].transform
        mosaic, transform = merge(tiles)
        return mosaic[0], transform
    finally:
        for tile in tiles:
            tile.close()
