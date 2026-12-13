"""Replace a bounded coarse Lanikai coast reach with local NOAA 1 m terrain.

The rectangular cut follows existing 10 m sample centers. Zipper triangles
connect the inset to exact existing edges where source coverage supports them.
Previously generated meshes are inputs only.
"""

from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.windows import Window, from_bounds, transform as window_transform
from pyproj import CRS, Transformer
import shapely
from shapely.geometry import Polygon, mapping
from shapely.strtree import STRtree

from build_lanikai_shore_smooth_experiment import DERIVED, ROOT, read_mesh


OUTPUT = DERIVED / "noaa_10335_lanikai_outer_terrain_experiment"
COARSE = DERIVED / "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj"
OLDER_STITCH = DERIVED / "noaa_10335_lanikai_experiment/lanikai_stitch.obj"
OLDER_FLOOR = (
    DERIVED / "noaa_10335_lanikai_shallow_floor_supported_extension_experiment/lanikai_shallow_floor.obj"
)
OUTER_BOUNDS = (1328.6, -805.61, 1488.6, -645.61)
WATER_Z_M = 0.825


def boundary(vertices, faces):
    counter = Counter()
    for ids in faces:
        a, b, c = map(tuple, vertices[ids])
        counter.update((tuple(sorted((a, b))), tuple(sorted((b, c))), tuple(sorted((c, a)))))
    if any(count > 2 for count in counter.values()):
        raise RuntimeError("Nonmanifold mesh at the replacement")
    return {edge for edge, count in counter.items() if count == 1}


def subset_faces(vertices, faces, low, high, fully_inside=False):
    xy = vertices[faces, :2]
    lower = xy.min(axis=1)
    upper = xy.max(axis=1)
    if fully_inside:
        return ((lower >= low) & (upper <= high)).all(axis=1)
    return ((lower < high) & (upper > low)).all(axis=1)


def read_source(low, high, origin):
    projected_low = np.floor(low + origin).astype(int) - 2
    projected_high = np.ceil(high + origin).astype(int) + 2
    bounds = (*projected_low, *projected_high)
    manifest = json.loads((ROOT / "data/raw/noaa_10335/aoi-manifest.json").read_text())
    with ExitStack() as context:
        sources = []
        for tile in manifest["tiles"]:
            source = context.enter_context(rasterio.open(ROOT / tile["path"]))
            l, b, r, t = source.bounds
            if l < bounds[2] and b < bounds[3] and r > bounds[0] and t > bounds[1]:
                source_crs = CRS.from_wkt(source.crs.to_wkt())
                horizontal = source_crs.sub_crs_list[0] if source_crs.is_compound else source_crs
                if horizontal.to_epsg() != 6634:
                    raise RuntimeError(f"Unexpected DEM CRS: {source.crs}")
                sources.append(source)
        if not sources:
            raise RuntimeError("No locally available DEM tiles intersect the replacement")
        array, transform = merge(
            sources, bounds=bounds, res=1, nodata=-9999, masked=True, resampling=Resampling.nearest
        )
        names = [Path(source.name).name for source in sources]
    return array[0].data, ~np.ma.getmaskarray(array[0]), transform, names


def fine_grid(height, valid, tf, origin, low, high):
    xs = np.round(tf.c + (np.arange(valid.shape[1]) + 0.5) * tf.a - origin[0], 3)
    ys = np.round(tf.f + (np.arange(valid.shape[0]) + 0.5) * tf.e - origin[1], 3)
    # Leave the same narrow ring concept as the original Lanikai zipper.
    inset = (
        (xs >= low[0] + 3) & (xs <= high[0] - 3),
        (ys >= low[1] + 3) & (ys <= high[1] - 3),
    )
    included = valid & inset[0][None, :] & inset[1][:, None]
    row, col = np.nonzero(included)
    vertices = np.column_stack((xs[col], ys[row], np.round(height[row, col], 3)))
    ids = np.full(valid.shape, -1)
    ids[row, col] = np.arange(len(vertices))
    cell_rows, cell_cols = np.nonzero(
        included[:-1, :-1] & included[1:, :-1] & included[:-1, 1:] & included[1:, 1:]
    )
    nw = ids[cell_rows, cell_cols]
    ne = ids[cell_rows, cell_cols + 1]
    sw = ids[cell_rows + 1, cell_cols]
    se = ids[cell_rows + 1, cell_cols + 1]
    faces = np.vstack((np.column_stack((nw, sw, ne)), np.column_stack((ne, sw, se))))
    inner_low = (xs[inset[0]].min(), ys[inset[1]].min())
    inner_high = (xs[inset[0]].max(), ys[inset[1]].max())
    return vertices, faces, inner_low, inner_high


def source_covers(points, mask, tf, origin):
    poly = Polygon(np.asarray(points)[:, :2] + origin)
    window = from_bounds(*poly.bounds, transform=tf).round_offsets().round_lengths()
    window = Window(window.col_off - 1, window.row_off - 1, window.width + 3, window.height + 3)
    window = window.intersection(Window(0, 0, mask.shape[1], mask.shape[0]))
    rows, cols = window.toslices()
    touched = geometry_mask(
        [mapping(poly)], out_shape=mask[rows, cols].shape,
        transform=window_transform(window, tf), invert=True, all_touched=True,
    )
    return bool(touched.any() and mask[rows, cols][touched].all())


def make_ring(low, high, step):
    x = np.round(np.arange(low[0], high[0] + 0.01, step), 3)
    y = np.round(np.arange(low[1], high[1] + 0.01, step), 3)
    return [
        ([(xx, y[0]) for xx in x], 0),
        ([(xx, y[-1]) for xx in x], 0),
        ([(x[0], yy) for yy in y], 1),
        ([(x[-1], yy) for yy in y], 1),
    ]


def zipper(outer_ring, inner_ring, outer_lookup, inner_lookup, edge_outer, edge_inner, mask, tf, origin):
    faces = []
    for (outer_xy, axis), (inner_xy, _) in zip(outer_ring, inner_ring):
        outer = [outer_lookup.get(p) for p in outer_xy]
        inner = [inner_lookup.get(p) for p in inner_xy]
        oflags, iflags = [
            [a is not None and b is not None and tuple(sorted((a, b))) in edges
             for a, b in zip(items, items[1:])]
            for items, edges in ((outer, edge_outer), (inner, edge_inner))
        ]
        i = j = 0
        while i < len(outer) - 1 or j < len(inner) - 1:
            advance_outer = j == len(inner) - 1 or (
                i < len(outer) - 1 and outer_xy[i + 1][axis] <= inner_xy[j + 1][axis]
            )
            if advance_outer:
                tri = (outer[i], outer[i + 1], inner[j])
                supported = oflags[i] and any(iflags[max(0, j - 1):j + 1])
                i += 1
            else:
                tri = (outer[i], inner[j + 1], inner[j])
                supported = iflags[j] and any(oflags[max(0, i - 1):i + 1])
                j += 1
            if not supported or any(p is None for p in tri):
                continue
            a, b, c = np.asarray(tri)[:, :2]
            ab, ac = b - a, c - a
            area = ab[0] * ac[1] - ab[1] * ac[0]
            if abs(area) < 1e-8 or not source_covers(tri, mask, tf, origin):
                continue
            faces.append(tri if area > 0 else (tri[0], tri[2], tri[1]))
    vertices, ids = [], {}
    for tri in faces:
        for vertex in tri:
            if vertex not in ids:
                ids[vertex] = len(vertices)
                vertices.append(vertex)
    return np.asarray(vertices), np.array([[ids[v] for v in tri] for tri in faces])


def polygons(vertices, faces):
    return shapely.polygons(vertices[faces, :2])


def polygon_overlaps(triangles, neighbors):
    tri, adj = STRtree(neighbors).query(triangles, predicate="intersects")
    area = shapely.area(shapely.intersection(triangles[tri], neighbors[adj]))
    return np.unique(tri[area > 1e-8])


def write_mesh(path, vertices, faces):
    with path.open("x", encoding="ascii", newline="\n") as file:
        file.write("# NOAA 10335 outer Lanikai coast trial; local east, north, Z up metres\n")
        for x, y, z in vertices:
            file.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in faces + 1:
            file.write(f"f {a} {b} {c}\n")


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite the terrain trial: {OUTPUT}")
    bounds = np.asarray(OUTER_BOUNDS)
    low, high = bounds[:2], bounds[2:]
    reference = json.loads((ROOT / "config/aoi.json").read_text())["origin_lon_lat"]
    origin = np.asarray(Transformer.from_crs(4326, 6634, always_xy=True).transform(*reference))
    base, original = read_mesh(COARSE)
    inside = subset_faces(base, original, low, high, fully_inside=True)
    if np.any(subset_faces(base, original, low, high) & ~inside):
        raise RuntimeError("The cutout is not aligned to coarse triangle edges")
    retained = original[~inside]
    stitch_v, stitch_f = read_mesh(OLDER_STITCH)
    floor_v, floor_f = read_mesh(OLDER_FLOOR)
    protected_polygons = np.concatenate((polygons(stitch_v, stitch_f), polygons(floor_v, floor_f)))
    h, mask, tf, names = read_source(low, high, origin)
    fine_v, fine_f, inner_low, inner_high = fine_grid(h, mask, tf, origin, low, high)
    before = len(fine_f)
    fine_f = np.delete(fine_f, polygon_overlaps(polygons(fine_v, fine_f), protected_polygons), axis=0)
    fine_edges = boundary(fine_v, fine_f)
    near_coarse = retained[subset_faces(base, retained, low - 10, high + 10)]
    coarse_edges = boundary(base, near_coarse)
    older_stitch_edges = boundary(stitch_v, stitch_f)
    outer_lookup = {v[:2]: v for v in map(tuple, base[np.unique(original[inside])])}
    inner_lookup = {v[:2]: v for v in map(tuple, fine_v)}
    seam_v, seam_f = zipper(
        make_ring(low, high, 10), make_ring(inner_low, inner_high, 1),
        outer_lookup, inner_lookup, coarse_edges | older_stitch_edges, fine_edges, mask, tf, origin,
    )
    previous = len(seam_f)
    seam_f = np.delete(seam_f, polygon_overlaps(polygons(seam_v, seam_f), protected_polygons), axis=0)
    seam_edges = boundary(seam_v, seam_f)
    shared_coarse, shared_stitch, shared_fine = [
        seam_edges & edges for edges in (coarse_edges, older_stitch_edges, fine_edges)
    ]
    if not shared_coarse or not shared_fine:
        raise RuntimeError("Connector does not attach to both resolutions")
    mesh_a = polygons(fine_v, fine_f)
    mesh_b = polygons(seam_v, seam_f)
    keep = np.concatenate((protected_polygons, polygons(base, near_coarse)))
    if any(len(polygon_overlaps(a, b)) for a, b in ((mesh_a, keep), (mesh_b, keep), (mesh_a, mesh_b))):
        raise RuntimeError("Replacement overlaps an adjacent terrain mesh")
    combined = shapely.union_all(np.concatenate((mesh_a, mesh_b)))
    expected_area = shapely.area(mesh_a).sum() + shapely.area(mesh_b).sum()
    if abs(combined.area - expected_area) > 1e-6:
        raise RuntimeError("Replacement triangle interiors overlap")
    unmatched = seam_edges - shared_coarse - shared_stitch - shared_fine
    heights = fine_v[fine_f, 2]
    report = {
        "sources": names,
        "outer_east_north_bounds_m": OUTER_BOUNDS,
        "fine_inset_bounds_m": (*inner_low, *inner_high),
        "source_dem_valid_cells": int(mask.sum()),
        "source_dem_cells": int(mask.size),
        "old_coarse_triangles_removed": int(inside.sum()),
        "coarse_triangles_retained": len(retained),
        "fine_triangles": len(fine_f),
        "fine_triangles_crossing_nominal_water": int(
            ((heights.min(axis=1) < WATER_Z_M) & (heights.max(axis=1) >= WATER_Z_M)).sum()
        ),
        "connector_triangles": len(seam_f),
        "fine_faces_rejected_near_existing_stitch_or_floor": before - len(fine_f),
        "connector_faces_rejected_near_existing_stitch_or_floor": previous - len(seam_f),
        "exact_10m_connector_edges": len(shared_coarse),
        "exact_older_stitch_connector_edges": len(shared_stitch),
        "exact_1m_connector_edges": len(shared_fine),
        "unmatched_connector_edges": len(unmatched),
        "unmatched_connector_xyz_m": sorted(unmatched),
        "checked_positive_area_overlap_m2": 0,
        "combined_replacement_area_m2": round(combined.area, 3),
        "limitations": "NOAA 10335 terrain only. Missing source cells and unsupported connectors stay open; numeric checks do not establish collision, appearance, or shoreline accuracy.",
    }
    OUTPUT.mkdir()
    write_mesh(OUTPUT / "aoi_10m_outer_cutout.obj", base, retained)
    write_mesh(OUTPUT / "outer_lanikai_1m.obj", fine_v, fine_f)
    write_mesh(OUTPUT / "outer_lanikai_stitch.obj", seam_v, seam_f)
    (OUTPUT / "terrain_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print(json.dumps({k: v for k, v in report.items() if k != "unmatched_connector_xyz_m"}, indent=2))


if __name__ == "__main__":
    build()
