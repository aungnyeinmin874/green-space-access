"""
STEPS 9 & 10 — INTERPRETATION AND RECOMMENDATION (written from the results)
==========================================================================
Turns the numbers computed in Steps 5–8 into plain sentences, so the text
always matches the current run: no numbers are typed by hand.

Directions ("north-east", "south") are measured from Rangsit University,
the centre of the study area.
"""

import math

import geopandas as gpd
import numpy as np
from shapely.geometry import Point

import config
from src.validation import population_coverage

SECTORS = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _campus_xy():
    lat, lon = config.CENTER_POINT
    p = gpd.GeoSeries([Point(lon, lat)], crs=config.GEOGRAPHIC_CRS).to_crs(config.TARGET_CRS).iloc[0]
    return p.x, p.y


def _direction(x, y) -> str:
    """Compass direction of a point (metres) seen from the campus."""
    cx, cy = _campus_xy()
    if math.hypot(x - cx, y - cy) < 750:
        return "centre"
    angle = math.degrees(math.atan2(y - cy, x - cx)) % 360
    return SECTORS[int(((angle + 22.5) % 360) // 45)]


def _main_directions(cells: gpd.GeoDataFrame) -> str:
    """Directions holding most of the people in `cells` (e.g. 'south and east')."""
    if cells.empty:
        return "no particular area"
    centres = cells.geometry.centroid
    share = (cells.assign(dir=[_direction(p.x, p.y) for p in centres])
                  .groupby("dir")["population"].sum()
                  .sort_values(ascending=False))
    share = share / share.sum()
    main = [d for d, s in share.items() if s >= 0.2][:3] or [share.index[0]]
    return " and ".join([", ".join(main[:-1]), main[-1]]) if len(main) > 1 else main[0]


def _num(table, label, column="Value"):
    return float(table.set_index(table.columns[0]).loc[label, column])


# ---------------------------------------------------------------------------
# Step 9 — interpretation
# ---------------------------------------------------------------------------
def interpretation(grid, comparison, detour, sensitivity, moran_global, cells) -> str:
    total = grid["population"].sum()
    p5, pct5 = population_coverage(grid, grid["walk_min"] <= config.WALK_TIMES_MIN[0])
    p10, pct10 = population_coverage(grid, grid["walk_min"] <= config.WALK_TIMES_MIN[-1])
    lived = grid[np.isfinite(grid["walk_min"]) & (grid["population"] > 0)]
    # median walking time per PERSON (each cell counted once per resident)
    median_walk = np.median(np.repeat(lived["walk_min"].values,
                                      lived["population"].round().astype(int)))

    c = comparison.set_index("Distance (m)")
    far = max(c.index)
    near = min(c.index)
    false = grid[grid["access_class"] == "Buffer only (false access)"]

    moran_i = _num(moran_global, "Moran's I")
    moran_p = _num(moran_global, "Pseudo p-value")
    clustered = moran_i > 0 and moran_p < config.MORAN_SIGNIFICANCE
    hh = cells[cells["cluster_type"] == "High-High"]
    ll = cells[cells["cluster_type"] == "Low-Low"]

    s = sensitivity.set_index("Walking speed (km/h)")[f"% within {config.WALK_TIMES_MIN[-1]} min"]
    lo, hi = s.min(), s.max()
    robust = hi < 50 or lo >= 50

    lines = [
        "### Interpretation",
        "",
        f"**Overall access.** Only **{pct10:.1f}%** of the ≈ {total:,.0f} residents "
        f"(≈ {p10:,.0f} people) can walk to a park within {config.WALK_TIMES_MIN[-1]} minutes, "
        f"and **{pct5:.1f}%** within {config.WALK_TIMES_MIN[0]} minutes. "
        f"Half of the residents need more than **{median_walk:.0f} minutes**.",
        "",
        f"**Buffers over-estimate access.** The {far:,} m buffer suggests "
        f"**{c.loc[far, 'Buffer: % population']:.1f}%** of people are close to a park, but only "
        f"**{c.loc[far, 'Network: % population']:.1f}%** can actually walk {far:,} m to one: "
        f"an over-estimate of **{c.loc[far, 'Over-estimate (percentage points)']:.1f} percentage points**. "
        f"At {near:,} m it is {c.loc[near, 'Buffer: % population']:.1f}% vs "
        f"{c.loc[near, 'Network: % population']:.1f}%. The orange cells on the buffer-vs-network map "
        f"(≈ {false['population'].sum():,.0f} people) are close to a park in a straight line "
        f"but not along the streets.",
        "",
        f"**Detours.** The median detour ratio is **{_num(detour, 'Median', 'Detour ratio'):.2f}**: "
        f"real walking routes are about {(_num(detour, 'Median', 'Detour ratio') - 1) * 100:.0f}% "
        f"longer than a straight line.",
        "",
        f"**Clusters (Moran's I).** Global Moran's I = **{moran_i:.3f}** (pseudo p = {moran_p:.3f}), so "
        + ("walking times are **clustered**, not random. " if clustered else
           "there is no clear evidence that walking times are clustered. ")
        + f"**{len(hh)} High-High cells** (≈ {hh['population'].sum():,.0f} people, average walk "
        f"{hh['walk_min'].mean():.0f} min) form access cold spots, mainly to the "
        f"**{_main_directions(hh)}** of the campus. {len(ll)} Low-Low cells "
        f"(≈ {ll['population'].sum():,.0f} people, average {ll['walk_min'].mean():.0f} min) "
        f"lie around the existing parks.",
        "",
        f"**Sensitivity.** With walking speeds from {s.index.min():g} to {s.index.max():g} km/h, "
        f"{config.WALK_TIMES_MIN[-1]}-minute coverage ranges from {lo:.1f}% to {hi:.1f}%. "
        + ("The main conclusion does not depend on the walking speed."
           if robust else "The conclusion depends on the walking speed, so treat it with care."),
        "",
        "### Limitations",
        "",
        "- OpenStreetMap may be missing some parks or footpaths.",
        "- Park size, quality, opening hours and safety are not considered.",
        "- WorldPop is a modelled 2020 estimate; newer housing is missing.",
        "- Everyone in a 250 m cell is placed at the cell centre.",
        "- Moran's I depends on the grid size and the neighbour definition; p < 0.05 is exploratory.",
        "- The results show *where* access is poor, not *why* (association, not causation).",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Step 10 — recommendation
# ---------------------------------------------------------------------------
def recommendation(grid, sites) -> str:
    _, pct10 = population_coverage(grid, grid["walk_min"] <= config.WALK_TIMES_MIN[-1])
    if sites.empty:
        return "No candidate site would bring additional residents within the walking-time target."

    latlon = sites.to_crs(config.GEOGRAPHIC_CRS)
    rows = ["| Rank | Location (lat, lon) | Direction from campus | New residents served |",
            "|---|---|---|---|"]
    for (_, s), p in zip(sites.iterrows(), latlon.geometry):
        rows.append(f"| {s['rank']} | {p.y:.5f}, {p.x:.5f} | {_direction(s.geometry.x, s.geometry.y)} "
                    f"| {s['new_people_served']:,} |")

    gain = sites["coverage_gain_pct_points"].iloc[-1]
    people = sites["cumulative_people"].iloc[-1]
    return "\n".join([
        "### Recommendation",
        "",
        f"Building pocket parks at these {len(sites)} sites would give about **{people:,} more residents** "
        f"a {config.WALK_TIMES_MIN[-1]}-minute walk to a park, raising coverage from "
        f"**{pct10:.1f}% to {pct10 + gain:.1f}%**.",
        "",
        *rows,
        "",
        "Each site should be checked in Google Maps / Street View for public land "
        "(vacant plots, temple or school grounds). Because walking routes are much longer than "
        "straight lines, new footpaths or footbridges to existing parks can be a cheaper alternative.",
    ])
