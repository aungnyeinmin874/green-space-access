"""
STEP 3 — DATA PREPARATION
=========================
Cleans the raw data and puts every layer in the same projected CRS
(EPSG:32647, metres) so that distances and areas are correct.

Cleaning rules for green spaces:
    1. keep polygons only (OSM also returns points/lines for some parks)
    2. repair invalid geometries (self-intersections etc.)
    3. merge overlapping polygons (e.g. a garden mapped inside a park)
    4. drop areas smaller than config.MIN_PARK_AREA_M2
"""

import geopandas as gpd
import osmnx as ox
import pandas as pd

import config


def project(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Re-project a GeoDataFrame to the analysis CRS (metres)."""
    return gdf.to_crs(config.TARGET_CRS)


def project_network(graph):
    """Re-project the street network to the analysis CRS (metres)."""
    return ox.project_graph(graph, to_crs=config.TARGET_CRS)


def clean_green_spaces(raw: gpd.GeoDataFrame):
    """Return (clean_parks, cleaning_log).

    clean_parks : one row per park, EPSG:32647, columns
                  park_id, name, area_m2, geometry
    cleaning_log: DataFrame recording how many features each rule removed
                  (put this table in your report).
    """
    log = [("Raw OSM features", len(raw))]

    # 1. polygons only
    parks = raw[raw.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    log.append(("Polygons only", len(parks)))

    # 2. repair invalid geometries, drop empty ones
    n_invalid = int((~parks.geometry.is_valid).sum())
    parks["geometry"] = parks.geometry.make_valid()
    parks = parks[~parks.geometry.is_empty & parks.geometry.notna()]
    parks = parks[parks.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    log.append((f"After repairing {n_invalid} invalid geometries", len(parks)))

    # 3. project to metres, then merge overlapping / touching polygons
    parks = project(parks)
    merged = gpd.GeoDataFrame(
        geometry=[parks.union_all()], crs=config.TARGET_CRS
    ).explode(index_parts=False).reset_index(drop=True)
    merged["name"] = _attach_names(merged, parks)
    log.append(("After merging overlaps", len(merged)))

    # 4. remove tiny areas
    merged["area_m2"] = merged.geometry.area
    merged = merged[merged["area_m2"] >= config.MIN_PARK_AREA_M2].copy()
    log.append((f"Area >= {config.MIN_PARK_AREA_M2:,} m²", len(merged)))

    merged = merged.sort_values("area_m2", ascending=False).reset_index(drop=True)
    merged["park_id"] = range(1, len(merged) + 1)
    merged = merged[["park_id", "name", "area_m2", "geometry"]]

    cleaning_log = pd.DataFrame(log, columns=["Step", "Features remaining"])
    return merged, cleaning_log


def _attach_names(merged: gpd.GeoDataFrame, original: gpd.GeoDataFrame) -> list:
    """Give each merged polygon the name of the largest named park inside it."""
    named = original[original["name"].notna()].copy()
    if named.empty:
        return [None] * len(merged)
    named["_area"] = named.geometry.area
    joined = gpd.sjoin(
        named[["name", "_area", "geometry"]],
        merged[["geometry"]],
        predicate="intersects",
    )
    best = joined.sort_values("_area", ascending=False).groupby("index_right")["name"].first()
    return [best.get(i) for i in merged.index]


def data_quality_report(layers: dict) -> pd.DataFrame:
    """Summarise CRS, feature count, invalid and missing geometries per layer.

    layers: {"Layer name": GeoDataFrame}
    """
    rows = []
    for name, gdf in layers.items():
        rows.append({
            "Layer": name,
            "CRS": gdf.crs.to_string() if gdf.crs else "MISSING",
            "Features": len(gdf),
            "Geometry types": ", ".join(sorted(gdf.geom_type.dropna().unique())),
            "Invalid geometries": int((~gdf.geometry.is_valid).sum()),
            "Missing geometries": int(gdf.geometry.isna().sum()),
        })
    return pd.DataFrame(rows)
