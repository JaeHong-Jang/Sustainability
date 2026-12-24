import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from joblib import Parallel, delayed
from scipy.spatial import cKDTree

from common import DATA, MAIN, REGIONS, SLOPE_LIMIT, TABLES, Network, blocks, bootstrap, interval, save, to_meters

SOURCES = [*MAIN, "glo30_bilinear", "fabdem_bilinear"]


def read_shapes(path):
    return gpd.read_file(path, columns=[]).geometry.values


def road_map(region):
    # road surface points, and outlines of bridges, tunnels and underpasses
    paths = sorted((DATA / f"survey/{region}_road_map").glob("*/*.shp"))
    paths = [path for path in paths if path.stem.isupper()]  # the others are survey control points
    shapes = Parallel(n_jobs=8)(delayed(read_shapes)(path) for path in paths)
    outline = [path.stem in ("A3_DRIVEWAYSECTION", "RS2_ROADSTRUCTURE") for path in paths]
    points = np.concatenate([shapely.get_coordinates(s, include_z=True) for s, x in zip(shapes, outline) if not x])
    structures = np.concatenate([s for s, x in zip(shapes, outline) if x])
    return points[points[:, 2] > 0], shapely.make_valid(shapely.force_2d(structures))


def road_heights(xy, points, structures):
    # plane fitted to the road surface points within 8 m of each node
    tree = cKDTree(points[:, :2])
    gap = tree.query(xy)[0]
    height = np.full(len(xy), np.nan)
    for i in np.flatnonzero(gap <= 5):
        near = points[tree.query_ball_point(xy[i], 8)]
        if len(near) < 6:
            continue
        A = np.column_stack([np.ones(len(near)), near[:, :2] - xy[i]])
        if np.linalg.matrix_rank(A, tol=1) < 3 and gap[i] > 1:
            A = A[:, :1]  # points on one line, use their mean
        plane = np.linalg.lstsq(A, near[:, 2], rcond=None)[0]
        error = near[:, 2] - A @ plane
        spread = 1.4826 * np.median(np.abs(error - np.median(error)))
        if spread <= 0.15 and np.abs(error).max() <= 1:
            height[i] = plane[0]

    # a node under a bridge would get the height of the bridge
    near = shapely.STRtree(structures).query(shapely.points(xy), predicate="dwithin", distance=10)[0]
    height[near] = np.nan
    return height


def slope_ahead(xy, bearing, points):
    # slope (%) of the road surface over the 30 m in front of a photo
    ahead = np.array([np.sin(np.radians(bearing)), np.cos(np.radians(bearing))])
    offset = points[:, :2] - xy
    x, y = offset @ ahead, offset @ [-ahead[1], ahead[0]]
    k = (x >= -3) & (x <= 33) & (np.abs(y) <= 9) & (np.hypot(x - 15, y) <= 22)
    A, z, keep = np.column_stack([np.ones(k.sum()), x[k], y[k]]), points[k, 2], slice(None)
    for _ in range(4):
        plane = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0]
        error = z - A @ plane
        error = np.abs(error - np.median(error))
        keep = error <= max(0.25, 3 * 1.4826 * np.median(error))
    return 100 * plane[1]


def surveyed_links(net, height, spot=None):
    # each walkway once, steps left out
    k = (net.a < net.b) & ~net.steps & np.isfinite(height[net.a]) & np.isfinite(height[net.b])
    if spot is not None:
        k &= spot[net.a] != spot[net.b]
    a, b = net.a[k], net.b[k]
    table = pd.DataFrame({"length": net.length[k], "survey": np.abs(height[b] - height[a]) / net.length[k]})
    for s in SOURCES:
        table[s] = np.abs(net.slope(s)[k])
    return table, (net.lon[a] + net.lon[b]) / 2, (net.lat[a] + net.lat[b]) / 2


photos = pd.read_csv(TABLES / "photo_slopes.csv", dtype={"u": "Int64", "v": "Int64"}).query("accepted")
table7, errors, agreement = [], [], []
for region in REGIONS:
    net = Network(region)
    xy = to_meters(net.lon, net.lat)
    height, spot = net.spot_heights()
    points, structures = road_map(region)
    links, lon, lat = surveyed_links(net, height, spot)
    roads, road_lon, road_lat = surveyed_links(net, road_heights(xy, points, structures))
    short = (roads.length < 30).to_numpy()
    print(region, len(links), "links with spot heights,", short.sum(), "main road links below 30 m")

    # Table 7
    steep, block = (links.survey > SLOPE_LIMIT).to_numpy(), blocks(lon, lat)
    short_steep, short_block = (roads.survey > SLOPE_LIMIT)[short], blocks(road_lon[short], road_lat[short])
    outcomes = {}
    for s in SOURCES:
        over = (links[s] > SLOPE_LIMIT).to_numpy()
        outcomes[s] = {"found": (over & steep, steep, block), "wrongly_excluded": (over & ~steep, ~steep, block),
                       "incorrect": (over != steep, np.ones(len(links)), block),
                       "incorrect_short": ((roads[s][short] > SLOPE_LIMIT) != short_steep, np.ones(short.sum()), short_block)}
        row = {"region": region, "source": s, "steep_links": steep.sum()}
        for name, (x, of, b) in outcomes[s].items():
            row[name] = 100 * x.sum() / of.sum()
            if s != "google":
                diff = x.astype(float) - outcomes["google"][name][0]
                row[f"{name}_p"] = interval(bootstrap(diff, b, of))["p"]
        table7.append(row)

    # median absolute difference from the surveyed slope
    for name, x in {"spot heights": links, "spot heights, steep": links[steep], "main roads >= 30 m": roads[~short],
                    "main roads < 30 m": roads[short]}.items():
        errors.append({"region": region, "links": name, "n": len(x),
                       **{s: 100 * (x[s] - x.survey).abs().median() for s in SOURCES}})

    google, glo30 = links.google > SLOPE_LIMIT, links.glo30_point > SLOPE_LIMIT
    agreement.append({"region": region, "same": (google == glo30).sum(), "one_only": (google != glo30).sum(),
                      "same_and_correct": 100 * (google == steep)[google == glo30].mean(),
                      "one_only_and_steep": 100 * steep[google != glo30].mean()})

    if region == "jeju":
        # photo slopes against the surveyed slope of the same road
        check = pd.read_csv(DATA / "photos/photos.csv").merge(photos.query("use == 'check'")[["photo", "slope"]])
        spots = to_meters(check.lon, check.lat)
        survey = [slope_ahead(p, b, points) for p, b in zip(spots, check.bearing)]
        gap = np.abs(check.slope - survey)
        print(len(gap), "photos, difference from the survey: median", round(np.median(gap), 2),
              "90th percentile", round(np.percentile(gap, 90), 2), "steepest", round(np.abs(survey).max(), 1))

        # links checked with photos, median of their photos
        steep = photos.query("use == 'link'").groupby(["u", "v", "key"]).slope.agg(lambda x: x.abs().median())
        k = pd.MultiIndex.from_arrays([net.links.u.astype(int), net.links.v.astype(int), net.links.key.astype(int)])
        k = k.get_indexer(steep.index)
        seen = pd.DataFrame({"length": net.length[k], "photo": steep.to_numpy() > 8,
                             **{s: np.abs(net.slope(s)[k]) > SLOPE_LIMIT for s in MAIN}})
        seen["below_30m"] = seen.length < 30
        save(seen.groupby(["google", "glo30_point", "below_30m"]).photo.agg(["size", "sum"])
             .rename(columns={"size": "links", "sum": "over_8_in_photos"}).reset_index(), "photo_links")

save(table7, "table7_survey")
save(errors, "slope_difference_from_survey")
save(agreement, "agreement_with_survey")
