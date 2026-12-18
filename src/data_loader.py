"""
STEP 2 — DATA COLLECTION
========================
Downloads the raw datasets and caches them in data/ so that the internet
is only needed the first time. Follows the Week 11 workflow:
centre point + distance, retry with backoff, download once and reuse.

    Dataset                Source                         Type
    ---------------------  -----------------------------  -----------------
    Study area             square around CENTER_POINT     polygon
    Parks / green spaces   OpenStreetMap (Overpass)       polygons
    Walking street network OpenStreetMap via OSMnx        graph (nodes+edges)
    Population             WorldPop 2020, 100 m           raster (GeoTIFF)
"""

import time

import geopandas as gpd
import osmnx as ox
import requests
from shapely.geometry import Point, box

import config

ox.settings.use_cache = True             # Week 11: cache repeated requests
ox.settings.log_console = False
ox.settings.requests_timeout = 300       # Week 11: 300 s request timeout
ox.settings.overpass_rate_limit = False  # mirrors do not all have a /status page

# Download a bit more than the study area (edge effect, see config.py).
DOWNLOAD_DIST_M = config.STUDY_HALF_SIZE_M + config.EDGE_MARGIN_M


# ---------------------------------------------------------------------------
# Reliable download: retry + backoff, switching servers (Week 11 slide 18)
# ---------------------------------------------------------------------------
def _download_from_osm(download_function, *args, **kwargs):
    """Call an OSMnx download function; if a server is busy, try the next one."""
    wait = config.DOWNLOAD_WAIT_SECONDS
    for round_no in range(1, config.DOWNLOAD_ROUNDS + 1):
        for server in config.OVERPASS_SERVERS:
            ox.settings.overpass_url = server
            try:
                return download_function(*args, **kwargs)
            except Exception:                    # server busy, timeout ... -> next server
                pass
        if round_no < config.DOWNLOAD_ROUNDS:
            print(f"    servers busy, retrying in {wait} s ...")
            time.sleep(wait)
            wait *= 2
    raise RuntimeError("Could not download from any OpenStreetMap server. "
                       "Check your internet connection or try again later.")


# ---------------------------------------------------------------------------
# Study area: a square around the centre point (no download needed)
# ---------------------------------------------------------------------------
def load_boundary() -> gpd.GeoDataFrame:
    """Return the square study area (EPSG:4326)."""
    lat, lon = config.CENTER_POINT
    centre = gpd.GeoSeries([Point(lon, lat)], crs=config.GEOGRAPHIC_CRS)   # Point(x=lon, y=lat)
    c = centre.to_crs(config.TARGET_CRS).iloc[0]                          # metres
    d = config.STUDY_HALF_SIZE_M
    square = box(c.x - d, c.y - d, c.x + d, c.y + d)
    return gpd.GeoDataFrame({"name": [config.STUDY_AREA_NAME]},
                            geometry=[square], crs=config.TARGET_CRS).to_crs(config.GEOGRAPHIC_CRS)


# ---------------------------------------------------------------------------
# Parks / green spaces
# ---------------------------------------------------------------------------
def load_green_spaces() -> gpd.GeoDataFrame:
    """Download OSM green-space features around the centre point."""
    path = config.DATA_DIR / "parks_raw.gpkg"
    if path.exists():
        return gpd.read_file(path)

    print("Downloading parks from OpenStreetMap ...")
    features = _download_from_osm(ox.features_from_point, config.CENTER_POINT,
                                  tags=config.GREEN_SPACE_TAGS, dist=DOWNLOAD_DIST_M)
    features = features.reset_index()

    # Keep only the columns we use; OSM has hundreds of optional tags.
    keep = ["element", "id", "name", "leisure", "landuse", "geometry"]
    for col in keep:
        if col not in features.columns:
            features[col] = None
    features = features[keep].rename(columns={"element": "osm_type", "id": "osm_id"})

    features.to_file(path, driver="GPKG")
    return features


# ---------------------------------------------------------------------------
# Walking network
# ---------------------------------------------------------------------------
def load_walk_network():
    """Download the walking network around the centre point (Week 11 style).

    Returns a NetworkX MultiDiGraph in EPSG:4326; edge 'length' is in metres.
    """
    path = config.DATA_DIR / "walk_network.graphml"
    if path.exists():
        return ox.io.load_graphml(path)

    print("Downloading walking network (can take a minute) ...")
    graph = _download_from_osm(ox.graph.graph_from_point, config.CENTER_POINT,
                               dist=DOWNLOAD_DIST_M, network_type="walk", simplify=True)
    ox.io.save_graphml(graph, filepath=path)    # Week 11: save and reuse
    return graph


# ---------------------------------------------------------------------------
# Population raster
# ---------------------------------------------------------------------------
def download_population_raster(url: str = config.WORLDPOP_URL):
    """Download the WorldPop GeoTIFF (once) and return its local path."""
    path = config.DATA_DIR / url.split("/")[-1]
    if path.exists():
        return path

    print("Downloading population raster (WorldPop, ~20 MB) ...")
    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        with open(path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    return path
