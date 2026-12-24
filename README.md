# Effect of Elevation Data Source on Wheelchair Routing in OpenStreetMap Pedestrian Networks

Code and data for the manuscript by JaeHong Jang, Eunjeong Ko, Jaehwan Kim and Jisup Shim.

We compute the slope of every pedestrian link in Jeju and Daejeon, South Korea, from the Google Elevation API and from Copernicus DEM GLO-30, exclude links steeper than 8%, and compare the routes of the same 10,000 origin-destination (O-D) pairs in each region.

## How to run

```
pip install -r requirements.txt
python 02_elevation.py
python 03_links.py
...
```

We used Python 3.14. Run the scripts from this folder, in the order of their numbers. Without the Google elevations only steps 1, 2, 4, 7, 9 and 12 (Figures 4 to 6) run, but the results we got are already in `results`, so every table and figure can be checked.

| Script | What it does | In the paper | Not in this repository |
|---|---|---|---|
| `01_download_network.py` | download the OSM walking networks | Section 2.2 | |
| `02_elevation.py` | elevation of every node | Sections 2.3, 3.1 | Google key and FABDEM tiles (optional) |
| `03_links.py` | tags, excluded links, agreement between sources | Tables 1, 2, Section 4.1, data of Figure 4 | Google |
| `04_od_pairs.py` | draw 10,000 O-D pairs per region | Section 3.3 | |
| `05_routes.py` | baseline routes, route status and detours | Section 3.3, Table 5 (excluded links) | Google, FABDEM |
| `06_all_pairs.py` | the same outcomes for all 164.5 million eligible pairs | Table 3 | Google |
| `07_route_tables.py` | tables and tests from the results of step 5 | Tables 3, 4, 5, data of Figure 5 | |
| `08_conditions.py` | thresholds from 4% to 16% and other rules | Table 6, Sections 4.2, 4.3, data of Figure 6 | Google |
| `09_photo_slopes.py` | road slopes from street-level photographs | Sections 3.3, 4.4 | |
| `10_survey.py` | comparison with surveyed elevations and photographs | Table 7, Section 4.4 | Google, FABDEM, survey data |
| `11_probability.py` | links excluded by probability, links in the same 500 m cell share a random number | Table 6 | Google, survey data |
| `12_figures.py` | figures | Figures 4 to 7 | Google (Figure 7 only) |

`common.py` has the network, screening and bootstrap functions, `photo.py` the slope measurement on a photograph. Figures 1 to 3 are not made by these scripts.

On a 24-core desktop step 6 takes about two minutes and the others a minute or less. The first time, step 2 downloads 106 MB of elevation tiles and step 9 downloads 498 photographs (263 MB).

## Data

| File | Content |
|---|---|
| `data/network` | OSM walking networks of 31 January 2026 (Jeju) and 20 March 2026 (Daejeon) |
| `data/elevation/*_glo30.csv` | GLO-30 at each node: cell value, bilinear interpolation, and 90 m means for nine positions of the 3 x 3 window |
| `data/elevation/*_srtm.csv` | SRTM at each node, bilinear interpolation |
| `data/od_pairs` | the O-D pairs, and the links of their baseline routes (row numbers of the link file) |
| `data/photos/photos.csv` | the photographs we selected, the links they show, the direction of the link relative to the camera and the camera's gravity reading |
| `results/routes_*.csv.gz` | 5 km block, baseline length, and the status, excluded-link share and detour ratio for each elevation source, in the row order of `data/od_pairs` |
| `results/tables`, `results/figures` | output of the scripts |

OSM changes every day, so step 1 writes to `data/network_today` and leaves our networks alone. Don't sort the network files, the O-D draw and the route files use row numbers.

Some inputs may not be redistributed. To run the steps that use them, put them here:

- Google elevations, `data/elevation/<region>_google.csv`: set `GOOGLE_API_KEY` and run `02_elevation.py`. It asks for the node coordinates of the network files, rounded to six decimals. We downloaded them on 11 March 2026 (Jeju) and 20 March 2026 (Daejeon). Google does not report a data version, so the values may have changed since then.
- FABDEM V1-2 tiles, `data/dem`: https://doi.org/10.5523/bris.s5hqmjcdj8yo2ibzi9b4ew3sn (CC BY-NC-SA 4.0), then run `02_elevation.py`.
- Spot heights of the national base map (1:5,000), `data/survey/<region>_spot_heights.shp` in EPSG:5179, height in the column `alpt_hg`: https://www.vworld.kr
- High-definition road map, `data/survey/<region>_road_map/<section>/*.shp` in EPSG:5179: on application to the National Geographic Information Institute of South Korea. We used the layers A2, A3, A4, B2, B3, NT2, PW1, RM1, RM2, RS1, RS2 and RS3.

## Sources

- Networks: © OpenStreetMap contributors, ODbL 1.0
- Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA, all rights reserved, https://doi.org/10.5270/ESA-c5d3d65
- SRTM: Terrain Tiles on AWS, https://registry.opendata.aws/terrain-tiles/
- Photographs: GOwin, Panoramax, CC BY-SA 4.0. Figure 7 is under the same license.
