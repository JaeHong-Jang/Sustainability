import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch, Rectangle
from matplotlib.path import Path

from common import DATA, FIGURES, REGIONS, TABLES, Network
from photo import CENTER, F, H, W, lengths, measure, tilt_and_roll

CM = 1 / 2.54
TITLES = {"jeju": "(a) Jeju", "daejeon": "(b) Daejeon"}
INK, GRAY = "#1a1a1a", "#6f6f6f"

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "axes.linewidth": 0.7,
                     "axes.labelweight": "bold", "xtick.major.width": 0.7, "ytick.major.width": 0.7,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True})


def save(fig, name, **options):
    fig.savefig(FIGURES / name, dpi=600, facecolor="white", **options)
    plt.close(fig)


def figure4():
    data = pd.read_csv(TABLES / "figure4_link_length.csv")
    bars = {"only_glo30": (-0.19, dict(fc="#8c8c8c", ec=INK, lw=0.6), "Above 8% only under GLO-30"),
            "only_google": (0.19, dict(fc="white", ec=INK, lw=0.6, hatch="////"), "Above 8% only under Google Elevation API")}
    fig, axes = plt.subplots(1, 2, figsize=(13.2 * CM, 4.9 * CM), sharey=True)
    fig.subplots_adjust(left=0.095, right=0.99, bottom=0.44, top=0.97, wspace=0.08)
    for ax, region in zip(axes, REGIONS):
        for column, (shift, style, _) in bars.items():
            bar = ax.bar(np.arange(4) + shift, data[data.region == region][column], 0.36, zorder=3, **style)
            ax.bar_label(bar, fmt="%.1f", padding=1, fontsize=7.5)
        ax.set_xticks(range(4), ["< 30", "30–60", "60–100", "≥ 100"], fontsize=9)
        ax.tick_params(axis="y", labelsize=9)
        ax.set_ylim(0, 25)
        ax.grid(axis="y", color="#e6e6e6", lw=0.5)
        ax.set_xlabel("Link length (m)", fontsize=9)
        ax.text(0.5, -0.45, TITLES[region], transform=ax.transAxes, ha="center", va="top", fontsize=9)
    axes[0].set_ylabel("Proportion of links (%)", fontsize=9, y=0.36)
    fig.legend(handles=[Patch(label=label, **style) for _, style, label in bars.values()], loc="lower center", ncol=2,
               bbox_to_anchor=(0.54, -0.015), frameon=False, columnspacing=1.2, handletextpad=0.5)
    save(fig, "figure4.png")


def figure5():
    data = pd.read_csv(TABLES / "figure5_status_change.csv").set_index(["region", "google", "glo30_point"]).pairs
    colors = {"reroutable": "#bfbfbf", "endpoint removal": "#e6a279", "disconnection": "#7d9bb7"}
    width, height, bar, top, gap = 13.9, 9.1, 0.62, 8.61, 160  # cm, and pairs between the boxes
    scale = 7.45 / (10_000 + 2 * gap)

    def label(n, sep=" "):
        return f"n={n:,}{sep}({(n + 5) // 10 / 10:.1f}%)"

    fig = plt.figure(figsize=(width * CM, height * CM))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(0, height))
    ax.axis("off")
    for region, left, right in [("jeju", 1.02, 4.98), ("daejeon", 8.02, 11.98)]:
        flow = data[region]
        tops = {}
        for x, level, side in [(left, "google", -1), (right, "glo30_point", 1)]:
            y = top
            for status, color in colors.items():
                n = flow.groupby(level=level).sum()[status]
                tops[level, status] = y
                ax.add_patch(Rectangle((x, y - n * scale), bar, n * scale, fc=color, ec="black", lw=0.7, zorder=3))
                middle = y - n * scale / 2
                if n >= 2400:
                    ax.text(x + bar / 2, middle, label(n, " " if n >= 3000 else "\n"), rotation=90, ha="center",
                            va="center", zorder=4, linespacing=1)
                else:
                    # move the two small Jeju labels apart
                    shift = {127: 0.24, 373: -0.10}.get(n, 0)
                    edge = x if side < 0 else x + bar
                    ax.plot([edge, edge + 0.13 * side], [middle, middle + shift], color="black", lw=0.6)
                    ax.text(edge + 0.16 * side, middle + shift, label(n, "\n"), ha="right" if side < 0 else "left",
                            va="center", linespacing=1)
                y -= (n + gap) * scale

        a, b = left + bar, right
        m = (a + b) / 2
        for before in colors:
            for after, color in colors.items():
                n = flow[before, after]
                y0, y1, h = tops["google", before], tops["glo30_point", after], n * scale
                band = [(a, y0), (m, y0), (m, y1), (b, y1), (b, y1 - h), (m, y1 - h), (m, y0 - h), (a, y0 - h), (a, y0)]
                ax.add_patch(PathPatch(Path(band, [1, 4, 4, 4, 2, 4, 4, 4, 79]), fc=color, ec="none", zorder=1,
                                       alpha=0.52 if after == "reroutable" else 0.76))
                if n >= 200:
                    ax.text(a + 0.22, y0 - h / 2, label(n), va="center_baseline", zorder=5)
                tops["google", before] -= h
                tops["glo30_point", after] -= h
        bold = dict(fontweight="bold", fontsize=8.5)
        ax.text(left, top + 0.1, "Google Elevation API", va="bottom", **bold)
        ax.text(right + bar, top + 0.1, "GLO-30", ha="right", va="bottom", **bold)
        ax.text((left + right + bar) / 2, top - 7.67, TITLES[region], ha="center", va="top", fontweight="bold", fontsize=9)
    names = ["Reroutable", "Endpoint removal", "Directed disconnection"]
    fig.legend(handles=[Patch(fc=c, ec="black", lw=0.6, label=name) for c, name in zip(colors.values(), names)],
               loc="lower center", ncol=3, frameon=False, fontsize=8.5, borderaxespad=0.1, columnspacing=2.2)
    save(fig, "figure5.png")


def figure6():
    data = pd.read_csv(TABLES / "figure6_thresholds.csv")
    lines = {"glo30_point": (GRAY, "#e4e4e4", "--", "GLO-30 point"), "google": (INK, "#c2c2c2", "-", "Google Elevation API")}
    labels = {"traversing": "O-D pairs traversing\nan excluded link (%)", "disconnected": "Disconnected\nO-D pairs (%)"}
    heights = [[47, 74], [27, 53]]
    fig, axes = plt.subplots(2, 2, figsize=(13.9 * CM, 8.7 * CM), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.122, right=0.985, bottom=0.205, top=0.95, wspace=0.07, hspace=0.11)
    for i, outcome in enumerate(labels):
        for j, region in enumerate(REGIONS):
            ax, at8 = axes[i, j], {}
            for source, (color, band, style, _) in lines.items():
                d = data[(data.region == region) & (data.outcome == outcome) & (data.source == source)]
                ax.fill_between(d.threshold, d.low, d.high, color=band, lw=0, zorder=1)
                ax.plot(d.threshold, d.percent, color=color, lw=1.5, ls=style, zorder=3)
                at8[source] = d.percent[d.threshold == 8].item()
            for x, name in [(8, "8% (P1)"), (12, "12% (P2)")]:
                ax.axvline(x, color="#444444", lw=0.7, ls=":", zorder=2)
                if i == 0:
                    ax.text(x, 102.5, name, ha="center", va="bottom")
            gap = at8["glo30_point"] - at8["google"]
            ax.annotate("", (8, at8["glo30_point"]), (8, at8["google"]), zorder=6,
                        arrowprops=dict(arrowstyle="<|-|>", lw=1, color="black", shrinkA=0, shrinkB=0,
                                        mutation_scale=6.5 if gap > 12 else 4.5))
            ax.text(8.3, heights[i][j], f"Difference\n{gap:.1f} pp", va="center", fontweight="bold", linespacing=1.15)
            ax.set(xlim=(4, 16), ylim=(0, 102), xticks=range(4, 17, 2), yticks=range(0, 101, 20))
            ax.set_xticks(range(4, 17), minor=True)
            ax.grid(axis="y", color="#e6e6e6", lw=0.5)
            if j == 0:
                ax.set_ylabel(labels[outcome], fontsize=8.5)
            if i == 1:
                ax.set_xlabel("Slope threshold (%)", fontsize=8.5)
                ax.text(0.5, -0.31, TITLES[region], transform=ax.transAxes, ha="center", va="top", fontsize=9)
    handles = [Line2D([], [], color=c, lw=1.5, ls=ls, label=name) for c, _, ls, name in reversed(lines.values())]
    fig.legend(handles=[*handles, Patch(fc="#d3d3d3", label="95% confidence interval")], ncol=3, loc="lower center",
               bbox_to_anchor=(0.548, -0.008), frameon=False, fontsize=8.5, handlelength=2.3, columnspacing=1.8)
    save(fig, "figure6.png")


def figure7():
    # steep only under GLO-30, only under Google, and under both
    net = Network("jeju")
    photos = pd.read_csv(DATA / "photos/photos.csv", float_precision="round_trip").set_index("photo")
    result = pd.read_csv(TABLES / "photo_slopes.csv").query("accepted")
    slopes = result.groupby(["u", "v", "key"]).slope.agg(lambda x: x.abs().median())
    fig, axes = plt.subplots(1, 3, figsize=(13.9 * CM, 3.95 * CM))
    fig.subplots_adjust(left=0.002, right=0.998, top=0.998, bottom=0.318, wspace=0.02)
    for ax, name, letter in zip(axes, ["P096", "P117", "P183"], "abc"):
        photo = photos.loc[name]
        path = DATA / f"photos/{photo.picture}.jpg"
        sensor = tilt_and_roll([photo.gravity_x, photo.gravity_y, photo.gravity_z])
        road = measure(path, sensor, photo.direction, draws=0)
        ax.imshow(plt.imread(path), interpolation="lanczos")
        ax.axis("off")
        ax.set(xlim=(0, W), ylim=(H * 0.955, H * 0.17))

        # horizontal plane, and the longest road edge on each side of the vanishing point
        g, p, edges = road["g"], road["point"], road["edges"]
        level = np.array([0, W])
        level_y = CENTER[1] - (g[0] * (level - CENTER[0]) + F * g[2]) / g[1]
        ax.plot(level, level_y, ls=(0, (5, 2.2)), color="white", lw=0.9, path_effects=outline(0.9))
        low = np.where((edges[:, 1] > edges[:, 3])[:, None], edges[:, :2], edges[:, 2:])
        for side in (-1, 1):
            k = np.flatnonzero(np.sign(low[:, 0] - p[0]) == side)
            if len(k):
                q = low[k[np.argmax(lengths(edges)[k] * (low[k, 1] - p[1]))]]
                end = p + (q - p) * 62 / np.hypot(*(q - p))
                ax.plot(*zip(q, end), color="#ffd400", lw=1.1, path_effects=outline(1.1), solid_capstyle="butt")
        ax.plot(*p, "o", ms=6, mfc="none", mec="white", mew=1.1, path_effects=outline(1.1))

        link = (net.links[["u", "v", "key"]].astype(int) == photo[["u", "v", "key"]].astype(int).to_numpy()).all(axis=1).idxmax()
        google, glo30 = (100 * abs(net.slope(s)[link]) for s in ["google", "glo30_point"])
        text = [f"({letter}) Link of {net.length[link]:.1f} m", f"Google Elevation API {google:.1f}%",
                f"GLO-30 {glo30:.1f}%, photograph {slopes[photo.u, photo.v, photo.key]:.1f}%"]
        for i, line in enumerate(text):
            ax.text(0.5, -0.055 - 0.135 * i, line, transform=ax.transAxes, ha="center", va="top")
    save(fig, "figure7.jpg", pil_kwargs=dict(quality=92, subsampling=0))


def outline(width):
    return [effects.Stroke(linewidth=width + 1.1, foreground="black"), effects.Normal()]


FIGURES.mkdir(parents=True, exist_ok=True)
figure4()
figure5()
figure6()
if (DATA / "elevation/jeju_google.csv").exists() and any(DATA.glob("photos/*.jpg")):
    figure7()
