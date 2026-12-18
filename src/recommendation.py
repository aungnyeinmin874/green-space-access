"""
STEP 10 — RECOMMENDATION  (decision support)
============================================
Turns the results into a practical decision: WHERE should the city add
new pocket parks to give the most people a 10-minute walk to green space?

Greedy site-selection (a simple location-allocation heuristic):
    1. Candidates = the most populated cells that are currently
       further than the walking-time threshold from any park.
    2. For each candidate, find every cell that would come within the
       threshold if a park were built there (Dijkstra with a cutoff).
    3. Pick the candidate that newly covers the most people.
    4. Mark those people as covered and repeat for the next park.
"""

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd

import config
from src.network_analysis import metres_per_minute


def underserved_cells(grid: gpd.GeoDataFrame,
                      time_min: float = max(config.WALK_TIMES_MIN)) -> gpd.GeoDataFrame:
    """Cells with people living beyond `time_min` minutes' walk of a park."""
    mask = (grid["walk_min"] > time_min) & (grid["population"] > 0)
    return grid[mask].sort_values("population", ascending=False)


def select_new_park_sites(graph, grid: gpd.GeoDataFrame,
                          n_new: int = config.N_NEW_PARKS,
                          n_candidates: int = config.N_CANDIDATE_CELLS,
                          time_min: float = max(config.WALK_TIMES_MIN),
                          speed_kmh: float = config.WALK_SPEED_KMH) -> gpd.GeoDataFrame:
    """Return the chosen sites with the population each one newly serves."""
    max_dist = time_min * metres_per_minute(speed_kmh)
    unserved = underserved_cells(grid, time_min)
    candidates = unserved.head(n_candidates)

    # cells grouped by nearest street node -> fast lookup
    cell_node = grid[["cell_id", "nearest_node", "access_dist_m", "population"]]

    # For each candidate: which unserved cells would it cover?
    coverage = {}
    for _, cand in candidates.iterrows():
        reach = nx.single_source_dijkstra_path_length(
            graph, cand["nearest_node"], cutoff=max_dist, weight="length")
        d = cell_node["nearest_node"].map(reach) + cell_node["access_dist_m"]
        covered_ids = set(cell_node.loc[d <= max_dist, "cell_id"])
        coverage[cand["cell_id"]] = covered_ids & set(unserved["cell_id"])

    pop = grid.set_index("cell_id")["population"]
    already_served, chosen_ids, chosen = set(), set(), []
    for rank in range(1, n_new + 1):
        gains = {cid: pop[list(cells - already_served)].sum()
                 for cid, cells in coverage.items() if cid not in chosen_ids}
        if not gains or max(gains.values()) <= 0:
            break
        best_id = max(gains, key=gains.get)
        already_served |= coverage[best_id]
        chosen_ids.add(best_id)
        chosen.append({"rank": rank, "cell_id": best_id,
                       "new_people_served": round(gains[best_id])})

    if not chosen:
        return gpd.GeoDataFrame(columns=["rank", "cell_id", "new_people_served", "geometry"],
                                geometry="geometry", crs=grid.crs)

    sites = pd.DataFrame(chosen)
    total = grid["population"].sum()
    sites["cumulative_people"] = sites["new_people_served"].cumsum()
    sites["coverage_gain_pct_points"] = (100 * sites["cumulative_people"] / total).round(1)
    geoms = grid.set_index("cell_id").loc[sites["cell_id"]].geometry.centroid.values
    return gpd.GeoDataFrame(sites, geometry=geoms, crs=grid.crs)
