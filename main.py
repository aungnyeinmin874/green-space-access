"""
main.py — run the whole analysis from start to finish.

    python main.py

The notebook (GreenSpace_Analysis.ipynb) runs exactly the same steps,
one cell at a time, with explanations. Use this script when you only
want the outputs: maps in outputs/figures, tables and report.md in outputs/tables.
"""

import warnings

import matplotlib

matplotlib.use("Agg")  # save figures without opening windows
warnings.filterwarnings("ignore")

import config
from src import (buffer_analysis, data_loader, hotspot_analysis, network_analysis, population,
                 preprocessing, recommendation, report, validation, visualization)


def run():
    # ---- Step 2: data collection -------------------------------------------
    print("[1/9] Downloading / loading data ...")
    boundary_raw = data_loader.load_boundary()
    parks_raw = data_loader.load_green_spaces()
    graph_raw = data_loader.load_walk_network()
    raster_path = data_loader.download_population_raster()

    # ---- Step 3: preparation -----------------------------------------------
    print("[2/9] Cleaning and projecting ...")
    boundary = preprocessing.project(boundary_raw)
    parks, cleaning_log = preprocessing.clean_green_spaces(parks_raw)
    graph = preprocessing.project_network(graph_raw)
    edges = network_analysis.street_edges_with_walk_time(graph, {})  # street lines only
    quality = preprocessing.data_quality_report(
        {"Study area": boundary, "Parks (clean)": parks, "Street edges": edges})

    # ---- Step 5a: grid + population ----------------------------------------
    print("[3/9] Building grid and population ...")
    grid = population.make_grid(boundary)
    grid = population.add_population(grid, raster_path)

    # ---- Step 5b: buffers + spatial join -----------------------------------
    print("[4/9] Straight-line buffers ...")
    buffers = buffer_analysis.make_park_buffers(parks)
    grid = buffer_analysis.add_buffer_coverage(grid, buffers)
    grid = buffer_analysis.add_straight_line_distance(grid, parks)

    # ---- Step 6a: network analysis -----------------------------------------
    print("[5/9] Walking-network analysis ...")
    entrances = network_analysis.find_park_entrances(graph, parks)
    node_dist = network_analysis.distance_from_parks(graph, entrances)
    grid = network_analysis.add_network_distance(grid, graph, node_dist)
    grid = network_analysis.add_walk_time(grid)
    edges = network_analysis.street_edges_with_walk_time(graph, node_dist)

    # ---- Step 6b: Moran's I ------------------------------------------------
    print("[6/9] Local Moran's I ...")
    cells = hotspot_analysis.prepare_cells(grid)
    w = hotspot_analysis.build_weights(cells)
    moran_global = hotspot_analysis.global_moran(cells, w)
    cells = hotspot_analysis.local_moran(cells, w)
    clusters = hotspot_analysis.cluster_summary(cells)

    # ---- Step 8: validation ------------------------------------------------
    print("[7/9] Validation ...")
    comparison = validation.compare_buffer_vs_network(grid)
    detour = validation.detour_ratio_summary(grid)
    sensitivity = validation.walking_speed_sensitivity(grid)
    grid = validation.add_false_access_flag(grid)

    # ---- Step 10: recommendation -------------------------------------------
    print("[8/9] Selecting new park sites ...")
    sites = recommendation.select_new_park_sites(graph, grid)

    # ---- Step 7: maps, charts, tables, report ------------------------------
    print("[9/9] Saving maps, charts, tables and report ...")
    visualization.map_study_area(boundary, parks, edges)
    visualization.map_population(boundary, grid, parks)
    visualization.map_buffers(boundary, parks, buffers, grid)
    visualization.map_street_walk_time(boundary, parks, edges)
    visualization.map_walk_time_classes(boundary, parks, grid)
    visualization.map_false_access(boundary, parks, grid, max(config.BUFFER_DISTANCES_M))
    visualization.chart_buffer_vs_network(comparison)
    visualization.chart_sensitivity(sensitivity)
    visualization.map_local_moran(boundary, parks, grid, cells)
    visualization.map_recommendations(boundary, parks, grid, sites)

    tables = {"cleaning_log": cleaning_log, "data_quality": quality,
              "buffer_vs_network": comparison, "detour_ratio": detour,
              "speed_sensitivity": sensitivity, "moran_global": moran_global,
              "moran_clusters": clusters, "new_park_sites": sites.drop(columns="geometry")}
    for name, table in tables.items():
        table.to_csv(config.TABLE_DIR / f"{name}.csv", index=False)
    grid.drop(columns=["nearest_node"]).to_file(config.TABLE_DIR / "grid_results.gpkg")

    text = (report.interpretation(grid, comparison, detour, sensitivity, moran_global, cells)
            + "\n\n" + report.recommendation(grid, sites))
    (config.TABLE_DIR / "report.md").write_text(text, encoding="utf-8")

    print("\n" + text)
    print(f"\nFigures -> {config.FIGURE_DIR}\nTables  -> {config.TABLE_DIR}")
    return grid, sites


if __name__ == "__main__":
    run()
