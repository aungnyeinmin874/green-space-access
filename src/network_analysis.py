"""
STEP 6 — WALKING-NETWORK ACCESS  (advanced technique: network analysis)
=======================================================================
Measures the real walking distance from every grid cell to the nearest
park along the street/footpath network.

Method (one shortest-path run instead of thousands):
    1. Park entrances: sample points every 50 m along each park boundary
       and snap them to the nearest street node (max 100 m away).
    2. Add one virtual "PARKS" node joined to every entrance node, with
       edge length = the snapping distance.
    3. Run Dijkstra's shortest-path algorithm ONCE from "PARKS".
       The result is the walking distance from every street node to its
       nearest park (because walking networks are two-way).
    4. Each grid cell takes the distance of its nearest street node,
       plus the walk from the cell centre to that node.
    5. Convert distance to walking time with config.WALK_SPEED_KMH.

Parameters and why (put this in the report):
    PARK_ENTRANCE_SPACING_M = 50  -> OSM rarely maps park gates; dense
                                    boundary sampling approximates them.
    MAX_SNAP_DISTANCE_M = 100     -> farther points have no real access.
    WALK_SPEED_KMH = 4.5          -> conservative planning walking speed.
"""

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd

import config

SUPER_SOURCE = "PARKS"


# ---------------------------------------------------------------------------
# 1–2. Park entrances and the virtual source node
# ---------------------------------------------------------------------------
def find_park_entrances(graph, parks: gpd.GeoDataFrame,
                        spacing=config.PARK_ENTRANCE_SPACING_M,
                        max_snap=config.MAX_SNAP_DISTANCE_M) -> pd.DataFrame:
    """Return a table of entrance points: park_id, node, snap_dist_m."""
    rows = []
    for park_id, geom in zip(parks["park_id"], parks.geometry):
        polygons = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        for poly in polygons:
            ring = poly.exterior
            n_points = max(int(ring.length // spacing), 4)
            for d in np.linspace(0, ring.length, n_points, endpoint=False):
                p = ring.interpolate(d)
                rows.append((park_id, p.x, p.y))

    pts = pd.DataFrame(rows, columns=["park_id", "x", "y"])
    nodes, dists = ox.distance.nearest_nodes(graph, pts["x"], pts["y"], return_dist=True)
    pts["node"], pts["snap_dist_m"] = nodes, dists
    pts = pts[pts["snap_dist_m"] <= max_snap]

    # one row per (park, node): keep the shortest snap
    return (pts.sort_values("snap_dist_m")
               .drop_duplicates(["park_id", "node"])
               .reset_index(drop=True))


def _graph_with_super_source(graph, entrances: pd.DataFrame):
    """Copy the graph and connect a virtual PARKS node to every entrance."""
    g = graph.copy()
    g.add_node(SUPER_SOURCE)
    best = entrances.groupby("node")["snap_dist_m"].min()
    for node, dist in best.items():
        g.add_edge(SUPER_SOURCE, node, length=float(dist))
    return g


# ---------------------------------------------------------------------------
# 3. Shortest path from all parks at once
# ---------------------------------------------------------------------------
def distance_from_parks(graph, entrances: pd.DataFrame) -> dict:
    """Return {street node: walking distance (m) to the nearest park}."""
    g = _graph_with_super_source(graph, entrances)
    dist = nx.single_source_dijkstra_path_length(g, SUPER_SOURCE, weight="length")
    dist.pop(SUPER_SOURCE, None)
    return dist


# ---------------------------------------------------------------------------
# 4–5. Attach network distance and walking time to grid cells
# ---------------------------------------------------------------------------
def add_network_distance(grid: gpd.GeoDataFrame, graph,
                         node_dist: dict) -> gpd.GeoDataFrame:
    """Add nearest_node, access_dist_m and dist_network_m to each cell.

    Cells whose nearest node cannot reach any park get dist_network_m = inf.
    """
    grid = grid.copy()
    centres = grid.geometry.centroid
    nodes, access = ox.distance.nearest_nodes(graph, centres.x, centres.y, return_dist=True)
    grid["nearest_node"] = nodes
    grid["access_dist_m"] = access
    network = np.array([node_dist.get(n, np.inf) for n in nodes])
    grid["dist_network_m"] = grid["access_dist_m"] + network
    return grid


def metres_per_minute(speed_kmh: float) -> float:
    return speed_kmh * 1000 / 60


def add_walk_time(grid: gpd.GeoDataFrame,
                  speed_kmh: float = config.WALK_SPEED_KMH,
                  times=config.WALK_TIMES_MIN) -> gpd.GeoDataFrame:
    """Add walk_min and boolean within_<t>min columns (network service areas)."""
    grid = grid.copy()
    grid["walk_min"] = grid["dist_network_m"] / metres_per_minute(speed_kmh)
    for t in times:
        grid[f"within_{t}min"] = grid["walk_min"] <= t
    return grid


def street_edges_with_walk_time(graph, node_dist: dict,
                                speed_kmh: float = config.WALK_SPEED_KMH) -> gpd.GeoDataFrame:
    """Street segments coloured by walk time to the nearest park (for maps)."""
    edges = ox.graph_to_gdfs(graph, nodes=False).reset_index()
    d_u = edges["u"].map(node_dist)
    d_v = edges["v"].map(node_dist)
    edges["walk_min"] = np.fmin(d_u, d_v) / metres_per_minute(speed_kmh)
    return edges[["u", "v", "length", "walk_min", "geometry"]]
