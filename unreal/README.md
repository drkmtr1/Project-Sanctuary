# Unreal prototype

The local UE 5.9 project is `Sanctuary/Sanctuary.uproject`. Binary assets, source data and generated maps are ignored by Git until their rights and storage are reviewed. See `STATUS.md` and `docs/DATA-SOURCES.md` for limitations and provenance.

For this workstation, use the separate source editor at `C:/UE59Sanctuary/Engine/Binaries/Win64/UnrealEditor.exe` with `-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0`. Its editor, ShaderCompileWorker and UnrealPak target files define `UE_TRACE_ALLOW_TCP_CONTROL=0`; build with MSVC 14.50.35741 and `-NoUBA -NoXGE -NoFASTBuild -NoSNDBS`. Sampled editor TCP/UDP endpoints were loopback only; sampling does not rule out transient listeners. The installed Launcher editor is unchanged and previously opened wildcard trace control. See `STATUS.md` for the isolated startup check and its limitations.

Before launching any freshly copied template, include the existing project `[Zen.AutoLaunch]` configuration with `--http-forceloopback` in its `Config/DefaultEngine.ini`. The stock template alone launched Zen on wildcard port 8558 during a reconstruction; the test was stopped. The corrected reconstruction was sampled on loopback only.

The character event graph is preserved as `blueprints/first-person-eventgraph.dsl`. With the Sanctuary editor running and its official MCP endpoint on loopback port 8000, `python scripts/apply_character_dsl.py` restores, compiles and saves it. It checks the editor's project path before modifying the graph.

The tracked `Sanctuary/Config/DefaultInput.ini` provides the arrow-key look mappings. `configure_camera_limits.py` sets the template camera manager's vertical range to -89/+89 degrees and is called by `build_preview.py`. Copy the project configuration, including the loopback Zen setting, into a fresh template before rebuilding. After restoring the character graph, `scripts/check_keyboard_look.py` can verify synthetic arrow input in an explicitly selected disposable editor; physical input and standalone behavior need separate checks.

`build_preview.py` builds a new local map from the derived FBX meshes, local sand and grass textures and surf WAV. It requires the Water plugin enabled and refuses to overwrite a pre-existing map or assets. It does not install dependencies, download inputs or configure the default map; see `pipeline/README.md` for the seam, gap and texture inputs. The reproducible park lawn additionally needs `pipeline/acquire_leafy_grass.py` and `pipeline/build_park_ground_experiment.py --dry` after the OSM, NOAA canopy and water inputs are available. Its grass coverage is illustrative, not a land-cover survey. Current reconstruction and validation evidence is in `STATUS.md`.

Use `scripts/launch-preview.ps1` for the local packaged preview. The Shipping package includes run instructions and credits. Do not redistribute it without the project owner's authorization and a complete rights review.

`create_sunrise_map.py` makes a separate early-morning map without replacing the daylight map. `pipeline/solar_preset.py` records the approximate NOAA-derived sun direction. The alternate map can be requested using `scripts/launch-preview.ps1 -Morning` once the package contains it.
