import osmnx as ox
import pandas as pd

from common import DATA

# gives today's network, the ones used in the paper are in data/network
PLACES = {"jeju": "Jeju Special Self-Governing Province, South Korea", "daejeon": "Daejeon, South Korea"}
OUT = DATA / "network_today"
TAGS = ["highway", "width", "sidewalk:width", "sidewalk:left:width", "sidewalk:right:width",
        "sidewalk:both:width", "conveying", "surface", "wheelchair", "smoothness"]


def text(value):
    # simplified links can carry several values
    if isinstance(value, list):
        return ";".join(map(str, value))
    return "" if value is None else value


ox.settings.useful_tags_way = list({*ox.settings.useful_tags_way, *TAGS})
OUT.mkdir(parents=True, exist_ok=True)

for region, place in PLACES.items():
    boundary = ox.geocode_to_gdf(place).geometry.iloc[0]
    G = ox.graph_from_polygon(boundary, network_type="walk", retain_all=True)

    nodes = [(node, d["x"], d["y"]) for node, d in G.nodes(data=True)]
    links = [(u, v, key, d["length"], text(d.get("osmid")), *(text(d.get(tag)) for tag in TAGS))
             for u, v, key, d in G.edges(keys=True, data=True)]
    pd.DataFrame(nodes, columns=["node_id", "lon", "lat"]).to_csv(OUT / f"{region}_nodes.csv", index=False)
    pd.DataFrame(links, columns=["u", "v", "key", "length_m", "osm_way_id", *TAGS]).to_csv(
        OUT / f"{region}_links.csv", index=False)
    print(region, len(nodes), "nodes", len(links), "links")
