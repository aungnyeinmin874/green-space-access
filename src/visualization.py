"""
STEP 7 — VISUALISATION
======================
Every map/chart function:
    * takes already-computed data (no analysis happens here)
    * adds a title, legend, units, scale bar and north arrow
    * saves a PNG into outputs/figures/ and returns the figure

Colour rules used throughout:
    parks           -> green  (identity)
    population      -> one blue hue, light = few people, dark = many
    walk time       -> one blue hue, light = close, dark = far
    "no path"       -> grey with hatching (never a colour on its own)
    buffer vs net.  -> blue (buffer) vs orange (network)
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.transforms import blended_transform_factory
from shapely.geometry import Point
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

import config

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
PARK_GREEN = "#008a17"
BLUE = "#257de0"
ORANGE = "#f47230"
GREY = "#bdbdbd"
LIGHT_GREY = "#efefef"
INK = "#191919"
INK_SECONDARY = "#666666"
BLUE_RAMP = LinearSegmentedColormap.from_list(
    "blue_ramp", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
WALK_CLASS_COLOURS = ["#cce3fd", "#84b9f3", "#2370cd", "#0e3d7e"]  # <=5, 5–10, 10–20, >20 min

plt.rcParams.update({
    "figure.dpi": 90,       # on-screen / notebook size (fits a printed page)
    "savefig.dpi": 200,     # PNG files in outputs/figures stay sharp
    "font.size": 10,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.edgecolor": INK_SECONDARY,
    "text.color": INK,
})


# ---------------------------------------------------------------------------
# Map furniture helpers
# ---------------------------------------------------------------------------
def _new_map(title: str, subtitle: str = ""):
    fig, ax = plt.subplots(figsize=(8, 6.5))
    ax.set_title(title, loc="left")
    if subtitle:
        ax.text(0, 1.005, subtitle, transform=ax.transAxes, fontsize=9,
                color=INK_SECONDARY, va="bottom")
        ax.title.set_position((0, 1.04))
    ax.set_axis_off()
    return fig, ax


def _add_scalebar(ax, length_m: int = 2000):
    """Metric scale bar drawn just BELOW the map, so it never covers data."""
    x0, x1 = ax.get_xlim()
    below = blended_transform_factory(ax.transData, ax.transAxes)  # x in metres, y in axes
    x = x0
    ax.plot([x, x + length_m], [-0.03, -0.03], color=INK, lw=3,
            solid_capstyle="butt", transform=below, clip_on=False)
    ax.text(x + length_m / 2, -0.045, f"{length_m / 1000:g} km", transform=below,
            ha="center", va="top", fontsize=9, clip_on=False)


def _add_north_arrow(ax):
    """North arrow just to the RIGHT of the map's bottom corner (outside the data)."""
    ax.annotate("N", xy=(1.04, 0.14), xytext=(1.04, 0.03), xycoords="axes fraction",
                ha="center", va="center", fontsize=12, fontweight="bold",
                arrowprops=dict(facecolor=INK, width=4, headwidth=10), annotation_clip=False)


def _finish(fig, ax, filename: str, source: str):
    _add_scalebar(ax)
    _add_north_arrow(ax)
    basemap = "  |  Basemap: © Esri" if getattr(ax, "has_basemap", False) else ""
    fig.text(0.01, 0.005, f"CRS: {config.TARGET_CRS} (UTM 47N)  |  Data: {source}{basemap}",
             fontsize=8, color=INK_SECONDARY)
    fig.tight_layout()
    fig.savefig(config.FIGURE_DIR / filename, bbox_inches="tight")
    return fig


def _add_basemap(ax):
    """Light street basemap under the data (needs internet; skipped if offline)."""
    try:
        import contextily as cx
        cx.add_basemap(ax, crs=config.TARGET_CRS, source=cx.providers.Esri.WorldGrayCanvas,
                       attribution=False, zorder=0)
        return True
    except Exception:  # no internet / tile server down -> map without basemap
        return False


def _campus_point():
    """Rangsit University (the study-area centre) in the analysis CRS."""
    lat, lon = config.CENTER_POINT
    return gpd.GeoSeries([Point(lon, lat)], crs=config.GEOGRAPHIC_CRS).to_crs(config.TARGET_CRS).iloc[0]


def _draw_base(ax, boundary, parks=None):
    """Study-area outline, parks and campus marker; zoom to the area; add basemap.

    Parks in the 1 km download margin are drawn faded: they are outside the
    study area but still counted, because residents near the edge can use them.
    """
    area = boundary.union_all()
    boundary.boundary.plot(ax=ax, color=INK, linewidth=1.2, zorder=5)
    if parks is not None:
        inside = parks.intersects(area)
        parks[inside].plot(ax=ax, color=PARK_GREEN, edgecolor="white", linewidth=0.3, zorder=4)
        if (~inside).any():
            parks[~inside].plot(ax=ax, color=PARK_GREEN, alpha=0.4, linewidth=0, zorder=4)
    campus = _campus_point()
    ax.scatter(campus.x, campus.y, marker="^", s=90, color=INK, edgecolor="white",
               linewidth=1, zorder=9)
    minx, miny, maxx, maxy = boundary.total_bounds
    pad = 0.06 * max(maxx - minx, maxy - miny)
    ax.set_xlim(minx - pad, maxx + pad)
    ax.set_ylim(miny - pad, maxy + pad)
    ax.has_basemap = _add_basemap(ax)


def _base_handles():
    """Legend entries shared by every map."""
    return [Patch(color=PARK_GREEN, label="Park"),
            Patch(color=PARK_GREEN, alpha=0.4, label="Park outside area (also counted)"),
            Line2D([], [], marker="^", color="none", markerfacecolor=INK, markersize=9,
                   label="Rangsit University")]


def _legend(ax, handles, title=None):
    """Legend placed outside the map, top-right, so it never hides data."""
    ax.legend(handles=handles, title=title, loc="upper left",
              bbox_to_anchor=(1.01, 1.0), frameon=False, alignment="left")


# ---------------------------------------------------------------------------
# Maps
# ---------------------------------------------------------------------------
def map_study_area(boundary, parks, edges):
    fig, ax = _new_map("Study area: parks and walking network",
                       f"{len(parks)} parks ≥ {config.MIN_PARK_AREA_M2:,} m², "
                       f"{len(edges):,} walkable street segments")
    edges.plot(ax=ax, color=GREY, linewidth=0.3, zorder=1)
    _draw_base(ax, boundary, parks)
    _legend(ax, [Line2D([], [], color=GREY, label="Walkable street"),
                 Line2D([], [], color=INK, label="Study area boundary")] + _base_handles())
    return _finish(fig, ax, "01_study_area.png", "OpenStreetMap contributors")


def map_population(boundary, grid, parks):
    fig, ax = _new_map("Population per grid cell",
                       f"{config.GRID_CELL_SIZE_M} m cells, total ≈ {grid['population'].sum():,.0f} people")
    grid.plot(ax=ax, column="population", cmap=BLUE_RAMP, linewidth=0, alpha=0.85, legend=True,
              legend_kwds={"label": "People per cell", "shrink": 0.5, "location": "bottom", "pad": 0.08})
    _draw_base(ax, boundary, parks)
    _legend(ax, _base_handles())
    return _finish(fig, ax, "02_population.png", "WorldPop 2020 (100 m, constrained), OSM")


def map_buffers(boundary, parks, buffers, grid):
    fig, ax = _new_map("Straight-line buffers around parks",
                       "Baseline method: ignores streets, canals and other barriers")
    alphas = {500: 0.45, 1000: 0.2}
    handles = []
    for _, row in buffers.sort_values("distance_m", ascending=False).iterrows():
        a = alphas.get(row.distance_m, 0.3)
        buffers[buffers.distance_m == row.distance_m].clip(boundary).plot(
            ax=ax, color=BLUE, alpha=a, linewidth=0)
        handles.append(Patch(color=BLUE, alpha=a, label=f"Within {row.distance_m:,} m"))
    _draw_base(ax, boundary, parks)
    _legend(ax, handles + _base_handles())
    return _finish(fig, ax, "03_buffers.png", "OpenStreetMap contributors")


def map_street_walk_time(boundary, parks, edges, max_min: float = 20):
    fig, ax = _new_map("Walking time to the nearest park along streets",
                       f"Walking speed {config.WALK_SPEED_KMH} km/h; streets beyond "
                       f"{max_min:g} min shown at the darkest colour")
    reachable = edges[np.isfinite(edges["walk_min"])]
    reachable.plot(ax=ax, column="walk_min", cmap=BLUE_RAMP, vmin=0, vmax=max_min,
                   linewidth=0.4, legend=True,
                   legend_kwds={"label": "Walking time (minutes)", "shrink": 0.5, "location": "bottom", "pad": 0.08})
    _draw_base(ax, boundary, parks)
    _legend(ax, _base_handles())
    return _finish(fig, ax, "04_street_walk_time.png", "OpenStreetMap contributors")


def map_walk_time_classes(boundary, parks, grid):
    t1, t2 = config.WALK_TIMES_MIN[0], config.WALK_TIMES_MIN[-1]
    fig, ax = _new_map("Network service areas: walking time from each cell",
                       f"Only cells with residents shown; speed {config.WALK_SPEED_KMH} km/h")
    lived = grid[grid["population"] > 0]
    t3 = 2 * t2                                   # 20 min: "far" vs "very far"
    cmap = ListedColormap(WALK_CLASS_COLOURS)
    norm = BoundaryNorm([0, t1, t2, t3, 1e9], cmap.N)
    finite = lived[np.isfinite(lived["walk_min"])]
    finite.plot(ax=ax, column="walk_min", cmap=cmap, norm=norm, linewidth=0, alpha=0.85)
    unreachable = lived[~np.isfinite(lived["walk_min"])]
    if len(unreachable):
        unreachable.plot(ax=ax, color=GREY, hatch="///", edgecolor="white", linewidth=0)
    _draw_base(ax, boundary, parks)
    handles = [Patch(color=WALK_CLASS_COLOURS[0], label=f"≤ {t1} min"),
               Patch(color=WALK_CLASS_COLOURS[1], label=f"{t1}–{t2} min"),
               Patch(color=WALK_CLASS_COLOURS[2], label=f"{t2}–{t3} min (underserved)"),
               Patch(color=WALK_CLASS_COLOURS[3], label=f"> {t3} min (underserved)")]
    if len(unreachable):
        handles.append(Patch(facecolor=GREY, hatch="///", edgecolor="white", label="No walking path"))
    _legend(ax, handles + _base_handles(), title="Walk to park")
    return _finish(fig, ax, "05_walk_time_classes.png", "OSM, WorldPop 2020")


def map_false_access(boundary, parks, grid, distance: int):
    fig, ax = _new_map(f"Buffer vs network at {distance:,} m",
                       "Orange = inside the buffer but NOT reachable within that distance on foot")
    colours = {"Both methods": BLUE, "Buffer only (false access)": ORANGE,
               "Neither": LIGHT_GREY, "Network only": "#84b9f3"}
    lived = grid[grid["population"] > 0]
    for cls, colour in colours.items():
        part = lived[lived["access_class"] == cls]
        if len(part):
            part.plot(ax=ax, color=colour, linewidth=0, alpha=0.85)
    _draw_base(ax, boundary, parks)
    handles = [Patch(color=c, label=l) for l, c in colours.items()
               if (lived["access_class"] == l).any()]
    _legend(ax, handles + _base_handles())
    return _finish(fig, ax, "06_false_access.png", "OSM, WorldPop 2020")


LISA_COLOURS = {  # same colours as the Week 12 lecture
    "High-High": "#C34C45", "Low-Low": "#3076B5", "Low-High": "#75B4D8",
    "High-Low": "#E6A15C", "Not significant": "#D9D9D9"}
LISA_LABELS = {
    "High-High": "High-High: long walks clustered (cold spot)",
    "Low-Low": "Low-Low: short walks clustered",
    "Low-High": "Low-High: short walk among long walks",
    "High-Low": "High-Low: long walk among short walks",
    "Not significant": "Not significant"}


def map_local_moran(boundary, parks, grid, cells):
    fig, ax = _new_map("Local Moran's I: clusters of walking time to parks",
                       f"Queen weights, {config.MORAN_PERMUTATIONS} permutations, "
                       f"p < {config.MORAN_SIGNIFICANCE}; populated cells only")
    handles = []
    for cls, colour in LISA_COLOURS.items():
        part = cells[cells["cluster_type"] == cls]
        if len(part):
            part.plot(ax=ax, color=colour, edgecolor="white", linewidth=0.3, alpha=0.85)
            handles.append(Patch(color=colour, label=f"{LISA_LABELS[cls]} ({len(part)})"))
    _draw_base(ax, boundary, parks)
    _legend(ax, handles + _base_handles(), title="Cluster type (cells)")
    return _finish(fig, ax, "07c_local_moran.png", "OSM, WorldPop 2020")


def map_recommendations(boundary, parks, grid, sites):
    t = config.WALK_TIMES_MIN[-1]
    fig, ax = _new_map("Recommended locations for new pocket parks",
                       f"Underserved residents (> {t} min walk) and greedy site selection")
    under = grid[(grid["walk_min"] > t) & (grid["population"] > 0)]
    if len(under):
        under.plot(ax=ax, column="population", cmap=BLUE_RAMP, linewidth=0, alpha=0.85, legend=True,
                   legend_kwds={"label": f"Underserved people per cell (> {t} min)", "shrink": 0.5, "location": "bottom", "pad": 0.08})
    _draw_base(ax, boundary, parks)
    for _, s in sites.iterrows():
        ax.scatter(s.geometry.x, s.geometry.y, s=260, marker="*", color=ORANGE,
                   edgecolor=INK, linewidth=0.8, zorder=10)
        ax.annotate(f"#{s['rank']}  +{s['new_people_served']:,} people",
                    (s.geometry.x, s.geometry.y), xytext=(8, 8), textcoords="offset points",
                    fontsize=9, fontweight="bold", zorder=11,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    _legend(ax, [Line2D([], [], marker="*", color="none", markerfacecolor=ORANGE,
                        markeredgecolor=INK, markersize=14, label="Proposed park")] + _base_handles())
    return _finish(fig, ax, "08_recommendations.png", "OSM, WorldPop 2020")


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def _style_chart(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=LIGHT_GREY, linewidth=0.8)
    ax.set_axisbelow(True)


def chart_buffer_vs_network(comparison):
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(comparison))
    w = 0.36
    b1 = ax.bar(x - w / 2 - 0.01, comparison["Buffer: % population"], w,
                color=BLUE, label="Straight-line buffer")
    b2 = ax.bar(x + w / 2 + 0.01, comparison["Network: % population"], w,
                color=ORANGE, label="Walking network")
    for bars in (b1, b2):
        ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
    ax.set_xticks(x, [f"{d:,} m" for d in comparison["Distance (m)"]])
    ax.set_ylabel("% of population with access")
    ax.set_ylim(0, 105)
    ax.set_title("Buffers over-estimate access to parks", loc="left")
    ax.legend(frameon=False, loc="upper left")
    _style_chart(ax)
    fig.tight_layout()
    fig.savefig(config.FIGURE_DIR / "07a_buffer_vs_network.png", bbox_inches="tight")
    return fig


def chart_sensitivity(sensitivity):
    fig, ax = plt.subplots(figsize=(7, 4))
    speeds = sensitivity["Walking speed (km/h)"]
    colours = [BLUE, ORANGE]
    for colour, t in zip(colours, config.WALK_TIMES_MIN):
        col = f"% within {t} min"
        ax.plot(speeds, sensitivity[col], color=colour, lw=2, marker="o", markersize=7,
                label=f"Within {t} min")
        ax.annotate(f"{sensitivity[col].iloc[-1]:.1f}%", (speeds.iloc[-1], sensitivity[col].iloc[-1]),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axvline(config.WALK_SPEED_KMH, color=INK_SECONDARY, lw=1, ls="--")
    ax.text(config.WALK_SPEED_KMH, ax.get_ylim()[1], " main result", fontsize=8,
            color=INK_SECONDARY, va="top")
    ax.set_xticks(speeds)
    ax.set_xlabel("Walking speed (km/h)")
    ax.set_ylabel("% of population with access")
    ax.set_title("Sensitivity of results to walking speed", loc="left")
    ax.legend(frameon=False, loc="upper left")
    _style_chart(ax)
    fig.tight_layout()
    fig.savefig(config.FIGURE_DIR / "07b_sensitivity.png", bbox_inches="tight")
    return fig
