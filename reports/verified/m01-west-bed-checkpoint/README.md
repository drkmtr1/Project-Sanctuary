# West seabed checkpoint

These matched Unreal editor renders show the existing western shoreline and an unsaved source-backed seabed trial at E−477 m, N283 m, heading 23°. The trial lightens the broad blue rectangle, but a smaller dark pocket remains; it was not installed or packaged. Daylight views are static and do not establish continuous wave behavior.

- [Baseline](day-baseline-west-end-20.png)
- [Unsaved trial](day-trial-west-end-20.png)

The scene uses the project’s credited terrain, materials and Unreal-rendered water; see `docs/PROTOTYPE-CREDITS.md`. Source bathymetry is NOAA CUDEM; its local MSL datum and the NOAA NAVD88 land source have not been aligned. The complete local measurements and reproduction commands are in `reports/local/m01-west-bed-edge/REVIEW.md` when the local data are available. Scripts are tracked in `pipeline/build_m01_west_bed_edge.py`, `pipeline/export_m01_west_bed_edge_blender.py` and `scripts/check_m01_west_bed_edge.py`.
