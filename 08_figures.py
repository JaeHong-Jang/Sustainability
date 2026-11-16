"""Step 8. Draw the data figures of the manuscript.

    Figure 2  terrain and pedestrian network of the two study sites
              (needs rasterio and the GLO-30 tiles; skipped with --skip-maps)
    Figure 4  change in rerouting status by elevation data source
    Figure 5  share of O-D pairs traversing an excluded link by slope threshold

Figures 1 and 3 are schematic diagrams and are not produced by code.
Figures 4 and 5 read the tables written by steps 6 and 7.

Writes PNG files to ``results/figures``.
"""
from __future__ import annotations

import argparse
import json
import logging
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch, Polygon, Rectangle
from matplotlib.path import Path as MplPath

from wheelroute import config

# Times New Roman where installed; otherwise fall back without a warning per label.
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams["font.family"] = ["Times New Roman", "DejaVu Serif"]
TABLES = config.RESULTS / "tables"


# =============================================================================
# Figure 2. Study-site maps
# =============================================================================
BOUNDARY_COLOR = "#b2182b"
MAP_HEIGHT_CM, MAP_LEGEND_CM = 6.0, 0.9

# Map extent (west, south, east, north), scale-bar length, vertical exaggeration
# of the hillshade, and position of the scale bar ("tl" top left, "bl" bottom left).
MAP_SETTINGS = {
    "jeju": dict(bounds=(126.11, 33.10, 127.00, 33.60), bar_km=20, exaggeration=5, bar_at="tl"),
    "daejeon": dict(bounds=(127.225, 36.165, 127.575, 36.52), bar_km=5, exaggeration=2, bar_at="bl"),
}


def network_lines(region: str) -> list:
    """Line coordinates of every walkway (straight line where no shape is stored)."""
    nodes = pd.read_csv(config.NETWORK_DIR / f"{region}_nodes.csv").set_index("node_id")
    position = dict(zip(nodes.index, zip(nodes.lon, nodes.lat)))
    shapes = pd.read_csv(config.NETWORK_DIR / f"{region}_link_shapes.csv")
    lines = [
        [tuple(map(float, point.split())) for point in wkt[wkt.index("(") + 1 : -1].split(",")]
        for wkt in shapes.wkt
    ]
    shaped = {tuple(sorted(pair)) for pair in zip(shapes.u, shapes.v)}
    links = pd.read_csv(config.NETWORK_DIR / f"{region}_links.csv", usecols=["u", "v"])
    straight = {tuple(sorted(pair)) for pair in zip(links.u, links.v)} - shaped
    return lines + [[position[u], position[v]] for u, v in straight]


def read_dem_window(region: str, bounds: tuple) -> np.ndarray:
    """GLO-30 elevations inside the map extent.

    The grid is read through rasterio's windowed read (rather than sliced
    directly) because the map edges fall exactly on cell centres, where the
    two approaches can pick neighbouring cells.
    """
    from rasterio.io import MemoryFile
    from rasterio.windows import from_bounds

    from wheelroute.dem import load_dem

    grid, transform = load_dem(region)
    profile = dict(driver="GTiff", height=grid.shape[0], width=grid.shape[1], count=1,
                   dtype=grid.dtype, crs="EPSG:4326", transform=transform)
    with MemoryFile() as memory:
        with memory.open(**profile) as dataset:
            dataset.write(grid, 1)
        with memory.open() as dataset:
            return dataset.read(1, window=from_bounds(*bounds, transform)).astype(float)


def draw_map(region: str) -> None:
    settings = MAP_SETTINGS[region]
    west, south, east, north = settings["bounds"]
    km_per_deg_lon = 111.32 * math.cos(math.radians((south + north) / 2))
    km_per_deg_lat = 110.57
    aspect = (north - south) * km_per_deg_lat / ((east - west) * km_per_deg_lon)
    width_cm = MAP_HEIGHT_CM / aspect
    total_cm = MAP_HEIGHT_CM + MAP_LEGEND_CM

    fig = plt.figure(figsize=(width_cm / 2.54, total_cm / 2.54))
    ax = fig.add_axes([0, MAP_LEGEND_CM / total_cm, 1, MAP_HEIGHT_CM / total_cm])

    # Hillshade of the GLO-30 surface; cells at or below sea level are white.
    elevation = read_dem_window(region, settings["bounds"])
    cell_m = (1 / 3600 * km_per_deg_lon * 1000, 1 / 3600 * km_per_deg_lat * 1000)
    shade = LightSource(azdeg=315, altdeg=45).hillshade(
        elevation, vert_exag=settings["exaggeration"], dx=cell_m[0], dy=cell_m[1]
    )
    image = np.dstack([0.62 + 0.38 * shade] * 3)
    sea = elevation <= 0.0
    image[sea] = 1.0
    ax.imshow(image, extent=(west, east, south, north), origin="upper", interpolation="bilinear", zorder=0)

    ax.add_collection(
        LineCollection(network_lines(region), colors="#202020", linewidths=0.12, alpha=0.75, zorder=2)
    )

    boundary_file = config.DATA / "boundary" / f"{region}_boundary.geojson"
    if boundary_file.exists():
        ring = json.loads(boundary_file.read_text(encoding="utf-8"))["geometry"]["coordinates"][0]
        ax.add_patch(Polygon(ring, closed=True, fill=False, ec=BOUNDARY_COLOR, lw=1.1, zorder=3))
    else:  # island: the coastline (land/sea edge of GLO-30) is the boundary
        ys = np.linspace(north, south, elevation.shape[0])
        xs = np.linspace(west, east, elevation.shape[1])
        ax.contour(xs, ys, (~sea).astype(float), levels=[0.5], colors=BOUNDARY_COLOR, linewidths=0.9, zorder=3)

    ax.set_xlim(west, east)
    ax.set_ylim(south, north)
    ax.set_aspect(km_per_deg_lat / km_per_deg_lon)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_linewidth(0.5)
        spine.set_color("#555")

    # Scale bar and north arrow.
    dx, dy = east - west, north - south
    bar = settings["bar_km"] / km_per_deg_lon
    top_left = settings["bar_at"] == "tl"
    x0 = west + dx * 0.05
    y0 = north - dy * 0.10 if top_left else south + dy * 0.06
    if not top_left:  # white box behind the bar where it overlaps the network
        ax.add_patch(
            Rectangle((x0 - dx * 0.03, y0 - dy * 0.045), bar + dx * 0.06, dy * 0.105,
                      fc="white", ec="none", alpha=0.85, zorder=4)
        )
    height = dy * 0.012
    ax.add_patch(Rectangle((x0, y0), bar / 2, height, fc="black", ec="black", lw=0.4, zorder=5))
    ax.add_patch(Rectangle((x0 + bar / 2, y0), bar / 2, height, fc="white", ec="black", lw=0.4, zorder=5))
    for fraction, label in ((0, "0"), (0.5, f"{settings['bar_km'] / 2:g}"), (1, str(settings["bar_km"]))):
        ax.text(x0 + bar * fraction, y0 + height * 1.8, label, ha="center", va="bottom", fontsize=6.5, zorder=6)
    ax.text(x0 + bar / 2, y0 - height * 0.6, "km", ha="center", va="top", fontsize=6.5, zorder=6)
    arrow_x, arrow_y = (
        (x0 + bar + dx * 0.09, y0 - dy * 0.045) if top_left else (west + dx * 0.08, north - dy * 0.16)
    )
    ax.annotate("", xy=(arrow_x, arrow_y + dy * 0.09), xytext=(arrow_x, arrow_y),
                arrowprops=dict(arrowstyle="-|>", lw=0.8, color="black", mutation_scale=7), zorder=6)
    ax.text(arrow_x, arrow_y + dy * 0.095, "N", ha="center", va="bottom", fontsize=7, fontweight="bold", zorder=6)

    legend_ax = fig.add_axes([0, 0, 1, MAP_LEGEND_CM / total_cm])
    legend_ax.axis("off")
    legend_ax.legend(
        handles=[
            Line2D([], [], color=BOUNDARY_COLOR, lw=1.1, label="Study-site boundary"),
            Line2D([], [], color="#202020", lw=0.6, label="OSM pedestrian network"),
            Patch(fc="#bdbdbd", ec="#888", lw=0.3, label="Hillshade (Copernicus DEM GLO-30)"),
        ],
        loc="center", ncol=1 if width_cm < 6 else 2, frameon=False, fontsize=6.5,
        handlelength=1.6, columnspacing=1.0, borderaxespad=0, labelspacing=0.25,
    )
    fig.savefig(config.FIGURES / f"figure2_{region}.png", dpi=600)
    plt.close(fig)


# =============================================================================
# Figure 4. Change in rerouting status
# =============================================================================
STATUS_ORDER = ("reroutable", "endpoint_removal", "directed_disconnection")
STATUS_LABEL = {
    "reroutable": "Reroutable",
    "endpoint_removal": "Endpoint removal",
    "directed_disconnection": "Directed disconnection",
}
STATUS_COLOR = {
    "reroutable": "#bfbfbf",
    "endpoint_removal": "#e8a57c",
    "directed_disconnection": "#7f9bb8",
}
BAR_WIDTH, BAR_GAP = 0.13, 0.9  # bar width (axis units) and gap between bars (O-D pairs)


def _count_label(n: int, total: int) -> str:
    return f"n={n} ({100 * n / total:.0f}%)"


def draw_status_panel(ax, transitions: pd.DataFrame, title: str) -> None:
    """Two stacked bars (Google, GLO-30) joined by bands of O-D pairs."""
    total = transitions.n_od_pairs.sum()
    left = transitions.groupby("status_google").n_od_pairs.sum()
    right = transitions.groupby("status_glo30").n_od_pairs.sum()

    # Top edge of every status block, stacked downwards from the top.
    def stack(counts):
        tops, y = {}, total + BAR_GAP * (len(STATUS_ORDER) - 1)
        for status in STATUS_ORDER:
            tops[status] = y
            y -= counts.get(status, 0) + BAR_GAP
        return tops

    left_top, right_top = stack(left), stack(right)
    x_left, x_right = 0.0, 1.0 - BAR_WIDTH

    for x, counts, tops, side in ((x_left, left, left_top, "left"), (x_right, right, right_top, "right")):
        for status in STATUS_ORDER:
            n = counts.get(status, 0)
            if not n:
                continue
            ax.add_patch(Rectangle((x, tops[status] - n), BAR_WIDTH, n, fc=STATUS_COLOR[status], ec="black", lw=0.8, zorder=3))
            label = _count_label(n, total)
            if n >= 8:  # tall block: label inside, rotated
                ax.text(x + BAR_WIDTH / 2, tops[status] - n / 2, label, rotation=90, ha="center", va="center", fontsize=11, zorder=4)
            else:  # short block: label beside the bar
                outside = x - 0.02 if side == "left" else x + BAR_WIDTH + 0.02
                ax.text(outside, tops[status] - n / 2, label, ha="right" if side == "left" else "left", va="center", fontsize=11)

    # Bands: within each block, ordered by the status on the other side.
    left_used = dict.fromkeys(STATUS_ORDER, 0)
    right_used = dict.fromkeys(STATUS_ORDER, 0)
    counts = transitions.set_index(["status_google", "status_glo30"]).n_od_pairs
    for origin in STATUS_ORDER:
        for target in STATUS_ORDER:
            n = counts.get((origin, target), 0)
            if not n:
                continue
            y0 = left_top[origin] - left_used[origin]
            y1 = right_top[target] - right_used[target]
            left_used[origin] += n
            right_used[target] += n
            xa, xb, xm = x_left + BAR_WIDTH, x_right, 0.5
            path = MplPath(
                [(xa, y0), (xm, y0), (xm, y1), (xb, y1), (xb, y1 - n), (xm, y1 - n), (xm, y0 - n), (xa, y0 - n), (xa, y0)],
                [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
                 MplPath.LINETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4, MplPath.CLOSEPOLY],
            )
            ax.add_patch(PathPatch(path, fc=STATUS_COLOR[target], ec="none", alpha=0.6 if target != "reroutable" else 0.45, zorder=1))
            ax.text(xa + 0.06, y0 - n / 2, _count_label(n, total), ha="left", va="center", fontsize=11, zorder=2)

    top = total + BAR_GAP * (len(STATUS_ORDER) - 1)
    ax.text(x_left, top + 1.0, config.SOURCE_LABEL[config.GOOGLE], ha="left", va="bottom", fontsize=12, fontweight="bold")
    ax.text(1.0, top + 1.0, config.SOURCE_LABEL[config.GLO30], ha="right", va="bottom", fontsize=12, fontweight="bold")
    ax.text(0.5, -3.0, title, ha="center", va="top", fontsize=12, fontweight="bold")
    ax.set_xlim(-0.25, 1.25)
    ax.set_ylim(-5, top + 3)
    ax.axis("off")


def draw_status_change() -> None:
    transitions = pd.read_csv(TABLES / "route_status_transitions.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 7.2))
    for ax, region, panel in zip(axes, config.REGIONS, "ab"):
        draw_status_panel(ax, transitions[transitions.region == region], f"({panel}) {config.REGION_LABEL[region]}")
    fig.legend(
        handles=[Patch(fc=STATUS_COLOR[s], ec="black", lw=0.6, label=STATUS_LABEL[s]) for s in STATUS_ORDER],
        loc="lower center", ncol=3, frameon=False, fontsize=11,
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.07, wspace=0.05)
    fig.savefig(config.FIGURES / "figure4_status_change.png", dpi=600)
    plt.close(fig)


# =============================================================================
# Figure 5. Slope threshold sweep
# =============================================================================
SWEEP_STYLE = {
    config.GOOGLE: dict(line="#20252A", band="#a9adb2"),
    config.GLO30: dict(line="#8c8c8c", band="#dcdcdc"),
}


def draw_threshold_sweep() -> None:
    sweep = pd.read_csv(TABLES / "threshold_sweep.csv")
    for region in config.REGIONS:
        fig, ax = plt.subplots(figsize=(5.4, 4.4))
        for source, style in SWEEP_STYLE.items():
            rows = sweep[(sweep.region == region) & (sweep.source == source)]
            by_limit = rows.groupby("slope_limit_pct").traversing_pct
            main = rows[rows.seed == config.SAMPLE_SEEDS[region][0]]
            # Shaded area: range across the six samples; line: main sample.
            ax.fill_between(by_limit.min().index, by_limit.min(), by_limit.max(), color=style["band"], alpha=0.6, lw=0)
            ax.plot(main.slope_limit_pct, main.traversing_pct, color=style["line"], lw=2.0)
        for limit_pct, linestyle in ((8, ":"), (12, "-.")):  # thresholds of P1 and P2
            ax.axvline(limit_pct, color="#555", lw=1.0, ls=linestyle)
        ax.set_xlim(4, 16)
        ax.set_ylim(0, 104)
        ax.set_xticks(range(4, 17, 2))
        ax.set_xticks(range(4, 17), minor=True)
        ax.set_yticks(range(0, 101, 20))
        ax.grid(axis="y", color="#e3e3e3", lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlabel("Slope threshold (%)", fontsize=13, fontweight="bold")
        ax.set_ylabel("O-D pairs traversing an excluded link (%)", fontsize=12, fontweight="bold")
        ax.legend(
            handles=[
                Line2D([], [], color=SWEEP_STYLE[source]["line"], lw=2.0, label=label)
                for source, label in (
                    (config.GLO30, "Copernicus DEM GLO-30"),
                    (config.GOOGLE, "Google Elevation API"),
                )
            ],
            loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, fontsize=9,
        )
        fig.tight_layout()
        fig.savefig(config.FIGURES / f"figure5_{region}.png", dpi=600)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-maps", action="store_true", help="do not draw Figure 2")
    args = parser.parse_args()

    config.FIGURES.mkdir(parents=True, exist_ok=True)
    draw_status_change()
    draw_threshold_sweep()
    if not args.skip_maps:
        for region in config.REGIONS:
            draw_map(region)
    print(f"figures written to {config.FIGURES}")


if __name__ == "__main__":
    main()
