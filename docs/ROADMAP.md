# Roadmap — ship satisfying experiences

No artificial deadlines. Limit active work to one vertical slice; do not start future milestones just because an agent can. All targets are proposals, not attained results. Current acceptance hardware is the EVO-2 only; RTX 5090 testing is deferred and cannot block a working M01.

Across the existing milestones, pursue the highest practical photorealism with smooth gameplay: use rights-cleared scanned or photogrammetry assets, high-quality physical materials, regionally appropriate procedural vegetation and architecture, plausible light and atmosphere, natural motion, and realistic ocean/shallow-water transitions. Favor reusable systems that improve the world broadly and compare reproducible ground-level views with rights-cleared photographic references. Investigate established engine workflows first; measure visual results and local GPU cost, and label geographic or artistic approximations.

## M01 — Return to Kailua (v0.1–0.2)
| Task | Implement | Evidence required |
|---|---|---|
| T01 | Inventory native tools, exact UE patch, DX12 adapter/RAM/disk, Git/LFS and local access; check docs and permissions; enable tested editor automation | doctor report, version/paths, editor launch, simple MCP/Python smoke test |
| T02 | Create a native Games First Person template (noncombat movement), remove weapon/UI mechanics; save Sanctuary.uproject under unreal/Sanctuary; make test map, walk/sprint toggle, collision, reset, pause, 1.65–1.75 m camera | PIE and standalone run, screenshot and log, no destructive changes |
| T03 | Fetch only NOAA DEM tile subset covering configured AOI; inspect CRS/datum/nodata and coastline; build projected landscape, offshore islands and distant silhouette; retain original metadata and local checksums | GIS extent/preview, validated terrain conversion, at least three independent public control points, bearings/distances |
| T04 | Beach materials, landscape collision, physically plausible ocean with shoreline blending/foam, SkyAtmosphere, clouds, sunrise fixed preset; distinguish bay from offshore ocean | Ground-level images at 3 fixed viewpoints; compare silhouette and scale with rights-cleared references; no horizon/cloud artifacts |
| T05 | Refine sand/wet sand, vegetation (ironwood/palm/naupaka where supported by reference), ambience and wave spatial sound; use local original/cleared assets | 3 reproducible screenshots plus 60s walk, credits, no obvious tiling/float/intersection |
| T06 | Profile actual EVO-2 Radeon GPU, adjust Lumen/Nanite/TSR and supported RT features; package Windows and test from clean output | Local Win64 build, launch outside editor, offline smoke test, profile/settings and known gaps |
| T07 | Owner explores and accepts the beach; improve highest-impact discrepancies, then tag/version if owner authorizes | Owner visual acceptance, reproducible instructions and retained release |

Minimum success: recognizable coastline and Mokulua island silhouettes from actual mapped beach viewpoints, uninterrupted 3-minute beach walk with plausible water/sky/sand and ambient audio, standalone offline Windows executable. The view toward islands must match actual orientation from each chosen viewpoint, not a single generic background. Do not gate a useful v0.1 on perfect town coverage. Mark provisional terrain or art explicitly.

## M02 — Beach Park and Lanikai connection (v0.3–0.4)
Use public road/path and shoreline layers, accurate walking routes and a small set of recognizable public landmarks. No automatic generation of inaccessible private property interiors. Deliver a continuous walk from the park toward Lanikai.

## M03 — Neighborhood generator (v0.5)
Generate roads, sidewalks, generic plausible structures from legal footprint data; retain real measured height where available and label estimated heights. Tile/stream world; refine one short block against independent references before expanding.

## M04 — Downtown Kailua (v0.6–0.7)
High-detail public landmarks and streets, licensed assets/photogrammetry; seamless navigation between beach and town. User visual review.

## M05 — Living environment (v0.8–1.0)
Time-of-day, weather, audio, environmental refinement, accessibility, packaged distribution if owner authorizes. VR, traffic, other cities, full street-level fidelity optional only after playable baseline.

## Every slice
Record actual evidence, compare against previous scene, preserve a runnable build, and update STATUS.md. No pretend acceptance. If a source/technique blocks progress, isolate it and deliver a labeled approximation while resolving the blocker.
