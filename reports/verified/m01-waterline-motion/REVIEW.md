# M01 intermittent shoreline edge

The saved Daylight50 candidate showed no matching flash in 1,674 Radeon D3D12 viewport samples across six fixed views. The reported E216 m/N−17 m/98° anchor was sampled at estimated pitches −25° and −33°. Both show the pale sand transitioning into shallow water. The visible pawn shadow at the bottom is outside the shoreline analysis region. The E462 view still has an existing angular pale sand strip farther ahead. The ranked frames in that view show darker offshore wave bands and no matching black polygon.

| View | Anchor E/N m | Heading / pitch | Samples | World time covered | Largest gap |
| --- | --- | --- | --- | --- | --- |
| Owner E216 | 216 / −17 | 98° / −25° | 279 | 34.87 s | 0.156 s |
| Owner E216, lower pitch | 216 / −17 | 98° / −33° | 279 | 34.90 s | 0.153 s |
| North-facing E216 | 216 / −17 | 0° / −20° | 279 | 34.91 s | 0.155 s |
| E176 shallows | 176 / 19 | 109° / −24° | 279 | 34.85 s | 0.154 s |
| E462 headland | 462 / −139 | 86° / −12° | 279 | 34.87 s | 0.153 s |
| E145 morning | 145 / 39 | 0° / −14° | 279 | 34.91 s | 0.154 s |

Each original 1013×550 PNG came from the Game viewport in Play In Editor with waves running. The per-view JSON records the measured first-person camera before and after, engine request frame, world time and host request/response times for each frame. The engine’s direct MP4 recorder produced corrupt pixels on this Radeon viewport at both tested widths, so those recordings were excluded. Each `sampled-motion.mp4` replays the lossless frame sequence with its measured timing. Playback holds sampled frames. It contains gaps that can miss events shorter than roughly 0.156 s. The engine timing describes readback requests and can differ from GPU presentation or exact wave time.

The analysis screened every PNG for luma below 40, unusually dark local contrast, and abrupt dark changes within a fixed shoreline polygon. All six view regions had zero near-black pixels. The strongest-scoring frames and regular time samples showed expected wave contrast. These are bounded Play In Editor observations, and brief events between samples, physical play, packaged motion and other coastline sectors remain unverified.

## Matched phase control

In a single unsaved Play In Editor world, the north-facing E216 view reproduced the historical black shape when only the four Gerstner steepness values changed from 0.05 to approximately 0.20, 0.25, 0.30 and 0.35. At fixed wave time 20 s, the black polygon accounted for 582 pixels below luma 40 inside the same 44×39 crop. The camera, terrain, wave amplitudes, wavelengths and directions, and stock ocean material were common to all variants. Disabling the sun’s shadow casting left those 582 pixels and the minimum luma of 13 unchanged. Restoring the 0.05 waves cleared the polygon at the same phase. At the 6 s control, the sharp black polygon was absent under both steepness settings.

This isolates the tested flash to the older wave-steepness configuration. Unreal uses steepness in Gerstner displacement and in calculation of the wave normal. The exact per-pixel rendering mechanism remains unverified. The existing 0.05 setting was retained, and both saved map hashes were verified unchanged. No asset or production map was saved for this experiment. See `phase-20-comparison.png` for the crop sequence, ordered current, legacy, legacy with sun shadows off, then restored current.

## Reproduction

Use the saved `.local/FallRecoveryTrialV2Daylight50/Sanctuary.uproject` copy in D3D12 with Unreal MCP enabled on loopback port 8021. Run GPU capture jobs sequentially. Use fresh labels when repeating to keep the original evidence intact. The analyzer has fixed regions for the six view names, with the local `regions.json` files recording the exact regions used here.

```powershell
.venv/Scripts/python.exe -u scripts/capture_m01_waterline_motion.py --run sampled-radeon --seconds 35
.venv/Scripts/python.exe -u scripts/capture_m01_waterline_motion.py --run owner-down-radeon --seconds 35 --view owner-e216-down
.venv/Scripts/python.exe -u scripts/check_m01_waterline_phase_control.py --run shadow-control-radeon --shadow-control
.venv/Scripts/python.exe -u scripts/analyze_m01_waterline_motion.py reports/local/m01-waterline-motion-sampled-radeon
.venv/Scripts/python.exe -u scripts/analyze_m01_waterline_motion.py reports/local/m01-waterline-motion-owner-down-radeon
```
