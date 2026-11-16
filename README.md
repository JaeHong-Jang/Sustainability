# Effect of Elevation Data Source on Wheelchair Routing in OpenStreetMap Pedestrian Networks

Code and data for the manuscript by JaeHong Jang, Eunjeong Ko, Jaehwan Kim and Jisup Shim.

The study applies two elevation data sources (Google Elevation API and Copernicus DEM GLO-30)
to the same OpenStreetMap pedestrian networks of Jeju and Daejeon, South Korea, screens the
links by slope, steps and width, and compares the routes of the same origin–destination (O-D)
pairs before and after screening.

## Quick start

```bash
pip install -r requirements.txt
python run_all.py --skip-maps     # steps 3-8 and the comparison with the manuscript, about 1 minute

# steps 3-7 alone need only:  pip install networkx numpy pandas scipy
```

`run_all.py` without `--skip-maps` also draws Figure 2; this needs `rasterio` and downloads
three GLO-30 tiles (about 85 MB) to `data/dem` on first use.

The last step, `check_manuscript_values.py`, compares 222 values of Tables 1–4 and Sections
4.1–4.3 with the regenerated tables and reports any difference.

> The Google elevation files (`data/elevation/*_google.csv`) are not part of the public
> repository; see [Data](#data). Steps 3, 5 and 7 need them. Without them, `run_all.py` skips
> those steps and works from the tables shipped in `results`: it rebuilds the summary tables
> (step 6), compares them with the manuscript and redraws Figures 4 and 5.

## Folder layout

```
01_build_network.py         download the OSM pedestrian networks              (Section 2.2)
02_extract_elevation.py     node elevations: GLO-30 point/bilinear, Google    (Sections 2.3, 3.1)
03_link_screening.py        excluded links and agreement between the sources  (Sections 3.2, 4.1)
04_sample_od_pairs.py       six samples of 60 O-D pairs per region            (Section 3.3)
05_route_analysis.py        route status of every O-D pair after screening    (Section 3.3)
06_route_summary.py         Tables 3-4, paired tests                          (Sections 4.2, 4.3)
07_threshold_sweep.py       slope threshold varied from 4 % to 16 %           (Section 4.3)
08_figures.py               Figures 2, 4 and 5
check_manuscript_values.py  compare the regenerated tables with the manuscript
run_all.py                  run steps 3-8 and the check

wheelroute/                 shared code
    config.py               paths and settings (regions, thresholds, seeds)
    network.py              load the network, compute link slopes (Equation 1)
    screening.py            screening rules: steps, slope, width
    sampling.py             distance-stratified O-D sampling
    routing.py              baseline route, route status, detour ratio (Equations 3-6)
    stats.py                Jaccard index, Wilcoxon signed-rank and exact McNemar tests
    dem.py                  load the GLO-30 tiles

data/                       inputs (see below)
results/                    outputs of steps 3-8
```

## Where each result comes from

| Manuscript | Script | Output file |
|---|---|---|
| Table 1 | `03_link_screening.py` | `results/tables/table1_accessibility_tags.csv` |
| Table 2; bilinear totals (Section 4.3) | `03_link_screening.py` | `results/tables/table2_excluded_links.csv` |
| Links over 8 %: overlap, Jaccard index (Sections 4.1, 4.3) | `03_link_screening.py` | `results/tables/slope_agreement.csv` |
| Disagreement by link length (Section 4.1) | `03_link_screening.py` | `results/tables/disagreement_by_length.csv` |
| Links with both endpoints in one cell (Section 4.3) | `03_link_screening.py` | `results/tables/same_cell_links.csv` |
| Point sampling vs bilinear interpolation (Section 4.3) | `03_link_screening.py` | `results/tables/extraction_method_difference.csv` |
| Table 3 | `06_route_summary.py` | `results/tables/table3_rerouting.csv` |
| Table 4 | `06_route_summary.py` | `results/tables/table4_exposure_detour.csv` |
| Wilcoxon signed-rank tests (Sections 4.2, 4.3) | `06_route_summary.py` | `results/tables/paired_detour_tests.csv` |
| Exact McNemar test (Section 4.3) | `06_route_summary.py` | `results/tables/traversal_mcnemar.csv` |
| P2 and bilinear route results (Section 4.3) | `06_route_summary.py` | `results/tables/scenario_summary.csv` |
| Figure 2 | `08_figures.py` | `results/figures/figure2_<region>.png` |
| Figure 4 | `06_route_summary.py`, `08_figures.py` | `results/tables/route_status_transitions.csv`, `results/figures/figure4_status_change.png` |
| Figure 5 | `07_threshold_sweep.py`, `08_figures.py` | `results/tables/threshold_sweep.csv`, `results/figures/figure5_<region>.png` |

`results/route_results.csv` holds one row per O-D pair and evaluated case (1,920 rows); the
tables of step 6 are computed from it. All six samples are evaluated for P1 with Google and
GLO-30 point sampling; the bilinear variant and P2 are evaluated for the main sample only.

Figures 1 and 3 are schematic diagrams and are not produced by code. Figures 4 and 5 are
drawn from the same numbers as in the manuscript, but fonts and label positions may differ
from the typeset versions. In Figure 2 the Daejeon boundary is the administrative boundary;
for Jeju, an island, the boundary drawn is the coastline (land/sea edge of GLO-30).

## Data

| File | Content | Source and licence |
|---|---|---|
| `data/network/<region>_nodes.csv` | node ID, longitude, latitude | © OpenStreetMap contributors, ODbL 1.0 |
| `data/network/<region>_links.csv` | directed links: end nodes, length (m), OSM way ID, accessibility tags | © OpenStreetMap contributors, ODbL 1.0 |
| `data/network/<region>_link_shapes.csv` | link geometry, used only for Figure 2 | © OpenStreetMap contributors, ODbL 1.0 |
| `data/boundary/daejeon_boundary.geojson` | administrative boundary (OSM relation 2349984, retrieved through Nominatim), used only for Figure 2 | © OpenStreetMap contributors, ODbL 1.0 |
| `data/elevation/<region>_glo30.csv` | GLO-30 elevation of every node (point sampling and bilinear interpolation) and the grid cell containing it | Copernicus DEM GLO-30, © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA; https://doi.org/10.5270/ESA-c5d3d65 |
| `data/elevation/<region>_google.csv` | Google elevation of every node | **not distributed**: Google Maps Platform Terms of Service |
| `data/od_samples/<region>_seed<seed>.csv` | the six O-D samples (output of step 4) | generated |

`<region>` is `jeju` or `daejeon`. The networks are the OSM snapshots of 31 January 2026
(Jeju: 41,323 nodes, 117,280 directed links) and 20 March 2026 (Daejeon: 46,047 nodes,
130,654 directed links).

**Do not re-sort the node and link files.** The O-D samples are drawn by position in the node
list, and equally long routes are resolved by link order.

### Google elevations

The elevations returned by the Google Elevation API cannot be redistributed. To obtain them,
run

```bash
export GOOGLE_API_KEY=YOUR_KEY          # Windows PowerShell: $env:GOOGLE_API_KEY = "YOUR_KEY"
python 02_extract_elevation.py --source google
```

which queries the coordinates in `data/network/<region>_nodes.csv` (rounded to six decimals,
512 locations per request). The API reports no data version or acquisition date, so values
retrieved now may differ from those used in the manuscript, and the Google-based results may
then differ as well.

## What can be reproduced exactly

| Step | Reproducibility |
|---|---|
| 1. Network download | Not repeatable: OSM changes over time. The snapshots analysed are in `data/network`. |
| 2. GLO-30 elevations | Exact: re-running the step reproduces `data/elevation/<region>_glo30.csv`. |
| 2. Google elevations | Depends on the API at the time of the query (see above). |
| 3–7. Analysis | Exact, given the files in `data`. The O-D samples are fixed by the seeds in `wheelroute/config.py`; step 4 stops if a newly drawn sample differs from the shipped one. |

"Exact" refers to the values, with the package versions in `requirements.txt`. With other
versions the last digit of a p-value may differ (observed with SciPy 1.18), and line endings
of the CSV files depend on the operating system.

## Software

Python 3.14 with the package versions in `requirements.txt`. Steps 3–7 need only `networkx`,
`numpy`, `pandas` and `scipy`; step 8 needs `matplotlib` (and `rasterio` for Figure 2);
step 1 needs `osmnx`, step 2 `rasterio` (and `osmnx` for the Google query).

The Wilcoxon signed-rank tests use `scipy.stats.wilcoxon(..., zero_method="pratt")`; the exact
McNemar test is a two-sided binomial test on the discordant pairs.
