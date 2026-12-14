"""Bake a bounded ocean-material mask from the visible v44 terrain sources."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

import numpy as np
import shapely

from build_lanikai_shore_smooth_experiment import read_mesh


ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data/derived"
BOUNDS = (-256.0, -250.0, 768.0, 262.0)  # Local east, north metres.
CELL_M = 0.5
WATER_Z_M = 0.825
RANGE_M = 10.0
DEPTH_RANGE_M = 1.25
SOURCES = {
    "SM_Shore_1m_Provisional": "noaa_10335_shore/shore_1m.obj",
    "SM_Shore_West_Seam_Provisional": "noaa_10335_shore/west_seam.obj",
    "SM_Shore_South_Seam_Provisional": "noaa_10335_shore/south_seam.obj",
    "SM_Shore_East_Seam_Provisional": "noaa_10335_east_seam_experiment/east_seam.obj",
    "SM_Beach_5m_Cutout": "noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.obj",
    "SM_Coast_1m_Provisional": "noaa_10335_e462_joined_shore_trial/coast_1m_inset.obj",
    "SM_Coast_Connector_Provisional": "noaa_10335_e462_joined_shore_trial/coast_1m_5m_connector.obj",
    "NOAA background 10m - provisional missing cells": "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj",
    "CUDEM seabed - provisional": "noaa_cudem_9428/bay_seabed_10m.obj",
    "Shallow waterguided trial": "noaa_cudem_9428/shore_gap_waterguided_trial.obj",
    "SM_E462_JoinedFloor": "noaa_10335_e462_joined_shore_trial/e462_floor.obj",
    "SM_E462_RouteShelf": "noaa_10335_e462_route_shelf_experiment/e462_route_shelf.obj",
    "SM_E462_FarVisible": "noaa_10335_e462_far_toe_matched_experiment/e462_far_toe_visible.obj",
}


def rasterize_top(height, vertices, faces):
    """Interpolate each triangle at covered texel centres and keep the top surface."""
    west, _, _, north = BOUNDS
    xy = vertices.copy()
    xy[:, 0] = (xy[:, 0] - west) / CELL_M - 0.5
    xy[:, 1] = (north - xy[:, 1]) / CELL_M - 0.5
    triangles = xy[faces]
    size = np.array(height.shape[::-1])
    lower = np.maximum(np.ceil(triangles[:, :, :2].min(axis=1) - 1e-8).astype(int), 0)
    upper = np.minimum(np.floor(triangles[:, :, :2].max(axis=1) + 1e-8).astype(int), size - 1)
    counts = upper - lower + 1
    inside = (counts > 0).all(axis=1)
    triangles, lower, counts = triangles[inside], lower[inside], counts[inside]
    for span in np.unique(counts, axis=0):
        indexes = np.flatnonzero(np.all(counts == span, axis=1))
        dx, dy = np.meshgrid(np.arange(span[0]), np.arange(span[1]))
        offsets = np.column_stack([dx.ravel(), dy.ravel()])
        batch = max(1, 200_000 // len(offsets))
        for start in range(0, len(indexes), batch):
            take = indexes[start:start + batch]
            a, b, c = np.moveaxis(triangles[take], 1, 0)
            ab, ac = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2]
            determinant = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
            keep = np.abs(determinant) > 1e-12
            if not keep.any():
                continue
            a, b, c, ab, ac, determinant = (x[keep] for x in (a, b, c, ab, ac, determinant))
            cells = lower[take[keep], None, :] + offsets[None, :, :]
            dr = cells - a[:, None, :2]
            u = (dr[:, :, 0] * ac[:, None, 1] - dr[:, :, 1] * ac[:, None, 0]) / determinant[:, None]
            v = (ab[:, None, 0] * dr[:, :, 1] - ab[:, None, 1] * dr[:, :, 0]) / determinant[:, None]
            covered = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1 + 1e-8)
            z = a[:, None, 2] + u * (b - a)[:, None, 2] + v * (c - a)[:, None, 2]
            x, y = cells[covered].T
            np.maximum.at(height, (y, x), z[covered])
    return int(inside.sum())


def smoothstep(edge0, edge1, values):
    t = np.clip((values - edge0) / (edge1 - edge0), 0, 1)
    return t * t * (3 - 2 * t)


def build_channels(height):
    known = np.isfinite(height)
    dry = known & (height > WATER_Z_M)
    wet = known & ~dry
    # A seed must separate two sampled surfaces. Uncovered cells do not create a shore.
    coast = [
        np.argwhere((dry[:, :-1] & wet[:, 1:]) | (wet[:, :-1] & dry[:, 1:])) + [0, 0.5],
        np.argwhere((dry[:-1, :] & wet[1:, :]) | (wet[:-1, :] & dry[1:, :])) + [0.5, 0],
    ]
    points = np.concatenate(coast)
    if not len(points):
        raise RuntimeError("No wet and dry terrain contacts in the trial window")
    depth = np.where(wet, WATER_Z_M - height, 0)
    distance = np.where(dry, 0.0, RANGE_M)
    yx = np.argwhere(wet & (depth < DEPTH_RANGE_M))
    tree = shapely.STRtree(shapely.points(points[:, ::-1] * CELL_M))
    pairs, meters = tree.query_nearest(shapely.points(yx[:, ::-1] * CELL_M),
                                      max_distance=RANGE_M, all_matches=False, return_distance=True)
    distance[tuple(yx[pairs[0]].T)] = meters
    edge_y = np.minimum(np.arange(height.shape[0]) + 0.5, np.arange(height.shape[0], 0, -1) - 0.5)
    edge_x = np.minimum(np.arange(height.shape[1]) + 0.5, np.arange(height.shape[1], 0, -1) - 0.5)
    border = np.minimum(edge_y[:, None], edge_x[None, :]) * CELL_M
    gate = (1 - smoothstep(5.0, RANGE_M, distance)) * (1 - smoothstep(0.65, DEPTH_RANGE_M, depth))
    gate *= wet * smoothstep(0.5, RANGE_M, border)
    channels = np.stack([gate, distance / RANGE_M, np.clip(depth / DEPTH_RANGE_M, 0, 1)], axis=-1)
    pixels = np.rint(channels * 255).astype(np.uint8)
    return pixels, dry, wet, len(points)


def png_bytes(pixels):
    """Pack RGB8 samples without embedding a display colour transfer function."""
    height, width, _ = pixels.shape

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    raw = b"".join(b"\0" + row.tobytes() for row in pixels)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, level=6)) + chunk(b"IEND", b""))


def build(output, version='v44'):
    west, south, east, north = BOUNDS
    size = (round((north - south) / CELL_M), round((east - west) / CELL_M))
    height = np.full(size, -np.inf)
    sources = {}
    source_map = SOURCES.copy()
    if version in ('v46','v46coast'):
        source_map['SM_Shore_1m_Provisional'] = 'noaa_10335_e121_joined_shallow_trial/shore_1m.obj'
        source_map['Shallow waterguided trial'] = 'noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj'
    if version == 'v46coast':
        source_map.update({
            'SM_Lanikai_1m_Provisional': 'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',
            'SM_Lanikai_Stitch_Provisional': 'noaa_10335_lanikai_experiment/lanikai_stitch.obj',
            'SM_Lanikai_Corner_Provisional': 'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',
            'Mokulua CUDEM - provisional MSL datum': 'noaa_cudem_9428/mokulua_land.obj',
        })
    for label, relative in source_map.items():
        path = DERIVED / relative
        vertices, faces = read_mesh(path)
        count = rasterize_top(height, vertices, faces)
        sources[label] = {"obj": relative, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "triangles_in_raster_bounds": count}
    pixels, dry, wet, coast_count = build_channels(height)
    red = pixels[:, :, 0]
    if (red[~wet].any() or red[0].any() or red[-1].any() or red[:, 0].any() or red[:, -1].any()
            or red.max() < 128):
        raise RuntimeError("Gate failed coverage, boundary or amplitude checks")
    manifest = {
        "bounds_east_north_m": BOUNDS,
        "texture_width_height": size[::-1],
        "texel_spacing_m": CELL_M,
        "source_version": version,
        "still_water_height_cm": WATER_Z_M * 100,
        "unreal_uv_offset_cm": [-west * 100, north * 100],
        "unreal_uv_span_cm": [(east - west) * 100, (north - south) * 100],
        "import": "Linear RGB with sRGB off, trilinear clamp and Masks compression, or uncompressed for reference.",
        "channels": {"r": "Feathered gate, zero where dry, missing, deep or outside bounds.",
                     "g": "Distance offshore divided by 10 m. Meaningful only inside the red gate.",
                     "b": "Vertical depth divided by 1.25 m, clamped. Meaningful in known water cells."},
        "sources": sources,
        "audit": {"dry_texels": int(dry.sum()), "wet_texels": int(wet.sum()),
                  "missing_texels": int(dry.size - dry.sum() - wet.sum()),
                  "nonzero_gate_texels": int(np.count_nonzero(red)), "coast_edge_samples": coast_count},
        "limitations": f"Derived from known {version} mesh sources at origin with east-to-X and north-to-negative-Y. "
                       "Static artistic water height, 0.5 m sampling, no wave simulation, engine capture or surveyed position.",
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / f"{version}_shoreline_gate.png").write_bytes(png_bytes(pixels))
    (output / f"{version}_shoreline_gate.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest["audit"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DERIVED / "v44_shoreline_gate_experiment")
    parser.add_argument("--version", choices=('v44','v46','v46coast'), default='v44')
    args=parser.parse_args()
    if args.version=='v46coast':
        BOUNDS=(-256.0,-1024.0,1792.0,512.0)
    build(args.output,args.version)
