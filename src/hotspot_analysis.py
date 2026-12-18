"""
STEP 6b — HOTSPOT ANALYSIS  (advanced technique: spatial autocorrelation)
=========================================================================
Week 12 workflow (PySAL): are cells with LONG walking times to a park
clustered together more than we would expect by chance?

    1. Queen contiguity weights between grid cells (shared edge or corner),
       row-standardised.
    2. Global Moran's I  -> one number for the whole study area.
    3. Local Moran's I   -> one result per cell; with p < 0.05 the cell is
       labelled High-High, Low-Low, High-Low or Low-High.

    High-High = long walk, surrounded by long walks  -> "access cold spot"
    Low-Low   = short walk, surrounded by short walks -> well-served cluster

Only populated cells with a finite walking time are used: empty fields and
cells with no path would distort the statistic.

Reminder from Week 12: a cluster shows association, not causation, and the
result depends on the grid size and the weights chosen.
"""

import geopandas as gpd
import numpy as np
import pandas as pd
from esda.moran import Moran, Moran_Local
from libpysal.weights import Queen

import config

QUADRANT_NAMES = {1: "High-High", 2: "Low-High", 3: "Low-Low", 4: "High-Low"}


def prepare_cells(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Keep populated cells with a finite walking time (clean before weights)."""
    cells = grid[(grid["population"] > 0) & np.isfinite(grid["walk_min"])]
    return cells.reset_index(drop=True)


def build_weights(cells: gpd.GeoDataFrame):
    """Queen contiguity weights, row-standardised (Week 12 slides 29–30)."""
    w = Queen.from_dataframe(cells, use_index=True, silence_warnings=True)
    w.transform = "r"
    return w


def global_moran(cells: gpd.GeoDataFrame, w, column: str = "walk_min") -> pd.DataFrame:
    """Global Moran's I with a permutation test, as a readable table."""
    y = cells.loc[w.id_order, column].to_numpy(float)
    np.random.seed(config.RANDOM_SEED)
    moran = Moran(y, w, permutations=config.MORAN_PERMUTATIONS)
    return pd.DataFrame({
        "Statistic": ["Cells", "Islands (no neighbours)", "Moran's I", "Expected I",
                      "Pseudo p-value", "z-score"],
        "Value": [f"{w.n}", f"{len(w.islands)}", f"{moran.I:.3f}", f"{moran.EI:.4f}",
                  f"{moran.p_sim:.3f}", f"{moran.z_sim:.2f}"],
    })


def local_moran(cells: gpd.GeoDataFrame, w, column: str = "walk_min") -> gpd.GeoDataFrame:
    """Add local_I, p_value, quadrant and cluster_type columns (Week 12 slides 36–38)."""
    cells = cells.copy()
    y = cells.loc[w.id_order, column].to_numpy(float)
    np.random.seed(config.RANDOM_SEED)          # same result on every run
    lisa = Moran_Local(y, w, permutations=config.MORAN_PERMUTATIONS,
                       seed=config.RANDOM_SEED, geoda_quads=False, n_jobs=1)
    cells.loc[w.id_order, "local_I"] = lisa.Is
    cells.loc[w.id_order, "p_value"] = lisa.p_sim
    cells.loc[w.id_order, "quadrant"] = lisa.q

    cells["cluster_type"] = "Not significant"
    sig = cells["p_value"] < config.MORAN_SIGNIFICANCE
    cells.loc[sig, "cluster_type"] = cells.loc[sig, "quadrant"].map(QUADRANT_NAMES)
    return cells


def cluster_summary(cells: gpd.GeoDataFrame) -> pd.DataFrame:
    """Cells, people and mean walking time per cluster type."""
    return (cells.groupby("cluster_type")
                 .agg(cells=("cell_id", "count"),
                      people=("population", "sum"),
                      mean_walk_min=("walk_min", "mean"))
                 .round({"people": 0, "mean_walk_min": 1})
                 .astype({"people": int})
                 .reset_index())
