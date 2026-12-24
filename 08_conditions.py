import numpy as np

from common import DATA, MAIN, REGIONS, SLOPE_LIMIT, Network, bootstrap, interval, pair_distances, save

STEEP_LENGTH = 61  # m, longest 5-8.33% segment on US outdoor trails

sweep, table6, windows, counts, pieces = [], [], [], [], []
for region in REGIONS:
    net = Network(region)
    o, d, block = net.pairs()
    n = len(o)
    route = np.load(DATA / f"od_pairs/{region}_routes.npz")
    pair, link = route["pair"], route["link"]
    slope = {s: net.slope(s) for s in MAIN}

    def traversing(excluded):
        return np.bincount(pair, excluded[link], n) > 0

    def disconnected(excluded):
        part = net.components(excluded)
        return part[o] != part[d]

    def compare(x):
        diff = x["glo30_point"].astype(float) - x["google"]
        return interval(bootstrap(diff, block))

    # Figure 6, slope threshold 4-16%
    for limit in np.arange(4, 16.01, 0.25):
        for name, outcome in {"traversing": traversing, "disconnected": disconnected}.items():
            x = {s: outcome(net.barrier | (np.abs(slope[s]) > limit / 100)) for s in MAIN}
            p = compare(x)["p"]
            for s in MAIN:
                band = interval(bootstrap(x[s], block, seed=11))
                sweep.append({"region": region, "threshold": limit, "outcome": name, "source": s,
                              "percent": 100 * x[s].mean(), "low": band["low"], "high": band["high"], "p": p})

    # Table 6, disconnected pairs under other rules
    rules = {}
    for name, limit, shortest in [("8%", SLOPE_LIMIT, 0), ("1:18", 1 / 18, 0), ("no slope rule below 30 m", SLOPE_LIMIT, 30)]:
        rules[name] = {s: disconnected(net.barrier | ((np.abs(slope[s]) > limit) & (net.length >= shortest))) for s in MAIN}
    for name, up, down in [("manual wheelchair", 0.08, 0.10), ("powered wheelchair", 0.10, 0.12)]:
        rules[name] = {}
        for s in MAIN:
            graph = net.graph(net.barrier | (slope[s] > up) | (slope[s] < -down))[0]
            rules[name][s] = np.isinf(pair_distances(graph, o, d))
    # shortest possible length over 8%, the small constant keeps flat links in the graph
    rules["61 m over 8% allowed"] = {}
    for s in MAIN:
        steep = np.where(np.abs(slope[s]) > SLOPE_LIMIT, net.length, 0) + 1e-7
        length = pair_distances(net.graph(net.barrier, steep)[0], o, d, limit=STEEP_LENGTH + 1)
        rules["61 m over 8% allowed"][s] = length > STEEP_LENGTH + 0.01
    table6 += [{"region": region, "rule": name, **{s: 100 * x[s].mean() for s in MAIN}, "p": compare(x)["p"]}
               for name, x in rules.items()]

    # 90 m means with the 3 x 3 windows shifted
    google = disconnected(net.excluded("google"))
    for shift in ["", *(f"_{i}{j}" for i in range(3) for j in range(3) if i + j)]:
        lost = disconnected(net.excluded(f"glo30_mean90{shift}"))
        diff = lost.astype(float) - google
        windows.append({"region": region, "shift": shift[1:] or "00", "disconnected": lost.sum(),
                        "diff": 100 * diff.mean(), **interval(bootstrap(diff, block))})

    # links per baseline route (Section 4.2)
    out = {s: net.excluded(s) for s in MAIN}
    size, hit = np.bincount(pair, minlength=n), traversing(out["glo30_point"])
    counts.append({"region": region, "median_links": np.median(size), "below_20": 100 * hit[size < 20].mean(),
                   "from_40": 100 * hit[size >= 40].mean(),
                   "not_excluded_by_google": 100 * (~out["google"])[link][out["glo30_point"][link]].mean()})

    # where the disconnected pairs are cut off
    for s in MAIN:
        part = net.components(out[s])
        members = np.bincount(part)
        lost = part[o] != part[d]
        a, b = part[o[lost]], part[d[lost]]
        small = np.where(members[a] <= members[b], a, b)
        border = out[s] & (net.a < net.b) & (part[net.a] != part[net.b])
        cut = np.bincount(np.r_[part[net.a[border]], part[net.b[border]]], minlength=len(members))
        pieces.append({"region": region, "source": s, "lost": lost.sum(),
                       "one_end_in_main_part": 100 * ((a == members.argmax()) | (b == members.argmax())).mean(),
                       "median_excluded_walkways_around": np.median(cut[small])})

save(sweep, "figure6_thresholds")
save(table6, "table6_other_rules")
save(windows, "mean90_windows")
save(counts, "links_per_route")
save(pieces, "disconnected_parts")
