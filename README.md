# Project Sanctuary

A native Windows, geographically grounded, photorealistic first-person recreation of Kailua, Oʻahu. Build one enjoyable walk at a time.

**Start here:** [Windows setup](docs/START-HERE.md) → [AGENTS.md](AGENTS.md) → [current milestone](STATUS.md).

This is the initial Codex development foundation, not a playable Unreal build. The editor project and binary assets will be produced and tested on the owner's EVO-2 Windows workstation using Codex Desktop. The RTX 5090 is currently unavailable and is a future optional higher-quality target.

## What success looks like
Stand on Kailua Beach, walk freely, hear the ocean, and recognize the coastline, offshore islands and mountain silhouettes. Expand into public streets, Lanikai and downtown only after the first experience works.

## Architecture
Unreal Engine 5 (native Windows); Blender (assets); NOAA/state GIS and appropriately licensed data (geometry); Python/GDAL (reproducible data processing); Codex (local execution and editor automation).

- [Roadmap and acceptance](docs/ROADMAP.md)
- [Technical architecture](docs/ARCHITECTURE.md)
- [Geographic data and rights](docs/DATA-SOURCES.md)
- [Rendering and benchmarks](docs/RENDERING.md)
- [Codex and editor automation](docs/CODEX-WORKFLOW.md)
- [Adaptive model routing and usage controls](docs/MODEL-ROUTING.md)
- [Local reference capture](docs/REFERENCE-CAPTURE.md)

No cloud services, subscriptions, paid assets, Google API keys, or full-island downloads are needed for the first milestone. A public repo is not a license to redistribute third-party assets. See [rights policy](docs/DATA-SOURCES.md).
