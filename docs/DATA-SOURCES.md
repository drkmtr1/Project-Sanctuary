# Data catalog and rights

Verified documentation links as of 2026-12-11; exact coverage, release date, terms, and suitability for Kailua must be checked at acquisition. See config/sources.json. Keep source provenance and license text locally, then commit non-sensitive summaries. Do not assume an accessible API grants redistribution rights.

## Primary M01
**NOAA/USGS 2022–2023 Hawaii bare-earth DEM, 0.5m GeoTIFF.**
- Metadata catalog: https://catalog.data.gov/dataset/2022-2023-noaa-usgs-lidar-dem-hi-kahoolawe-lanai-maui-molokai-oahu
- Bulk index, tile-index ZIP, VRT, STAC: https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/dem/HI_Kahoo_Lanai_Maui_Molo_Oahu_DEM_2022_10335/index.html
- Digital Coast Data Access Viewer: https://coast.noaa.gov/dataviewer/
- Download tile index first, intersect AOI in source CRS, select needed URLs only (no recursive bulk download). Inspect complete metadata and horizontal/vertical datums; note catalog access label and any restrictions, verify dataset-specific rights before redistribution. Inspect whether islands are covered; use alternate USGS/NOAA elevation if not.

**Hawaii State GIS**
- https://planning.hawaii.gov/gis/download-gis-data-expanded/
- Roads C&C Honolulu, statewide sidewalks/paths, coastline, other suitable layers: verify metadata and license for each, download/filter only as needed. No parcel-owner or sensitive datasets.

## M02/M03
- Honolulu open data https://data.honolulu.gov/ and local GIS catalog; locate official Building Footprints, inspect height fields/units and API query pagination. The HawaiiGIS directory https://www.hawaiigis.com/building-footprints is a discovery aid, not authoritative license. Query only AOI with verified endpoint/schema and object-ID pagination; reject incomplete counts. Prefer official license-clear sources.
- Overture Maps https://docs.overturemaps.org/ — buildings/transportation; verify release-specific/theme-specific license and attribution. OpenStreetMap https://www.openstreetmap.org/copyright — ODbL, respect derivative database obligations; do not bulk query public tile servers. Use suitable extracts and preserve attribution.
- Original photos, audio, photogrammetry: owner-provided rights-cleared originals, no private interiors, identifying faces/license plates or private metadata. Use only where lawful and approved. Public-domain/CC0 PBR assets (e.g. https://polyhaven.com/license), licensed Fab assets subject to asset-specific terms; no redistribution of source asset files unless explicitly allowed.
- Optional NOAA coastal/bathymetry and shoreline datasets: inspect resolution/date, datum and legal terms before using for visual depth/shoreline. Never claim bathymetric realism from bare-earth DEM.

## Google: optional separate streamed preview only
https://developers.google.com/maps/documentation/tile/3d-tiles
https://developers.google.com/maps/documentation/tile/use-renderer
https://developers.google.com/maps/documentation/tile/policies
Google Photorealistic 3D Tiles can be visualized via Cesium for Unreal with appropriate API billing/key and attribution. Coverage/street-level quality not verified. Do not cache/store/prefetch except explicitly permitted; no extraction, tracing, machine interpretation, offline reproduction, Blender conversion, or use as source for independent digital twin. Do not use screenshots as AI analysis/reconstruction references. Do not enable unless owner approves terms, billing and key handling; keep separate from offline main world and credits visible. Review terms again for actual jurisdiction and release.

## Asset ledger
For each input, record source_id, original URL, version/date, license and permission scope, retrieval UTC, SHA256, local relative path, CRS/vertical datum (if spatial), extent, attribution, transformations, redistribution allowed yes/no/unknown. If unknown, do not commit or ship the asset. Record estimated versus measured building heights. Maintain a credits screen/NOTICE before packaging. Public repository has no blanket grant to redistribute generated or third-party content. Owner must choose project source license separately; until then no open-source license is asserted.
