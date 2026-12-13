"""Download the bounded initial NOAA 10335 beach DEM subset and record provenance."""
import hashlib
import json
import argparse
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

import shapefile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/noaa_10335"
HOST = "noaa-nos-coastal-lidar-pds.s3.amazonaws.com"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--full-aoi', action='store_true', help='Select the configured M01 envelope')
    args = parser.parse_args()
    config = json.loads((ROOT / "config/aoi.json").read_text(encoding="utf-8"))
    lon, lat = config["origin_lon_lat"]
    bounds = tuple(config['m01_bounds']) if args.full_aoi else (lon - 0.006, lat - 0.006, lon + 0.006, lat + 0.006)
    index = next((DATA / "tileindex").glob("*.shp"))
    reader = shapefile.Reader(str(index))
    urls = []
    for item in reader.iterShapeRecords():
        west, south, east, north = item.shape.bbox
        if west <= bounds[2] and east >= bounds[0] and south <= bounds[3] and north >= bounds[1]:
            urls.append(item.record[3])
    if not urls or len(urls) > (150 if args.full_aoi else 30):
        raise RuntimeError(f"Unexpected selection count: {len(urls)}")
    output = DATA / "tiles"
    output.mkdir(parents=True, exist_ok=True)
    files = []
    for url in sorted(urls):
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != HOST or not parsed.path.endswith(".tif"):
            raise ValueError(f"Unexpected NOAA URL: {url}")
        target = output / Path(parsed.path).name
        if not target.exists():
            tmp = target.with_suffix(".part")
            with urlopen(url, timeout=60) as response, tmp.open("wb") as f:
                while chunk := response.read(1024 * 1024):
                    f.write(chunk)
            tmp.replace(target)
        files.append({"url": url, "path": target.relative_to(ROOT).as_posix(), "bytes": target.stat().st_size, "sha256": digest(target)})
        print(target.name, target.stat().st_size, flush=True)
    manifest = {"source": "NOAA 10335", "selection_bounds_wgs84_approx": bounds,
                "index_crs": "NAD83 geographic", "raster_crs": "EPSG:6634",
                "vertical_datum": "NAVD88 (GEOID12B), metres", "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "index_sha256": digest(next(DATA.glob("*.zip"))),
                "metadata_sha256": digest(next(DATA.glob("*.xml"))), "tiles": files}
    manifest_name = 'aoi-manifest.json' if args.full_aoi else 'subset-manifest.json'
    (DATA / manifest_name).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Selected {len(files)} tiles; manifest saved.")


if __name__ == "__main__":
    main()
