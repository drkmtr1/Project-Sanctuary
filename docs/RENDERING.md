# Visual direction and quality

Aim for the feel of an ordinary walk in Kailua, not a tropical fantasy. Geographically accurate public viewpoints, natural lighting, plausible colors, human-scale objects, no overdone saturation or artificial lens effects. Begin fixed sunrise, then daytime and sunset after baseline. Compare independent reference photos at comparable viewpoint, azimuth, sun angle, focal length and tide. Do not use Google imagery to reconstruct or evaluate geometry.

## Real-time rendering
Use DX12/SM6 on compatible hardware. Lumen GI/reflections (hardware RT on RTX where validated), Nanite for suitable detailed meshes, VSM, SkyAtmosphere, volumetric clouds, physically based materials, exposure locked for comparison, temporal anti-aliasing/TSR. Test actual UE features and compatibility; integrated Radeon may require software Lumen or lower shadow/reflection/water/cloud quality. Avoid blanket "max everything"; prioritize frame pacing. Evaluate supported DLSS/FSR only after native baseline with compatible official plugin; disclose render/output resolution and frame generation separately.

Ocean: scale wave lengths, wind direction, nearshore translucency, depth-dependent absorption, subtle foam, reflections and refraction; island silhouette and horizon must remain stable through 360° camera rotation. Correct wet/dry sand transitions; avoid repetitive tiles, floating foliage and abrupt LOD. Sound: rights-cleared local surf/wind, spatial attenuation, ambient looping without seams, adjustable volume.

Path tracing: optional offline high-quality comparison and captures, not a mandatory gameplay mode. Test water, foliage, clouds and materials against actual renderer feature compatibility. Do not promise full path-traced real-time town or use synthetic frame rate to claim native performance.

## Target profiles (unmeasured)
| Profile | Machine | Output | Goal |
|---|---|---|---|
| Performance | Radeon integrated | 1080p | >=30 FPS average; graceful fallback |
| Ultra | RTX 5090 | 1440p | >=60 FPS average; hardware RT if feasible |
| Cinematic | RTX 5090 | stills/video | path trace or best supported renderer |

Measure fixed walk after shader warm-up, with at least 60 s capture, frame time median/p95, average FPS, 1% low as supported, GPU/CPU bottleneck, VRAM/shared memory, driver/engine version, upscaler, actual resolution and graphics settings. Report hitches and actual observed values, not just target. Use Unreal Insights/stat unit/stat gpu and compatible GPU profiling tools. Never alter BIOS, global GPU settings or system security without approval.

## Visual acceptance
Three fixed ground viewpoints (public beach access, shore, near park), known latitude/longitude, eye height, heading/FOV, time, tide assumption. Screenshot same poses before/after; review against independently licensed photos. Look in every direction, including offshore horizon and inland mountains. Track geographic versus art approximations separately. Owner is final judge of recognition and enjoyment. Do not block release on perfection.
