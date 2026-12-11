# Technical architecture

## Structure
- unreal/Sanctuary/ : UE project, Config, Source, rights-cleared Content; created locally at T02.
- pipeline/ : Python/GIS and Blender scripts; use deterministic seeds and repeatable commands.
- config/ : source registry, AOI and graphics goals.
- data/raw/, data/derived/, reference/private/, artifacts/, reports/local/ : ignored local downloads, captures, packages, logs.
- docs/ : durable setup, technical standards, decisions; STATUS.md is the single session handoff.

Build with stock launcher-installed UE and Blueprint for first walk, introduce native C++ where it adds stable gameplay, automation or packaging capability. Prefer engine Water, SkyAtmosphere, VolumetricCloud, PCG, GeoReferencing and World Partition as proven useful. No required external runtime AI. For shoreline foam/clear tropical surf evaluate engine water versus custom shader on one beach; do not pursue ocean simulation research unnecessarily.

## Geographic frame
WGS84 lon/lat input (EPSG:4326, always_xy). Working projected CRS EPSG:32604 (UTM 4N, metres), flat local frame appropriate to Kailua scale. Choose a stable origin near Kailua Beach, write surveyed/derived projected origin and vertical datum in generated manifest, never silently mix ellipsoidal heights and orthometric/tidal elevations. Use UE GeoReferencing and verify its exact axis behavior with known E/N/Z probes. Proposed convention for custom asset pipeline: X east, Y south, Z up, centimetres, with northing sign reversal. Verify conversion matches engine plugin before import; use one adapter, never double flip. Blender uses metre coordinates with X east, Y north, Z up; exporter handles handedness and scale, verified with 1m test cube. Preserve local elevation datum and source epoch; waterline is a visual approximation until datum conversion verified.

AOI in config/aoi.json is provisional bounding envelope, not a surveyed boundary. First acquire broader viewshed at lower res and high-resolution near beach. Do not fetch all of Oahu: NOAA bulk index covers 33 GB for multiple islands. Use tile spatial index or bounded Digital Coast download; check area intersects data, fetch only necessary tiles, preserve source hashes and licensing notes. Resolve coastal NODATA with explicit ocean mask only after verifying land coverage; never treat unknown inland pixels as sea. Add separate offshore ocean plane, not fake zero-elevation terrain.

Landscapes: reproject/resample a clipped GeoTIFF to metre grid with GDAL/rasterio, inspect min/max and nodata, use supported UE heightmap dimensions (e.g. 2017/4033 depending on actual extent/component config), convert to 16-bit PNG or R16 with explicit offset and Z scale; preserve quantization, pixel registration and transform. UE landscape Z scale docs use 1/512 factor (height range about -256..255.992 at Z scale 1, in cm after scale). Compute actor Z offset and Z scale from physical elevation range, verify with known samples and avoid vertical exaggeration. Align island shapes from independent data, use lower-res wider land backdrop only if needed.

Vector stage: normalize footprints and street centerlines to projected CRS; validate polygon geometry, clip to AOI, use source IDs, retain height unit/method and data dates, no address/owner enrichment. Roads follow terrain and real intersection topology, with sidewalks separate. Buildings use procedural roof/facade palette until cleared references support detail. Use accurate collision, instanced meshes and World Partition after scope requires.

## Build pipeline
Acquire -> inspect -> manifest -> transform -> verify -> import -> capture -> profile -> package. Each transformation records input/output hashes, CRS, bounds, resolution, command/tool version, asset source and permissions. Keep reproducible script and manifest summary in git (no secrets or private paths). Fail closed on missing data or license ambiguity. Raw downloads/large generated assets remain local; publish only rights-cleared output.

## Tests and automation
Unit-test coordinate math, AOI, raster scaling and source manifests. Use synthetic raster fixture before real terrain. UE test map for camera, collision, movement, spawn, reset; actual editor smoke and packaged standalone. Use fixed public viewpoint coordinates and FOV; capture screenshots at matched time/heading for regression. Measure actual frame time, GPU usage, VRAM/shared memory and hitching; no fabricated evidence.
