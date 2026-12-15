# M01 dry-sand wedge lighting trial

The hard dark triangle at E205/N−17, heading 140°, is a dynamic shadow cast by the dune onto the same dry shoreline mesh. The isolated daytime map uses a single Stationary directional sun at 45° elevation with a 0.9° source angle, Virtual Shadow Maps, eight directional SMRT rays and zero directional contact-shadow length. The backdrop and the ordinary preview were unchanged.

At the same camera, briefly disabling shadow casting on either the directional sun or only the shoreline mesh removed most of the hard wedge. Within the fixed 74×80 pixel region, the number of pixels below 100/255 luma went from 1,730 lit to 324 with sun casting off and 354 with shoreline casting off. These are attribution controls only. Actual editor traces hit the same shoreline mesh for all 32 dark/control receiver samples. Twelve of 16 dark-point rays toward the sun hit that mesh again 0.42–1.31 m away, compared with two of 16 nearby lit rays. A separate geometric ray sweep on the audited terrain reads 15 of 16 short blockers at 45° and zero at 50°. The difference reflects the separate trace start and renderer approximations. The source does not call for flattening the dune or raising the waterline.

| Matched daytime alternative | Wedge pixels below 100/255 | 10th-percentile wedge luma |
| --- | ---: | ---: |
| 45° baseline | 1,730 | 65.0 |
| Sun source angle increased from 0.90° to 1.05° | 1,725 | 65.9 |
| Captured sky intensity multiplier increased by 20% | 1,703 | 71.9 |
| Sun elevation increased from 45° to 50° | 22 | 117.8 |

The 50° experiment retains the sun azimuth and original mobility, source angle, skylight, terrain geometry and shadow-casting flags. The hard triangle largely clears while the soft dune shading stays. The park palm still casts a defined, somewhat shorter shadow. Nearby dry sand at the wedge changes by +1.28/255 average luma, the separately sampled shallow-water view by −0.66/255, and the park foreground sand by +0.17/255. The sun angle is an artistic daytime lighting choice and does not establish a specific Kailua time or date. Wedge and water images are fixed daytime stills with waves frozen at 20 s. They do not establish behavior of the separately reported intermittent black waterline artifact.

The engine's Virtual Shadow Maps use their own shadow mapping controls. Per-light legacy depth/slope bias was left alone. A bounded change to the daylight direction addresses the observed, physically blocked sightlines while keeping VSM enabled. See [Epic Virtual Shadow Maps](https://dev.epicgames.com/documentation/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.9) and [Epic directional lighting and shadow controls](https://dev.epicgames.com/documentation/unreal-engine/shadowing-in-unreal-engine).

## Matched performance check

Four warmed 420-frame Unreal CSV captures used the same grounded station and 1013×550 editor viewport on the Radeon 8060S with D3D12. VSM settings were preserved. The first verified 45° sample was reused after an Unreal CSV file-lock and footer-handling correction. `GPUTime` is the engine's full-frame GPU counter. `FrameTime` is engine frame duration and may be capped by the editor.

| Order | Sun elevation | GPU median | GPU p95 | Engine frame median |
| --- | ---: | ---: | ---: | ---: |
| A1 | 45° | 5.520 ms | 5.756 ms | 8.334 ms |
| B1 | 50° | 5.515 ms | 5.766 ms | 8.334 ms |
| B2 | 50° | 5.488 ms | 5.757 ms | 8.333 ms |
| A2 | 45° | 5.550 ms | 5.784 ms | 8.334 ms |

The 50° variant has no measurable GPU penalty in this fixed editor view. Differences of a few hundredths of a millisecond are below a useful performance distinction for these samples. Product acceptance still needs outside-editor moving profile, broader camera coverage and real-time water review. The disposable editor restored the original 45° daylight settings and then closed. The saved maps and regular preview were unchanged.

## Reproduction

Use the isolated `FallRecoveryTrialV2` daytime editor with Radeon D3D12, Unreal TCP loopback MCP port 8019 and `-csvGpuStats`. Each run needs a new report label. The runner restores all temporary light properties, restores the editor daylight angle after profiling, exits PIE, and checks the saved map hash.

```powershell
.venv/Scripts/python.exe scripts/check_m01_dry_wedge_lighting.py --run diagnostics
.venv/Scripts/python.exe scripts/check_m01_dry_wedge_lighting.py --run diagnostics --measure-existing
.venv/Scripts/python.exe scripts/check_m01_dry_wedge_lighting.py --run elevation5 --elevation 5
.venv/Scripts/python.exe scripts/check_m01_dry_wedge_lighting.py --run perf_abba --profile sun_up5
```

The matching local reports are `m01-dry-wedge-lighting-diagnostics`, `m01-dry-wedge-lighting-elevation5` and `m01-dry-wedge-lighting-perf_abba` under `reports/local`. The JPGs in this folder are metadata-stripped copies of the original renderer views. Prototype credits and the earlier packaged visual review cover the source terrain, material and engine provenance.
