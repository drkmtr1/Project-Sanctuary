# Pale dry beach sand trial

Keep the pale + fine material as an isolated candidate for a moving packaged review. The test reused the installed Poly Haven Sand 03 scan and the existing terrain sand branches. It blended the existing dry-sand color 28% toward a paler warm neutral and ramped normal detail strength from 0.40 to 0.24 inside the same elevation band. The sand texture repeat remains 1.25 m. The gate fades in from 0.96 to 1.65 m and out from 5 to 9 m above the project datum. The lower cutoff is 3.875 cm above the provisional 0.825 m water surface plus the conservative 9.625 cm sum of configured wave amplitudes. This is an artistic dry-sand constraint using the project datum. The sand scan is CC0, and the test added no new texture or asset dependency. [Poly Haven Sand 03](https://polyhaven.com/a/sand_03)

The licensed Kailua shore photograph shows pale tan sand with much finer texture than the pronounced rippled relief in the baseline morning view. The lighting, viewpoint and tide differ, so the photograph informed the appearance qualitatively. Hawaiʻi’s dune manual describes both golden tan and white carbonate sand at Kailua, so the trial retains warmth as the illumination changes. The local reference is Daniel Ramirez’s unmodified CC BY 2.0 photograph. [Kailua Beach Shore](https://commons.wikimedia.org/wiki/File:Kailua_Beach_Shore_(4674123264).jpg), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), [Hawaiʻi Dune Restoration Manual](https://dlnr.hawaii.gov/occl/files/2025/04/Hawaii-Dune-Restoration-Manual-Final.pdf#page=9)

## Radeon evidence

- Captured 24 matched 1013 × 550 Unreal game-viewport stills from six daytime and two morning poses across all three conditions on the Radeon 8060S. Camera position and orientation matched within the script’s 2 mm and 0.002° checks between material modes. Waves were held at 20 s in Phase Override.
- The central wash and shallows looked paler in daylight. Their foreground sand gained 9.5 and 14.8 levels of mean 8-bit luma with the full material, and the closer north view mainly became less yellow. The morning wash remained warm and gained 14.1 levels. The tested sunlit sand patches contained zero pixels with a channel at or above 250 under stock exposure.
- The central wash crop shows the difference between tone and surface relief. Its mean neighboring-pixel luma difference was 1.21 at baseline, 1.01 with tone only and 0.64 with adjusted normals in daylight. In morning it was 5.50, 5.26 and 3.15. This measures visible image contrast at the selected scale and does not determine physical grain size.
- Stock auto exposure darkened sampled water by 5.6–16.7 luma levels in the two daytime views after the sand changed. In a second baseline / candidate / candidate / baseline sequence with eye adaptation disabled, the same water crops changed only +0.05 to +0.13 mean luma. The sand still gained +14.25 to +14.55. This supports exposure as the dominant source of the viewed water change. The exposure override was restored after the control, and the visible stock response still needs review in motion.
- All 31 sampled vertical collision traces preserved actor, position and normal exactly under both treatments. Each map used 21 transient replacement material slots. The verified mesh and collision settings were static throughout the comparisons.
- Four stationary 420-frame GPU timing runs alternated baseline / candidate / candidate / baseline at the central wash with the baseline exposure settings. GPU medians were 5.822 / 5.840 / 5.820 / 5.807 ms and the corresponding 95th percentiles were 6.113 / 6.101 / 6.066 / 6.047 ms. No performance cost was resolved in these short runs. These are Unreal GPU counters from the warmed editor viewport and are separate from presentation or moving packaged performance.

[Daylight comparison](day-before-after.png) places baseline on the left and the finer treatment on the right. The [central wash detail](day-central-wash-grain-control.png) shows baseline, tone only and tone with reduced normal relief. See the matched [morning baseline](morning-baseline-central-wash.png) and [morning candidate](morning-pale-fine-central-wash.png). [Measurements](image-evidence.json), [run manifest](complete.json), [fixed exposure measurement](../m01-pale-carbonate-exp1/exposure-evidence.json).

## Reproduction and limits

Start the UE 5.9 editor for the isolated `.local/FallRecoveryTrialV2Daylight50/Sanctuary.uproject` on the existing loopback MCP port 8021. Run from the workspace using fresh labels.

```powershell
.\.venv\Scripts\python.exe scripts/check_m01_pale_carbonate_sand.py --run dry_review --port 8021
.\.venv\Scripts\python.exe scripts/check_m01_pale_carbonate_sand.py --run dry_exposure --port 8021 --exposure-control-only
```

The script checks expected map identities, restores transient material assignments and confirms saved Content and Config are byte-identical. The test editor was closed and the day and morning hashes were rechecked. This checkpoint includes no saved candidate assets, package change, physical input, moving render review or production change. A packaged comparison should first check the stock exposure transition while turning between bright dry sand and the coast.
