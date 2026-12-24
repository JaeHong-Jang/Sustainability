import numpy as np
import pandas as pd

from common import MAIN, REGIONS, SOURCES, bootstrap, interval, resample, save

SEED = 20261223
LOST = ["endpoint removal", "disconnection"]


def quartiles(x):
    return dict(zip(["q1", "median", "q3", "max"], np.percentile(x, [25, 50, 75, 100])))


table3, table4, table5, moves, same = [], [], [], [], []
for region in REGIONS:
    routes = pd.read_csv(f"results/routes_{region}.csv.gz")
    block = routes.block.to_numpy()
    status = {s: routes[f"{s}_status"] for s in SOURCES}
    hit = {s: (routes[f"{s}_share"] > 0).to_numpy() for s in SOURCES}
    lost = {s: status[s].isin(LOST).to_numpy() for s in SOURCES}
    detour = {s: routes[f"{s}_detour"].to_numpy() for s in SOURCES}

    for source in MAIN:
        k = hit[source] & ~lost[source]
        table3.append({"region": region, "source": source, "traversing": hit[source].sum(),
                       "reroutable": (~lost[source]).sum(), **{x: (status[source] == x).sum() for x in LOST}})
        table4 += [{"region": region, "source": source, "indicator": "excluded-link share (%)",
                    "pairs": hit[source].sum(), **quartiles(100 * routes[f"{source}_share"][hit[source]])},
                   {"region": region, "source": source, "indicator": "detour ratio",
                    "pairs": k.sum(), **quartiles(detour[source][k])}]

    # detour ratios of the same pairs, alternative route under both sources
    members = [np.flatnonzero(block == b) for b in range(block.max() + 1)]
    for source in ["glo30_point", "glo30_bilinear"]:
        k = hit["google"] & hit[source] & ~lost["google"] & ~lost[source]
        diff = np.where(k, detour[source] - detour["google"], np.nan)
        medians = [np.nanmedian(diff[np.concatenate([members[b] for b in draw])]) for draw in resample(block, SEED)]
        table4.append({"region": region, "source": source, "indicator": "detour ratio - google", "pairs": k.sum(),
                       **quartiles(diff[k]), "longer": (diff[k] > 1e-9).sum(),
                       "equal": (np.abs(diff[k]) <= 1e-9).sum(), **interval(np.array(medians))})

    for source in SOURCES[1:]:
        row = {"region": region, "source": source, "traversing": hit[source].sum(),
               "reroutable": (~lost[source]).sum(), "disconnected": lost[source].sum(),
               "traversing_differs": 100 * (hit[source] != hit["google"]).mean()}
        for name, x in {"traversing": hit, "disconnected": lost}.items():
            diff = x[source].astype(float) - x["google"]
            row[f"{name}_diff"] = 100 * diff.mean()
            row |= {f"{name}_{key}": v for key, v in interval(bootstrap(diff, block, seed=SEED)).items()}
        table5.append(row)

    # only the elevation data differ, same 30 m grid and bilinear interpolation
    diff = lost["srtm_bilinear"].astype(float) - lost["glo30_bilinear"]
    same.append({"region": region, "srtm": 100 * lost["srtm_bilinear"].mean(),
                 "glo30": 100 * lost["glo30_bilinear"].mean(), "diff": 100 * diff.mean(),
                 **interval(bootstrap(diff, block, seed=SEED))})

    # Figure 5
    group = {s: np.where(lost[s], status[s], "reroutable") for s in MAIN}
    moves.append(pd.crosstab(group["google"], group["glo30_point"], rownames=["google"], colnames=["glo30_point"])
                 .stack().rename("pairs").reset_index().assign(region=region))

save(table3, "table3_route_status")
save(table4, "table4_share_and_detour")
save(table5, "table5_sources")
save(same, "srtm_vs_glo30")
save(pd.concat(moves), "figure5_status_change")
