"""
STEP 8 — VALIDATION
===================
Three checks that show the results are trustworthy (rubric: "Result
validation and interpretation"):

    1. Baseline comparison  — straight-line buffer vs. walking network at
                              the SAME distance. The gap = over-estimate.
    2. Detour ratio         — network distance / straight-line distance.
                              Values near 1 mean direct streets; high values
                              mean barriers (canals, highways, gated estates).
    3. Sensitivity analysis — how much does coverage change if people walk
                              slower or faster (4.0 / 4.5 / 5.0 km/h)?
"""

import geopandas as gpd
import numpy as np
import pandas as pd

import config
from src.network_analysis import metres_per_minute


def population_coverage(grid: gpd.GeoDataFrame, mask) -> tuple:
    """Return (people covered, % of total population) for a boolean mask."""
    total = grid["population"].sum()
    covered = grid.loc[mask, "population"].sum()
    pct = 100 * covered / total if total > 0 else np.nan
    return covered, pct


# ---------------------------------------------------------------------------
# 1. Buffer vs network
# ---------------------------------------------------------------------------
def compare_buffer_vs_network(grid: gpd.GeoDataFrame,
                              distances=config.BUFFER_DISTANCES_M) -> pd.DataFrame:
    rows = []
    for d in distances:
        buf_people, buf_pct = population_coverage(grid, grid[f"in_buffer_{d}"])
        net_people, net_pct = population_coverage(grid, grid["dist_network_m"] <= d)
        rows.append({
            "Distance (m)": d,
            "Buffer: people covered": round(buf_people),
            "Buffer: % population": round(buf_pct, 1),
            "Network: people covered": round(net_people),
            "Network: % population": round(net_pct, 1),
            "Over-estimate (percentage points)": round(buf_pct - net_pct, 1),
        })
    return pd.DataFrame(rows)


def add_false_access_flag(grid: gpd.GeoDataFrame,
                          distance: int = max(config.BUFFER_DISTANCES_M)) -> gpd.GeoDataFrame:
    """Classify each cell: covered by both / buffer only ('false access') / neither."""
    grid = grid.copy()
    in_buf = grid[f"in_buffer_{distance}"]
    in_net = grid["dist_network_m"] <= distance
    grid["access_class"] = np.select(
        [in_buf & in_net, in_buf & ~in_net, ~in_buf & ~in_net],
        ["Both methods", "Buffer only (false access)", "Neither"],
        default="Network only",
    )
    return grid


# ---------------------------------------------------------------------------
# 2. Detour ratio
# ---------------------------------------------------------------------------
def detour_ratio_summary(grid: gpd.GeoDataFrame, min_straight_m: float = 100) -> pd.DataFrame:
    """Summary statistics of network / straight-line distance.

    Cells closer than `min_straight_m` are skipped (ratio is unstable when
    dividing by a tiny number).
    """
    ok = (grid["dist_straight_m"] >= min_straight_m) & np.isfinite(grid["dist_network_m"])
    ratio = grid.loc[ok, "dist_network_m"] / grid.loc[ok, "dist_straight_m"]
    return pd.DataFrame({
        "Statistic": ["Cells used", "Median", "Mean", "90th percentile", "Max"],
        "Detour ratio": [int(ok.sum()), ratio.median(), ratio.mean(),
                         ratio.quantile(0.9), ratio.max()],
    }).round(2)


# ---------------------------------------------------------------------------
# 3. Sensitivity to walking speed
# ---------------------------------------------------------------------------
def walking_speed_sensitivity(grid: gpd.GeoDataFrame,
                              speeds=config.SENSITIVITY_SPEEDS_KMH,
                              times=config.WALK_TIMES_MIN) -> pd.DataFrame:
    rows = []
    for speed in speeds:
        row = {"Walking speed (km/h)": speed}
        for t in times:
            max_dist = t * metres_per_minute(speed)
            _, pct = population_coverage(grid, grid["dist_network_m"] <= max_dist)
            row[f"% within {t} min"] = round(pct, 1)
        rows.append(row)
    return pd.DataFrame(rows)


def unreachable_summary(grid: gpd.GeoDataFrame) -> dict:
    """How many cells/people have no network path to any park at all."""
    mask = ~np.isfinite(grid["dist_network_m"])
    people, pct = population_coverage(grid, mask)
    return {"cells": int(mask.sum()), "people": int(round(people)),
            "pct_population": float(round(pct, 1))}
