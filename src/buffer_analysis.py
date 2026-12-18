"""
STEP 5b — STRAIGHT-LINE ACCESS  (techniques: buffer + spatial join)
===================================================================
The simple "as the crow flies" approach:
    * draw buffers of 500 m and 1,000 m around every park
    * a grid cell is "covered" if its centre lies inside a buffer
    * a nearest-neighbour spatial join gives each cell its straight-line
      distance to the closest park

This is the BASELINE. Step 6 (network analysis) shows how much it
over-estimates real access, because people cannot walk through
canals, highways, walls or private housing estates.
"""

import geopandas as gpd

import config


def make_park_buffers(parks: gpd.GeoDataFrame,
                      distances=config.BUFFER_DISTANCES_M) -> gpd.GeoDataFrame:
    """Return one dissolved buffer polygon per distance (for maps + overlay)."""
    rows = [{"distance_m": d, "geometry": parks.buffer(d).union_all()} for d in distances]
    return gpd.GeoDataFrame(rows, crs=parks.crs)


def add_buffer_coverage(grid: gpd.GeoDataFrame,
                        buffers: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add boolean columns in_buffer_<d> (cell centre inside the d-metre buffer)."""
    grid = grid.copy()
    centres = grid.geometry.centroid
    for _, row in buffers.iterrows():
        grid[f"in_buffer_{row.distance_m}"] = centres.within(row.geometry)
    return grid


def add_straight_line_distance(grid: gpd.GeoDataFrame,
                               parks: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add 'dist_straight_m' and 'nearest_park_id' using a nearest spatial join."""
    centres = gpd.GeoDataFrame(grid[["cell_id"]], geometry=grid.geometry.centroid, crs=grid.crs)
    joined = gpd.sjoin_nearest(
        centres, parks[["park_id", "geometry"]],
        how="left", distance_col="dist_straight_m",
    ).drop_duplicates("cell_id")              # ties -> keep one park

    grid = grid.merge(joined[["cell_id", "park_id", "dist_straight_m"]], on="cell_id", how="left")
    return grid.rename(columns={"park_id": "nearest_park_id"})
