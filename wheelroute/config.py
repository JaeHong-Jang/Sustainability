"""Paths and analysis settings used by every script."""
from __future__ import annotations

from pathlib import Path

# --- Folders -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NETWORK_DIR = DATA / "network"
ELEVATION_DIR = DATA / "elevation"
OD_DIR = DATA / "od_samples"
DEM_DIR = DATA / "dem"  # Copernicus DEM GLO-30 tiles (downloaded on first use)
RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"

# --- Study sites -------------------------------------------------------------
REGIONS = ("jeju", "daejeon")
REGION_LABEL = {"jeju": "Jeju", "daejeon": "Daejeon"}
OD_ID_PREFIX = {"jeju": "J", "daejeon": "D"}

# OSMnx place queries used to download the networks (script 01).
PLACE_QUERY = {
    "jeju": "Jeju Special Self-Governing Province, South Korea",
    "daejeon": "Daejeon, South Korea",
}

# Copernicus DEM GLO-30 tiles covering each region (script 02).
DEM_TILES = {
    "jeju": (
        "Copernicus_DSM_COG_10_N33_00_E126_00_DEM",
        "Copernicus_DSM_COG_10_N34_00_E126_00_DEM",
    ),
    "daejeon": ("Copernicus_DSM_COG_10_N36_00_E127_00_DEM",),
}
DEM_TILE_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"

# --- Elevation data sources --------------------------------------------------
GOOGLE = "google"
GLO30 = "glo30_point"  # GLO-30, point sampling (value of the containing cell)
GLO30_BILINEAR = "glo30_bilinear"  # GLO-30, bilinear interpolation
SOURCES = (GOOGLE, GLO30, GLO30_BILINEAR)
SOURCE_LABEL = {
    GOOGLE: "Google Elevation API",
    GLO30: "GLO-30",
    GLO30_BILINEAR: "GLO-30 (bilinear)",
}

# --- Link screening ----------------------------------------------------------
SLOPE_LIMIT = {"P1": 0.08, "P2": 0.12}  # maximum absolute slope (rise / run)
MIN_WIDTH_M = 0.9  # minimum recorded walkway width
SWEEP_LIMITS_PCT = [4 + 0.25 * i for i in range(49)]  # 4.00, 4.25, ..., 16.00 %

# Link length ranges (m) used to describe where the two sources disagree.
LENGTH_RANGES = (
    ("< 30 m", 0.0, 30.0),
    ("30-60 m", 30.0, 60.0),
    ("60-100 m", 60.0, 100.0),
    (">= 100 m", 100.0, float("inf")),
)

# --- O-D sampling ------------------------------------------------------------
# Straight-line distance ranges (m); 20 pairs are drawn from each.
DISTANCE_BINS = (
    ("0.8-1.2km", 800.0, 1200.0),
    ("1.2-1.8km", 1200.0, 1800.0),
    ("1.8-2.5km", 1800.0, 2500.0),
)
PAIRS_PER_BIN = 20

# Random seeds of the six O-D samples. The first seed is the main sample.
SAMPLE_SEEDS = {
    "jeju": (42, 142, 242, 342, 442, 542),
    "daejeon": (1042, 1142, 1242, 1342, 1442, 1542),
}

# --- Comparison of point sampling and bilinear interpolation ------------------
EXTRACTION_SAMPLE_SIZE = 5000  # nodes and directed links, each
EXTRACTION_SAMPLE_SEED = 20260712
