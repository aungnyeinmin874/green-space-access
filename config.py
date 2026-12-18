"""
config.py — ALL project settings live here.

Change the study area or any analysis parameter in this file only.
No other file contains hard-coded numbers, so the analysis is easy to
re-run and every parameter choice is documented in one place.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Study area
# ---------------------------------------------------------------------------
# Same approach as Week 11: a centre point + a distance.
# Centre = Rangsit University (latitude, longitude) — the Week 11 example point.
STUDY_AREA_NAME = "Rangsit University area, Pathum Thani"
CENTER_POINT = (13.9660, 100.5885)       # (latitude, longitude)

# The study area is a square of +/- this many metres around the centre
# (3,000 m -> a 6 km x 6 km area, about 36 km²). Small enough for a fast
# OpenStreetMap download, large enough to contain several neighbourhoods.
STUDY_HALF_SIZE_M = 3_000

# Projected CRS for all distance/area calculations.
# EPSG:32647 = WGS 84 / UTM zone 47N -> units are METRES.
# Correct zone for central Thailand (Bangkok, Pathum Thani, Nonthaburi).
TARGET_CRS = "EPSG:32647"

# Geographic CRS used by the raw data (latitude / longitude, degrees).
GEOGRAPHIC_CRS = "EPSG:4326"

# Edge effect: people living near the edge may use a park just outside the
# study area. Parks and streets are therefore downloaded for the area PLUS
# this margin, but population is only counted inside the study area.
EDGE_MARGIN_M = 1_000

# ---------------------------------------------------------------------------
# 2. Data sources
# ---------------------------------------------------------------------------
# OpenStreetMap tags that count as a public green space.
GREEN_SPACE_TAGS = {
    "leisure": ["park", "garden", "nature_reserve"],
    "landuse": ["recreation_ground", "village_green"],
}

# Ignore tiny green polygons (road verges, private lawns tagged as gardens).
# 1,000 m² ≈ a small pocket park; anything smaller is not a usable park.
MIN_PARK_AREA_M2 = 1_000

# Free OpenStreetMap (Overpass) servers. If one is busy or down, the next
# one is tried automatically. Put your favourite first.
OVERPASS_SERVERS = [
    "https://overpass-api.de/api",           # main public server
    "https://overpass.private.coffee/api",   # backup server
]
DOWNLOAD_ROUNDS = 3          # try the whole server list this many times
DOWNLOAD_WAIT_SECONDS = 30   # wait before the next round (doubles each round)

# WorldPop 2020, 100 m resolution, "constrained" (people placed only inside
# mapped buildings/settlements) and UN-adjusted totals. ~19 MB.
WORLDPOP_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/"
    "2020/BSGM/THA/tha_ppp_2020_UNadj_constrained.tif"
)

# ---------------------------------------------------------------------------
# 3. Analysis parameters (justify these in the report!)
# ---------------------------------------------------------------------------
# Size of the square analysis grid cells (metres).
# 250 m is fine enough to show neighbourhood differences but coarser than
# the 100 m population raster, so each cell contains several raster pixels.
GRID_CELL_SIZE_M = 250

# Straight-line buffer distances (metres). 500 m ≈ 5–7 min walk,
# 1,000 m ≈ 10–15 min walk — the two distances asked for in the brief.
BUFFER_DISTANCES_M = [500, 1000]

# Walking speed used for the main result (km/h).
# 4.5 km/h is a common planning value; it is slower than a fit adult
# (~5 km/h) to allow for children, older people and hot weather.
WALK_SPEED_KMH = 4.5

# Walking-time thresholds (minutes) for the network service areas.
WALK_TIMES_MIN = [5, 10]

# Speeds tested in the sensitivity analysis (km/h).
SENSITIVITY_SPEEDS_KMH = [4.0, 4.5, 5.0]

# Park "entrances": points sampled along each park boundary every N metres
# and snapped to the nearest walkable street node.
PARK_ENTRANCE_SPACING_M = 50

# A park entrance point further than this from any street is ignored
# (park is not reachable from the mapped network there).
MAX_SNAP_DISTANCE_M = 100

# Hotspot analysis (Week 12): Local Moran's I on walking time per cell.
MORAN_PERMUTATIONS = 999     # permutation test, as in the Week 12 lab
MORAN_SIGNIFICANCE = 0.05    # exploratory p-value threshold
RANDOM_SEED = 42

# Recommendation: how many new park sites to propose, and how many of the
# most underserved cells to consider as candidates.
N_NEW_PARKS = 3
N_CANDIDATE_CELLS = 40

# ---------------------------------------------------------------------------
# 4. Folders
# ---------------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
FIGURE_DIR = PROJECT_DIR / "outputs" / "figures"
TABLE_DIR = PROJECT_DIR / "outputs" / "tables"

for folder in (DATA_DIR, FIGURE_DIR, TABLE_DIR):
    folder.mkdir(parents=True, exist_ok=True)
