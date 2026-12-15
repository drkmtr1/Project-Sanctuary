# FineSand exposure comparison

Carry **+0.20 EV exposure compensation** forward as an isolated candidate. At E128 m, N41 m it recovers most of the water brightness lost with FineSand’s stock exposure while keeping the lighter, softer sand. Reducing the upper metering percentile from 90 to 80 restored much less water brightness. Both controls kept stock exposure adaptation speeds, lighting and shadow casting. Neither was saved.

| Settled 8-bit luma | Original material | FineSand stock | FineSand +0.20 EV | FineSand 80th percentile |
|---|---:|---:|---:|---:|
| Day water | 141.80 | 125.20 | 135.74 | 127.52 |
| Day sand | 175.24 | 184.26 | 192.26 | 186.03 |
| Morning water | 216.21 | 208.91 | 214.54 | 211.26 |
| Morning sand | 136.16 | 150.57 | 160.88 | 154.79 |

Exposure compensation recovered 63% of the daytime water drop and 77% of the morning drop. It also brightened the sky and dry ground, as expected for a global exposure adjustment. Morning water kept visible wave detail, with a small reduction in spatial luma variation from 4.96 to 4.44. The near-white pixel share stayed below 0.035% in each complete turn, including the HUD, and no tested seaward shoreline crop contained a pixel below luma 40.

The first daylight water sample after turning measured 137.37 with the original material, 116.54 with FineSand and 126.96 with compensation. From first to settled, FineSand water rose 8.66 luma and the compensation case rose 8.78. Once settled, their sampled luma ranges measured 1.56 and 1.57. The compensation reduced the darkening while retaining broadly the same adaptation response. After turning inland again, the sand returned to within 0.75 luma of the initial compensated value in both presets.

## Method

Eight matched game-viewport turns captured 81 frames each at 1013 × 550 on the Radeon. The grounded pawn used the same camera path, starting at world time 16 s, with live Gerstner waves and eye adaptation at quality 2. The largest frame gap across these eight runs was 0.196 s. The test verified the camera holds, the configured wave definitions, water material and sun settings across comparisons. Stock exposure used Histogram metering, 10/90 percentiles, +1.0 EV compensation and 3/1 adaptation speeds. This followed Unreal’s existing exposure compensation and histogram controls. [Epic Games Auto Exposure documentation](https://dev.epicgames.com/documentation/unreal-engine/auto-exposure-in-unreal-engine)

The first camera-component probe changed exposed settings without a measurable rendered difference. It is excluded from the comparisons except for the unchanged stock controls in that run. The successful rig applied only the selected setting through a post-process volume created in PIE. At a fixed wave phase, a separate +1 EV diagnostic raised water luma from 127.9 to 176.4 through that volume and to 177.9 through the engine’s temporary exposure offset. The diagnostic offset was restored before the measured turns. Both editors were closed and the inherited map and material hashes and backups were verified.

[Seaward comparison](settled-seaward.png) · [Inland comparison](returned-inland.png) · [Raw comparison summaries](../m01-fine-sand-exposure-comparison.json) · [Day +0.20 EV sampled turn](../m01-fine-sand-exposure-candidate2/day-compensation/sampled-motion.mp4) · [Morning +0.20 EV sampled turn](../m01-fine-sand-exposure-candidate2/morning-compensation/sampled-motion.mp4)

The sheets show daylight on top and morning below. From left to right they show the original material, FineSand with stock exposure, FineSand with +0.20 EV and FineSand with the 80th-percentile setting. This is one coastal position, two lighting presets and sampled motion. It does not establish packaged or whole-coast behavior or rule out brief flashes between frames.

## Reproduction

Launch the hidden Unreal editor with loopback MCP port 8021 for `.local/FallRecoveryTrialV2Daylight50FineSand/Sanctuary.uproject`. Run the first two commands below. Then close that editor, open the retained `.local/FallRecoveryTrialV2Daylight50/Sanctuary.uproject` on the same port and run the remaining commands. Each output label must be new.

```powershell
.\.venv\Scripts\python.exe scripts/check_m01_fine_sand_exposure.py --run exposure_stock --mode stock
.\.venv\Scripts\python.exe scripts/check_m01_fine_sand_exposure.py --run exposure_trials --mode compensation --mode histogram
.\.venv\Scripts\python.exe scripts/check_m01_fine_sand_exposure.py --run exposure_original --original
.\.venv\Scripts\python.exe scripts/check_m01_fine_sand_exposure.py --run exposure_review --compare exposure_original exposure_stock exposure_trials
```
