"""
STEP 5a — ANALYSIS GRID + POPULATION  (technique: zonal statistics)
===================================================================
Covers the district with a regular grid of square cells and estimates how
many people live in each cell by summing the WorldPop raster pixels that
fall inside it (raster -> vector overlay, a.k.a. zonal statistics).

Every later step works on this grid, so each cell ends up with:
    population, distance to park (straight line + network), walk time, ...
"""

import geopandas as gpd
import numpy as np
from rasterstats import zonal_stats
from shapely.geometry import box

import config


def make_grid(boundary_proj: gpd.GeoDataFrame,
              cell_size: float = config.GRID_CELL_SIZE_M) -> gpd.GeoDataFrame:
    """Create square cells covering the boundary, clipped to it (EPSG:32647)."""
    minx, miny, maxx, maxy = boundary_proj.total_bounds
    xs = np.arange(minx, maxx, cell_size)
    ys = np.arange(miny, maxy, cell_size)
    cells = [box(x, y, x + cell_size, y + cell_size) for x in xs for y in ys]

    grid = gpd.GeoDataFrame(geometry=cells, crs=config.TARGET_CRS)
    grid = gpd.clip(grid, boundary_proj)                      # cut at the border
    grid = grid[grid.geom_type.isin(["Polygon", "MultiPolygon"])]
    grid = grid[grid.area > 0.05 * cell_size ** 2]            # drop slivers
    grid = grid.reset_index(drop=True)
    grid["cell_id"] = range(len(grid))
    return grid[["cell_id", "geometry"]]


def add_population(grid: gpd.GeoDataFrame, raster_path) -> gpd.GeoDataFrame:
    """Add a 'population' column = sum of raster pixels inside each cell.

    The raster is in EPSG:4326, so the grid is temporarily converted to
    that CRS for the overlay (rasterstats needs both in the same CRS).
    """
    grid = grid.copy()
    cells_in_raster_crs = grid.to_crs(config.GEOGRAPHIC_CRS)
    stats = zonal_stats(cells_in_raster_crs, str(raster_path),
                        stats=["sum"], nodata=-99999)
    grid["population"] = [s["sum"] if s["sum"] is not None else 0.0 for s in stats]
    grid["population"] = grid["population"].clip(lower=0)
    return grid
