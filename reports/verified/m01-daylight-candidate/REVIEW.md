# M01 daylight elevation comparison

The 50° test moved only the daytime stationary directional light pitch, from −45° to −50° in Unreal. Both shadow flags, the 0.9° light source angle, sky lighting, geometry, and water were retained. The sun angle is an artistic choice for the daytime preset.

The isolated candidate is `.local/FallRecoveryTrialV2Daylight50/Sanctuary.uproject`. The source scene was `.local/FallRecoveryTrialV2/Sanctuary.uproject`. Exact original maps are in `.local/backups/m01-daylight-50-before/`. The project comparison verified the original morning map digest and the rest of the copied Content and Config files. A fresh editor process reopened the candidate and reproduced the unsaved daytime inventory. The original, unsaved candidate, and reopened candidate agreed at all 186 sampled ground-hit positions and surface normals. The separate Win64 Development cook completed with 0 errors and 0 warnings, using the established Development binary and newly cooked map data. The three cooked morning files match the retained original cook byte for byte.

## Native visual review

Both Win64 apps rendered all 12 fixed first-person views at 1920×1080 on the AMD Radeon 8060S via D3D12, with the same logged positions, orientations, and FOV. Preview waves were held at 20 s during the captures. The left-hand image in each comparison is 45° and the right-hand image is 50°. See `visual.json` for individual PNG hashes and pose logs.

| View | Observed change |
| --- | --- |
| 01 West shore | Beach texture, distant ridge and horizon remain stable. |
| 02 North beach | Dune silhouette is unchanged and the foreground is slightly dimmer. |
| 03 Inland dune | Palm shadow shifts slightly and stays defined. Ridge detail remains visible. |
| 04 Central shallows | Aquamarine shallows and the sand transition look consistent. |
| 05 Central wash | Foreground sand ripples and shoreline stay readable. |
| 06 South bend A | Dry berm and cyan water look consistent. |
| 07 South bend B | Second capture at that pose supports the same observation. |
| 08 Southeast coast and islands | Headland and distant landform silhouettes remain distinct. |
| 09 Northwest coast | The small distant berm shadow is less severe. |
| 10 Mokulua bearing | Distant landforms remain legible with a small tonal shift. |
| 11 Offshore strip | Existing low pale strip is visible in both conditions. |
| 12 Close dry wedge | 6,677 pixels below luma 100 fell to 166 in the 140×158 fixed crop. A softer slope shadow remains. |

Mean 8-bit luma in the 11 views other than the close wedge decreased by 0.25 to 0.84 levels. The intermittent black waterline remains a separate motion check. Moving water, different tides, full-coast appearance, GPU timing, audio, and physical controls remain outside this capture's verification scope.

## Native candidate walk

The packaged candidate passed the existing one-way route in 181.003 s of wall and game time, covering 814.042 m in one game world. All 16,718 logged samples were grounded, with zero recovery events, no recovery-unavailable samples and zero measured path outside the certified capsule band. The lowest capsule bottom was 1.665 m. See `walk.json` and `walk.log` for the native result, and `walk-frames.csv` for the recorded trace. This was synthetic input in the hidden Development app with audio disabled.

## Reproduce from the existing local artifacts

Open the source V2 editor on `L_BeachPreview` with its loopback MCP on 8019. Use a fresh report label. The capture script performs an unsaved trial and restores the source.

```powershell
.venv/Scripts/python.exe -u scripts/check_m01_daylight_route.py --run preflight
```

After inspecting the pairs, add `visual-review.json` in the report folder with `acceptable_for_isolated_save` and a `views` review keyed by all 12 view names. The isolated installer refuses to overwrite a pre-existing clone or backup. Close the source editor before launching the candidate. Use only the candidate project on port 8021, and restart it between `install` and `verify`.

```powershell
.venv/Scripts/python.exe scripts/stage_m01_daylight_50.py stage --preflight reports/local/m01-daylight-route-preflight
.venv/Scripts/python.exe scripts/stage_m01_daylight_50.py install --preflight reports/local/m01-daylight-route-preflight
.venv/Scripts/python.exe scripts/stage_m01_daylight_50.py verify --preflight reports/local/m01-daylight-route-preflight
```

Close the candidate editor before cooking and running the two apps sequentially. Run both commands from the workspace root. The package wrapper will refuse to overwrite an existing archive. The packaged QA script accepts a fresh run label to retest a retained archive.

```powershell
./scripts/package-fall-recovery-trial.ps1 -TrialName FallRecoveryTrialV2Daylight50
.venv/Scripts/python.exe -u scripts/check_m01_daylight_packaged.py --preflight reports/local/m01-daylight-route-preflight --run radeon
```
