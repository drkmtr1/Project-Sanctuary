# Local geographic pipeline

These scripts build an explicitly provisional mesh preview, not a validated landscape. Source and derived files live under ignored `data/raw` and `data/derived`. See `docs/DATA-SOURCES.md` for provenance, datums, rights and missing coverage.

Create a Python 3.13 virtual environment and install the pinned, locally tested dependencies: `python -m venv .venv`, then `.\.venv\Scripts\python.exe -m pip install -r pipeline/requirements-gis.txt`.

The provisional Lanikai corner patch is generated after the 1 m inset with `.\.venv\Scripts\python.exe pipeline/build_lanikai_corner_experiment.py`, then exported with Blender using `pipeline/export_noaa_preview_blender.py -- --lanikai-corner-experiment`. It interpolates partial cells using three available NOAA samples; it is not a surveyed shoreline and missing elevations remain unavailable.

The illustrative coastal trees require `python pipeline/acquire_island_tree.py --asset island_tree_01` and `--asset island_tree_02`, plus Blender background exports of the 1K sources with auto-execution disabled using `pipeline/export_island_tree_01_blender.py` and `pipeline/export_island_tree_02_simplified.py`. Their placements reuse the local park/canopy candidate manifest; the trees are not mapped individuals or identified species.

For the artistic foam material, acquire the local CC0 texture with `python pipeline/acquire_foam_texture.py`; after acquiring the required NOAA and CUDEM windows, run `build_artistic_foam_mask.py`, `build_foam_noise_experiment.py` and `build_extended_foam_guide.py` in the GIS virtual environment. These produce an approximate shading guide, not a shoreline survey or measured water level.

The local water-rise visual test is generated with Blender background Python using `pipeline/build_local_water_rise_experiment.py`; it preserves the existing Lanikai dip while raising a bounded shoreline reach by up to 5 cm with gradual transitions. This is an artistic water surface, not a tide or datum transformation.

The NOAA 10335 index ZIP and metadata XML must be obtained from the dataset index linked in `docs/DATA-SOURCES.md`, placed under `data/raw/noaa_10335/`, and the shapefile ZIP extracted to its `tileindex/` child. Run `acquire_noaa_subset.py` once for the 13-tile beach subset and again with `--full-aoi` for the 96-tile AOI; manifests retain URLs and SHA256 hashes. No full-island download is needed.

Build the artistic water mesh with Blender 4.5 background mode: `blender -b --python pipeline/build_water_transition_experiment.py`. It refuses to overwrite an existing FBX. The 6 cm local adjustment near Lanikai is visual, not a tide model or a surveyed datum conversion.

The local park treatment uses `build_canopy_mask.py` followed by `build_soft_canopy_experiment.py --strength .45`, and the six selected placements from `place_park_palms_experiment.py`. The latter uses the recorded 180-second walk checkpoints to keep candidates clear of an interpolated route. The NOAA and OpenStreetMap inputs and generated files stay local; complete redistribution and ODbL review before distribution. Their 2021/OSM data guide illustrative ground tint and palms, not surveyed individual trees or current land cover.

Run `build_noaa_preview.py --shore-detail`, `build_noaa_preview.py`, and `build_noaa_preview.py --full-aoi`. These make 1 m, 5 m and 10 m OBJs with missing cells omitted and cutouts between resolutions. Export each with Blender 4.5 in background using `--python pipeline/export_noaa_preview_blender.py` followed by `-- --shore-detail`, no switch, and `-- --full-aoi` respectively. The main maps add separately generated source-height stitches where valid source samples support them; unsupported boundary segments and no-data gaps remain open and must be inspected.

`acquire_cudem_islands.py` downloads only a bounded window using HTTP range requests and refuses to overwrite it. Run `build_cudem_islands.py`, then export with the Blender script and `-- --islands`. Its local MSL heights are not yet transformed to the NAVD88 terrain datum; its positive-cell edge is not a surveyed shoreline.

For the experimental 1 m shore-gap fallback, run `acquire_cudem_beach.py`, `build_shore_gap_fallback.py`, then the Blender exporter with `-- --gap-fallback`. The fallback emits only quads with missing NOAA 10335 corners and valid positive CUDEM heights, anchored to original heights at edges. CUDEM local MSL has not been aligned to NAVD88, so the surface and seam are approximate; it does not fill every hole. `check_coast_route.py` samples coverage near a historic coastline, but neither proves a current shoreline nor validates a walkable route.

`acquire_aerial_grass.py` obtains and verifies the CC0 grass/rock texture maps used by `unreal/create_terrain_material.py`; its height-based blend is an artistic approximation, not a GIS land-cover layer.

`acquire_coconut_palm.py` verifies and safely extracts the CC0 palm kit; Blender background script `export_coconut_palm_blender.py` prepares its coconut palm for Unreal. Three sample placements have approximate NOAA ground heights but are not mapped individual trees.

`build_west_seam.py` connects the west 1 m / 5 m boundary only where valid neighboring NOAA 10335 vertices already support surfaces on both sides; export with `-- --west-seam`. `build_south_seam.py` similarly bridges valid south-edge samples; export with `-- --south-seam`. The north side and no-data segments remain unstitched. A local PIE crossing was tested, but this is not proof that the complete boundary is walkable.

The Poly Haven sand files and Commons surf recording are separately acquired and documented in `docs/DATA-SOURCES.md`; `prepare_surf_loop.py` creates the local crossfaded WAV. `unreal/build_preview.py` consumes these generated FBXs, textures and audio in an empty UE template project with Water enabled. It refuses to overwrite an existing preview. The character graph is applied separately with `scripts/apply_character_dsl.py`. The isolated rebuild check is documented in `STATUS.md`.

`build_east_seam_experiment.py` generates the 29 source-supported east 1 m/5 m segments now installed in both local preview maps. Export using `-- --east-seam-experiment` and run `audit_east_seam_experiment.py` to check exact attachment edges. Seventy no-data segments stay open; isolated collision probes, a sampled PIE crossing and main-map reload probes are documented in `STATUS.md`. The generated directory retains its experiment name for continuity.

The main maps also use the compact NOAA coast detail: run `build_coast_detail_experiment.py --beach-compact`, then Blender `--python pipeline/export_coast_detail_blender.py -- --beach-compact`. This replaces a bounded section of the 5 m mesh with source-supported 1 m samples and a conservative connector; original coarse coverage is retained and unsupported no-data remains open. Run `audit_coast_compact_coverage.py` to check its horizontal footprint and overlap against the original 5 m mesh. The larger and beach-focused variants are isolated experiments. See `STATUS.md` for image, topology, walking and compatibility evidence.

Earlier shoreline appearance trials were not adopted; see STATUS.md for their limitations. None establishes a surveyed shoreline.

`check_audio_loop.py` records peak, RMS and boundary sample-step measurements; these do not replace listening or playback testing.

`check_control_points.py` records grid offsets and geodesic bearings for public reference points; these are arithmetic checks, not independent DEM elevation or image validation. `geo_frame.py` contains the proposed metre-to-centimetre axis conversion. Run the repository checks with `python -m unittest discover -s tests -v`.

For the illustrative picnic table, run `python pipeline/acquire_island_tree.py --asset wooden_picnic_table`, then open the downloaded `wooden_picnic_table_1k.blend` with Blender in background and run `pipeline/export_picnic_table_trial_blender.py`. The asset is CC0 and its location is an artistic choice. The water mesh used by the current build is generated with Blender in background using `pipeline/build_water_patch_raise_trial.py`; its small local height change is not a measured tide.

`reference_viewpoints.py` estimates two public photo cameras using IGRF-14 declination and the camera maker's focal-length specifications. It records unresolved GPS, cropping, tilt and datum uncertainty; the underlying CC BY-SA photographs remain local and require attribution if shared.

`acquire_noaa_canopy.py` reads a bounded 2 km NOAA C-CAP 2021 canopy window through HTTP ranges and records source metadata; `build_canopy_mask.py` reprojects its mapped forest/shrub classes to the local 1 m world grid. NOAA restricts ML uses; this experiment uses no ML and is not shipped. See `docs/DATA-SOURCES.md` for source terms and limitations.

`acquire_noaa_canopy.py --water` acquires the companion NOAA water-class window. `compare_water_dem.py` compares dated classes with valid source DEM elevations without treating no-data as water; it cannot establish an actual shoreline or water level.

`build_lanikai_detail_experiment.py` creates an isolated 1 m test mesh near the public Lanikai photo location; run `reference_viewpoints.py` first, then export with `-- --lanikai-experiment`. `unreal/test_lanikai_patch.py` temporarily disables the overlapping 10 m background in a disposable editor project. This earlier isolated experiment does not solve no-data or coarse-mesh overlap; the later inset patch, cutout and supported stitches described below are used in the main maps.

The main maps now use the tested inset patch and conservative stitch. To regenerate their inputs, run `build_lanikai_detail_experiment.py --stitch-inset`, `build_noaa_preview.py --full-aoi --lanikai-cutout-experiment`, and `build_lanikai_stitch_experiment.py`; then export with Blender switches `--lanikai-inset-experiment`, `--lanikai-cutout-experiment` and `--lanikai-stitch-experiment`. `audit_lanikai_cutout.py` and `audit_lanikai_stitch_experiment.py` record source coverage and exact OBJ edge incidence; unsupported no-data boundaries remain open. The earlier non-inset isolated patch remains a separate experiment.

`acquire_kailua_park.py` obtains one OSM park polygon (ODbL) and strips contributor metadata. `place_park_palms_experiment.py` produces deterministic illustrative candidates, several of which are used in the local prototype; the source cannot establish tree species or exact positions. Its path-free sampled walk input is `config/park_route_samples.json`. See rights and limitations in `docs/DATA-SOURCES.md`.

An earlier procedural naupaka-like test was too stylized and is not shipped; see `docs/DATA-SOURCES.md`.

### Provisional native-ocean seabed

After acquiring the bounded local CUDEM window with `pipeline/acquire_cudem_bay.py`, run `.venv/Scripts/python pipeline/build_bay_depth_texture.py`, then `.venv/Scripts/python pipeline/build_cudem_seabed.py`. Export the resulting OBJ with Blender in background mode using `pipeline/export_noaa_preview_blender.py -- --seabed`; the normal Unreal rebuild imports the FBX. The generation scripts refuse to overwrite their existing outputs. This local dataset is not committed. Negative CUDEM elevations use local MSL and have not been transformed to the land DEM's NAVD88 datum; the seabed, coastline and water height are approximate.

### Bounded shallow-water floor

For the local preview, acquire the NOAA 10335 and CUDEM inputs plus the dated 2021 C-CAP water window, then run `.venv/Scripts/python pipeline/build_shallow_waterguided_trial.py --submerged-experiment`. Export the resulting OBJ with Blender in background mode using `pipeline/export_shallow_waterguided_trial_blender.py`. The normal Unreal rebuild imports the FBX. The scripts refuse to overwrite existing trial outputs. The output is a bounded artistic gap fill with a 20-cell seam taper and water-class-guided depth cap, not a surveyed shoreline or vertical datum transformation; input and output datasets stay local. C-CAP has restrictions on specified machine-learning uses; this rendering guide is not used for machine learning.
