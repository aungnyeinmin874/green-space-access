# Walking Access to Parks around Rangsit University

**A GIS analysis in Python of who can walk to a public park in 10 minutes, and where new parks would help most.**

Straight-line buffers say 70% of residents live within 1 km of a park. Along the real street network, only 23% can walk that far to one. This project measures that gap, finds where poor access is clustered, and proposes three sites for new pocket parks.

*CSC486 Geographic Information System, Rangsit University (2026). Team: Aung Nyein Min (6704510), Phone Myat Thar (6702884).*

---

## Key findings

| Result | Value |
|---|---|
| Residents in the 6 km × 6 km study area | ≈ 230,000 |
| Can walk to a park within **10 minutes** | **13.7%** |
| Can walk to a park within 5 minutes | 5.7% |
| Within 1 km of a park — straight-line buffer vs. real walking network | 70.0% vs. **22.8%** |
| Median detour (walking distance ÷ straight-line distance) | 1.97 |
| Global Moran's I of walking time (999 permutations) | 0.724, p = 0.001 |
| Residents in significant "cold spots" (High-High clusters) | ≈ 48,000 |
| Coverage gain from 3 proposed pocket parks | 13.7% → **21.9%** (+18,862 residents) |

**Takeaway:** buffers overstate access about three times. Canals, major roads and gated housing estates make real walking routes almost twice as long as a straight line. Poor access is not random: it is concentrated east and south-east of the campus.

<p align="center">
  <img src="images/05_walk_time_classes.png" width="49%" alt="Walking time to the nearest park from each 250 m cell">
  <img src="images/07a_buffer_vs_network.png" width="49%" alt="Buffer versus network coverage">
</p>
<p align="center">
  <img src="images/07c_local_moran.png" width="49%" alt="Local Moran's I clusters of walking time">
  <img src="images/08_recommendations.png" width="49%" alt="Recommended sites for new pocket parks">
</p>

---

## Approach

1. **Data.** Parks and the walking street network from OpenStreetMap (via OSMnx); population from the WorldPop 2020 100 m raster.
2. **Preparation.** Everything is projected to EPSG:32647 (UTM zone 47N) so that all distances are in metres. Park polygons are repaired, overlapping parks merged, and areas under 1,000 m² removed.
3. **Population grid.** A 250 m grid; each cell's population comes from zonal statistics on the raster.
4. **Baseline.** 500 m and 1,000 m buffers, plus a nearest-neighbour spatial join for straight-line distance.
5. **Network analysis.** Park entrances are sampled every 50 m along each park boundary and snapped to the street graph. A single multi-source Dijkstra run (via a virtual "parks" node) gives every street node its walking distance to the nearest park. This is converted to walking time at 4.5 km/h.
6. **Spatial statistics.** Queen contiguity weights, then Global and Local Moran's I (PySAL), to test whether long walks cluster.
7. **Validation.** Buffer vs. network at the same distance, the detour ratio, and sensitivity to walking speed (4.0–5.0 km/h: 10-minute coverage stays between 11.4% and 16.0%).
8. **Recommendation.** A greedy location heuristic picks, one at a time, the underserved cell that brings the most new residents within a 10-minute walk.

**Tools:** Python, GeoPandas, Shapely, OSMnx, NetworkX, rasterio / rasterstats, PySAL (libpysal, esda), Matplotlib, contextily.

---

## Run it

**Google Colab (no installation):** click **Code → Download ZIP** on this page. In Colab, upload `GreenSpace_Analysis.ipynb` (File → Upload notebook), then upload the ZIP in the Files panel and wait for it to finish. Then **Runtime → Run all** (about 1–2 minutes). The `data/` folder is included, so nothing needs to be downloaded.

**Locally:**
```bash
pip install -r requirements.txt
python main.py          # writes maps to outputs/figures and tables + report.md to outputs/tables
```

To analyse another area, change `CENTER_POINT` and `STUDY_HALF_SIZE_M` in `config.py` and delete `data/`. The code then downloads the new area, retrying across OpenStreetMap servers if one is busy.

---

## Project structure

```
config.py                  all parameters in one place (study area, CRS, distances, speeds)
main.py                    runs the full pipeline as a script
GreenSpace_Analysis.ipynb  the same pipeline step by step, with explanations
src/
  data_loader.py           download + cache OpenStreetMap and WorldPop data
  preprocessing.py         geometry cleaning and projection
  population.py            250 m grid + zonal statistics
  buffer_analysis.py       buffers + nearest spatial join (baseline)
  network_analysis.py      multi-source Dijkstra on the walking network
  hotspot_analysis.py      Global and Local Moran's I
  validation.py            buffer vs. network, detour ratio, sensitivity
  recommendation.py        greedy site selection for new parks
  report.py                writes the interpretation text from the results
  visualization.py         all maps and charts
data/                      downloaded input data
images/                    figures used in this README
```

Each file covers one step of the workflow, and all numbers come from `config.py`, so every parameter choice is documented in one place.

---

## Limitations

- OpenStreetMap is volunteer-mapped: missing parks or footpaths change the result.
- Park size, quality, opening hours and safety are not considered.
- WorldPop is a modelled 2020 estimate; housing built since then is missing.
- Everyone in a 250 m cell is placed at the cell centre, and Moran's I depends on that grid size.
- The analysis shows *where* access is poor, not *why*.

## Challenges and Solutions

| Challenge | Solution |
|---|---|
| Distances measured in EPSG:4326 come out in degrees, not metres. | Projected all layers to EPSG:32647 (UTM 47N) before any distance, area or buffer calculation. |
| Straight-line buffers ignore canals, major roads and gated estates. | Measured access along the OpenStreetMap walking network with a multi-source Dijkstra search. |
| Being far from a park does not mean an area is a significant problem area. | Used Global and Local Moran's I to identify statistically significant cold spots. |
| The public Overpass API was often overloaded during downloads. | Cached all downloads locally and added automatic retries across several servers. |

## Data and references

- OpenStreetMap contributors (ODbL) — https://www.openstreetmap.org
- WorldPop (2020). Constrained individual countries 2020, UN-adjusted, 100 m: Thailand — https://www.worldpop.org
- Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks. *Computers, Environment and Urban Systems, 65*, 126–139.
- Anselin, L. (1995). Local indicators of spatial association — LISA. *Geographical Analysis, 27*(2), 93–115.
- Rey, S. J., & Anselin, L. (2007). PySAL: A Python library of spatial analytical methods. *The Review of Regional Studies, 37*(1), 5–27.

## AI Assistance
Claude was used as a development assistant for selected tasks, including code suggestions, debugging, and technical explanations. All AI-assisted outputs were reviewed and adapted as needed during development.
