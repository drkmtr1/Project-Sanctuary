# Visual direction and quality

Aim for the feel of an ordinary walk in Kailua, not a tropical fantasy. Geographically accurate public viewpoints, natural lighting, plausible colors, human-scale objects, no overdone saturation or artificial lens effects. Begin fixed sunrise, then daytime and sunset after baseline. Compare independent reference photos at comparable viewpoint, azimuth, sun angle, focal length and tide. Do not use Google imagery to reconstruct or evaluate geometry.

## Real-time rendering
Use DX12/SM6 on compatible hardware. Lumen GI/reflections (compare software and hardware RT on the actual Radeon if supported; use hardware RT on RTX later where validated), Nanite for suitable detailed meshes, VSM, SkyAtmosphere, volumetric clouds, physically based materials, exposure locked for comparison, temporal anti-aliasing/TSR. Test actual UE features and compatibility; integrated Radeon may require software Lumen or lower shadow/reflection/water/cloud quality. Avoid blanket "max everything"; prioritize frame pacing. Evaluate supported DLSS/FSR only after native baseline with compatible official plugin; disclose render/output resolution and frame generation separately.

On the EVO-2, an isolated UE 5.9 editor test enabled `r.RayTracing`, `r.Lumen.HardwareRayTracing` and the required `r.SkinCache.CompileShaders`; its GPU profile showed hardware tracing passes for Lumen lighting, probes and reflections. The first build without skin-cache shaders asserted at startup. A second local Shipping build ran and had a stationary present-interval distribution close to the software-configured baseline, but actual Shipping tracing mode and runtime render resolution were not read back; moving-scene frame pacing and image quality still need comparison. The default project therefore remains on its previous configuration. See `STATUS.md` for the measured context.

An isolated Nanite test on the 1 m shore mesh changed several collision probe heights and introduced visible shoreline cracks, including when an explicit 100% fallback was requested. Keep Nanite disabled on this terrain until the geometry and collision differences are understood; do not infer that all Nanite assets or hardware are affected.

Ocean: scale wave lengths, wind direction, nearshore translucency, depth-dependent absorption, subtle foam, reflections and refraction; island silhouette and horizon must remain stable through 360° camera rotation. Correct wet/dry sand transitions; avoid repetitive tiles, floating foliage and abrupt LOD. Sound: rights-cleared local surf/wind, spatial attenuation, ambient looping without seams, adjustable volume.

Path tracing: optional offline high-quality comparison and captures, not a mandatory gameplay mode. Test water, foliage, clouds and materials against actual renderer feature compatibility. Do not promise full path-traced real-time town or use synthetic frame rate to claim native performance.

## Target profiles (unmeasured)
The EVO-2 is the only available machine. Establish a playable baseline at 1080p with scalable quality, then raise individual settings based on measured frame times. Reduce render scale, shadow/cloud/reflection cost, texture pool and view distance as appropriate; preserve geography and visual consistency. Check OS-visible RAM and GPU memory budget, leave headroom for the editor and GIS tools, and avoid simultaneous heavy workloads. Never assume the physical memory capacity is fully allocatable to the iGPU. The RTX profiles are deferred until that machine is available; do not gate M01 on them.
| Profile | Machine | Output | Goal |
|---|---|---|---|
| Performance (active) | EVO-2 Radeon integrated | 1080p | >=30 FPS average; graceful fallback |
| Ultra (deferred) | RTX 5090 | 1440p | >=60 FPS average; hardware RT if feasible |
| Cinematic (deferred) | RTX 5090 | stills/video | path trace or best supported renderer |

Measure fixed walk after shader warm-up, with at least 60 s capture, frame time median/p95, average FPS, 1% low as supported, GPU/CPU bottleneck, VRAM/shared memory, driver/engine version, upscaler, actual resolution and graphics settings. Report hitches and actual observed values, not just target. Use Unreal Insights/stat unit/stat gpu and compatible GPU profiling tools. Never alter BIOS, global GPU settings or system security without approval.

## Visual acceptance
Three fixed ground viewpoints (public beach access, shore, near park), known latitude/longitude, eye height, heading/FOV, time, tide assumption. Screenshot same poses before/after; review against independently licensed photos. Look in every direction, including offshore horizon and inland mountains. Track geographic versus art approximations separately. Owner is final judge of recognition and enjoyment. Do not block release on perfection.
