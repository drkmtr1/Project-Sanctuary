"""Find a source-supported bed component beneath the angular E−477 water edge."""

import argparse
from collections import Counter
import json

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

import audit_m01_northwest_black_shore as northwest
from audit_m01_e410_offshore_source import RAW_BED, ROOT, digest, local_color, read_image, source_values, triangle_hits
from build_m01_e410_source_apron import vertical_z


REPORT = ROOT / 'reports/local/m01-west-bed-edge'
SEARCH = (-600, 250, -390, 410)
CEILING = .20
TROUGH = .825 - .09625
EPS = 1e-6
SEED = shapely.Point(-480., 300.)
LAND = ('coarse', 'background', 'apron', 'closure')
BED = ('cudem', 'submerged')
CLOSURE = northwest.OUTPUT / 'source-closure/source_closure.obj'
POCKET_CEILING = .35
POCKET_SEEDS = {'offshore': shapely.Point(-477.5, 304.), 'shoreward': shapely.Point(-484.5, 298.5)}


def sampler():
    lon_lat = json.loads((ROOT / 'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    offset = np.array(Transformer.from_crs(4326, 6634, always_xy=True).transform(*lon_lat))
    with rasterio.open(RAW_BED) as raw:
        vals = raw.read(1)
        transform = Transformer.from_crs(6634, raw.crs, always_xy=True)
        inverse = ~raw.transform
        nodata = raw.nodata
        if raw.crs.to_epsg() != 9705 or nodata is None:
            raise RuntimeError('Expected the archived CUDEM geographic/local MSL raster')

    def sample(rows, ceiling):
        col, row = inverse * transform.transform(*(np.asarray(rows) + offset).T)
        row, col = row - .5, col - .5
        j, i = np.floor(row).astype(int), np.floor(col).astype(int)
        if ((j < 0) | (i < 0) | (j >= vals.shape[0] - 1) | (i >= vals.shape[1] - 1)).any():
            raise RuntimeError('The surveyed area extends beyond the archived raster')
        data = np.column_stack((vals[j, i], vals[j, i + 1], vals[j + 1, i], vals[j + 1, i + 1]))
        u, v = col - i, row - j
        good = np.isfinite(data).all(axis=1) & (data != nodata).all(axis=1) & (data <= ceiling).all(axis=1)
        weights = np.column_stack(((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v))
        return np.where(good, (weights * data).sum(axis=1), np.nan)

    return offset, sample


def shapes():
    meshes = northwest.local_meshes()
    xyz, faces = northwest.read_mesh(CLOSURE)
    tri = xyz[faces]
    meshes['closure'] = (tri, shapely.STRtree(shapely.polygons(tri[:, :, :2])))
    return meshes


def footprint(meshes, names):
    return shapely.union_all([shapely.union_all(shapely.polygons(meshes[key][0][:, :, :2])) for key in names])


def local_heights(meshes, names, point):
    samples = []
    for name in names:
        triangles, tree = meshes[name]
        nearby = tree.query(shapely.Point(point).buffer(1e-7), predicate='intersects')
        samples.extend(vertical_z(triangles[index], point) for index in nearby)
    return samples


def component(sample, occupied, ceiling):
    west, south, east, north = SEARCH
    gx, gy = np.meshgrid(np.arange(west, east + 1), np.arange(south, north + 1))
    nodes = sample(np.column_stack((gx.ravel(), gy.ravel())), ceiling).reshape(gx.shape)
    allowed = np.isfinite(nodes)
    row, col = np.where(allowed[:-1, :-1] & allowed[:-1, 1:] & allowed[1:, :-1] & allowed[1:, 1:])
    cells = shapely.box(gx[row, col], gy[row, col], gx[row, col] + 1, gy[row, col] + 1)
    missing = shapely.difference(cells, occupied)
    candidates = [part for part in shapely.get_parts(shapely.union_all(missing))
                  if part.geom_type == 'Polygon' and part.covers(SEED)]
    if len(candidates) != 1:
        raise RuntimeError(f'Expected one source-supported component at the measured dark side ({ceiling=})')
    selected = candidates[0]
    search_edge = selected.boundary.intersection(shapely.box(*SEARCH).boundary.buffer(EPS)).length
    return selected, missing, search_edge


def probes(meshes, offset, sample, candidate=None, ceiling=CEILING):
    folder = REPORT / 'baseline-radeon'
    capture = json.loads((folder / 'views.json').read_text(encoding='utf-8'))
    record = capture['day']['west-end']
    eye = np.array([record['E'], record['N'], record['feet'] + record['eye']])
    pose = ((record['azimuth'] + 90.) % 360., record['pitch'], record['fov'])
    image = read_image(folder / 'day/west-end.png')
    if digest(folder / 'day/west-end.png') != record['image_sha256']:
        raise RuntimeError('The dark-edge evidence does not match its native camera receipt')
    h, w = image.shape[:2]
    uv = [(u, v) for u in (.135,.20,.25,.30,.32,.35,.38,.42) for v in (.463,.483,.503,.523,.543)]
    dirs = [northwest.camera_ray(*point, h / w, *pose) for point in uv]
    planes = np.array([eye + direction * (.825 - eye[2]) / direction[2] for direction in dirs])
    noaa = northwest.local_noaa(planes[:, :2], offset)
    cudem = source_values(RAW_BED, planes[:, :2], offset)
    local = sample(planes[:, :2], ceiling)
    records = []
    for point, direction, projected, land, floor, src in zip(uv, dirs, planes, noaa, cudem, local):
        unit = direction / np.linalg.norm(direction)
        nearest = {name: heights for name in (*LAND, *BED)
                   if (heights := local_heights(meshes, (name,), projected[:2]))}
        records.append(dict(uv=point, projected_water_m=projected.tolist(), terrain_at_water_xy_m=nearest,
                            RGB=local_color(image, point), noaa_samples=land, cudem_nearest_m=floor,
                            cudem_bilinear_floor_m=float(src) if np.isfinite(src) else None,
                            new_ray_hit_m=triangle_hits(candidate, eye, unit, maximum=120.) if candidate is not None else None))
    return records


def write(path, result):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')


def build(output, sample, offset, meshes, occupied, ceiling, enclosed=()):
    poly, missing, cutoff = component(sample, occupied, ceiling)
    if not 200. < poly.area < 700. or cutoff > EPS:
        raise RuntimeError(f'The broader usable source component leaks through the test bounds: {poly.area:.3f} m², {cutoff:.3f} m')
    beds = BED
    base = None
    if enclosed:
        prior = REPORT / 'trial-bed-20cm'
        audit = json.loads((prior / 'audit.json').read_text(encoding='utf-8'))
        obj = prior / 'west_bed.obj'
        if digest(obj) != audit['obj_sha256'] or audit['source_sha256'] != digest(RAW_BED):
            raise RuntimeError('The already verified base patch changed')
        base = northwest.read_mesh(obj)
        base_faces = base[0][base[1]]
        base_polygons = shapely.polygons(base_faces[:, :, :2])
        meshes['base_trial'] = base_faces, shapely.STRtree(base_polygons)
        beds = (*BED, 'base_trial')
        occupied = shapely.union(occupied, shapely.union_all(base_polygons))
        holes = [shapely.Polygon(ring) for part in shapely.get_parts(occupied) if part.geom_type == 'Polygon'
                 for ring in part.interiors]
        selected = [hole for hole in holes if any(hole.covers(POCKET_SEEDS[name]) for name in enclosed)]
        if len(selected) != len(enclosed) or any(not 5 < hole.area < 30 for hole in selected):
            raise RuntimeError('Expected the requested small enclosed dark pockets')
        poly = shapely.union_all(selected)
        if poly.boundary.difference(occupied.buffer(EPS)).length > EPS:
            raise RuntimeError('An enclosed pocket is not supported by retained surrounding geometry')
        ceiling = POCKET_CEILING
        lo, hi = np.array(poly.bounds).reshape(2, 2)
        x, y = np.meshgrid(np.arange(np.floor(lo[0]), np.ceil(hi[0]), .5),
                           np.arange(np.floor(lo[1]), np.ceil(hi[1]), .5))
        missing = shapely.box(x.ravel(), y.ravel(), x.ravel() + .5, y.ravel() + .5)
    parts = [p for p in shapely.get_parts(shapely.intersection(missing, poly)) if p.geom_type == 'Polygon' and p.area > 1e-9]
    pieces = [np.asarray(p.exterior.coords)[:3] for p in shapely.get_parts(shapely.constrained_delaunay_triangles(parts))
              if p.area > 1e-9]
    points, indices = np.unique(np.round(np.array(pieces).reshape(-1, 2), 8), return_inverse=True, axis=0)
    faces = indices.reshape(-1, 3)
    height_source = sample(points, ceiling)
    z = height_source.copy()
    pinned = []
    for i, point in enumerate(points):
        retained = local_heights(meshes, beds, point)
        if retained:
            if max(retained) - min(retained) > EPS:
                raise RuntimeError(f'Conflicting retained bed heights at {point}')
            z[i] = retained[0]
            pinned.append(i)
    vertices = np.column_stack((points, z))
    xyz = vertices[faces]
    # Verify source stencils within triangles as well as at exported nodes on the rotated native grid.
    weights = np.array([(i / 4, j / 4, 1 - (i + j) / 4) for i in range(5) for j in range(5 - i)])
    interior = (weights @ xyz[:, :, :2]).reshape(-1, 2)
    if not np.isfinite(z).all() or not np.isfinite(sample(interior, ceiling)).all():
        raise RuntimeError('The component crosses a disallowed source stencil')
    pin_change = float(np.abs(z - height_source).max())
    depths = TROUGH - z
    normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    if (np.abs(normals[:, 2]) < 1e-9).any():
        raise RuntimeError('The clipped source mesh has degenerate faces')
    faces[normals[:, 2] < 0] = faces[normals[:, 2] < 0, ::-1]
    grade = float((np.linalg.norm(normals[:, :2], axis=1) / np.abs(normals[:, 2])).max())
    planar = shapely.polygons(vertices[faces, :2])
    actual = shapely.union_all(planar)
    overlap = actual.intersection(occupied).area
    if (len(pinned) < 8 or pin_change > .27 or depths.min() < .45 or grade > .5
            or overlap > 1e-5 or actual.symmetric_difference(poly).area > 1e-5):
        maximum = int(np.argmax(np.abs(z - height_source)))
        raise RuntimeError(f'Unsafe bed substitution or seam: pins={len(pinned)}, dz={pin_change} at {points[maximum].tolist()}, '
                           f'grade={grade}, clearance={depths.min()}, overlap={overlap}')
    edges = Counter(tuple(sorted((int(a), int(b)))) for face in faces for a, b in zip(face, np.roll(face, -1)))
    rim = shapely.MultiLineString([points[np.array(pair)] for pair, count in edges.items() if count == 1])
    join = rim.intersection(footprint(meshes, beds).boundary.buffer(EPS))
    open_rim = rim.difference(occupied.buffer(EPS))
    max_seam_error = 0.
    seam_samples = 0
    for pair, count in edges.items():
        if count != 1 or not all(index in pinned for index in pair):
            continue
        ends = vertices[np.array(pair)]
        for t in (.25, .50, .75):
            sample_3d = (1 - t) * ends[0] + t * ends[1]
            matching = local_heights(meshes, beds, sample_3d[:2])
            if matching:
                max_seam_error = max(max_seam_error, *(abs(h - sample_3d[2]) for h in matching))
                seam_samples += 1
    if seam_samples < 12 or max_seam_error > 5e-5:
        raise RuntimeError(f'Independent retained bed seam readback disagrees: {seam_samples=}, {max_seam_error=}')
    added_faces = len(faces)
    if base is not None:
        # Keep the original triangulation and the original Z at every shared vertex.
        xyz = np.concatenate((base[0][base[1]], vertices[faces]))
        vertices, indices = np.unique(np.round(xyz.reshape(-1, 3), 8), return_inverse=True, axis=0)
        faces = indices.reshape(-1, 3)
    inspected = probes(meshes, offset, sample, vertices[faces], ceiling)
    shade_sites = [item for item in inspected if .13 <= item['uv'][0] <= .32 and .48 <= item['uv'][1] <= .53]
    passed = sum(item['new_ray_hit_m'] is not None for item in shade_sites)
    # The local component is allowed into the reversible render probe. Coverage
    # below the promotion threshold is retained in its audit and never treated as closure.
    if passed < .40 * len(shade_sites):
        raise RuntimeError(f'Insufficient diagnosed visual area has usable source floor: {passed}/{len(shade_sites)}')
    output.mkdir()
    mesh = output / 'west_bed.obj'
    with mesh.open('x', encoding='ascii') as stream:
        stream.write('# Project-local East, North, Z in metres. CUDEM and unchanged bed seam.\n')
        np.savetxt(stream, vertices, fmt='v %.8f %.8f %.8f')
        np.savetxt(stream, faces + 1, fmt='f %d %d %d')
    write(output / 'audit.json', dict(bounds_m=actual.bounds, area_m2=actual.area, vertices=len(vertices), faces=len(faces),
          source_sha256=digest(RAW_BED), obj_sha256=digest(mesh), source_ceiling_m=ceiling,
          source_z_m=[float(z.min()), float(z.max())], source_stencil_checks=len(interior),
          pinned_vertices=len(pinned), maximum_pin_displacement_m=pin_change, minimum_wave_trough_clearance_m=float(depths.min()),
          maximum_grade=grade, retained_overlap_m2=overlap, bed_join_m=join.length, exposed_source_edge_m=open_rim.length,
          imposed_search_edge_m=cutoff, seam_samples=seam_samples, maximum_seam_error_m=max_seam_error,
          source_rays=inspected, diagnosed_dark_rays=len(shade_sites), dark_ray_hits=passed,
          dark_ray_misses=len(shade_sites) - passed, promotion_ray_coverage_passed=passed >= .65 * len(shade_sites),
          enclosed_pockets_added=enclosed, new_faces=added_faces,
          limits='Geometry is render-only. Local MSL and NAVD88 are unaligned. Source eligibility is a depth and coverage restriction.'))
    print(f'{actual.area:.3f} m², {len(faces)} faces, {passed}/{len(shade_sites)} original edge rays', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('survey', 'build', 'pockets'))
    parser.add_argument('--ceiling', type=float, choices=(.20, .25), default=CEILING)
    parser.add_argument('--pocket', choices=(*POCKET_SEEDS, 'both'), default='both')
    args = parser.parse_args()
    offset, sample = sampler()
    meshes = shapes()
    occupied = footprint(meshes, (*BED, *LAND))
    if args.action == 'survey':
        candidates = {}
        for cap in (0., .10, CEILING, .25):
            poly, _, imposed = component(sample, occupied, cap)
            candidates[str(cap)] = dict(bounds_m=poly.bounds, area_m2=poly.area, imposed_edge_m=imposed)
        write(REPORT / 'source-survey.json', dict(search_m=SEARCH, candidates=candidates,
              source_sha256=digest(RAW_BED), projections=probes(meshes, offset, sample)))
        print(json.dumps(candidates, indent=2), flush=True)
    elif args.action == 'build':
        build(REPORT / f'trial-bed-{round(args.ceiling*100)}cm', sample, offset, meshes, occupied, args.ceiling)
    else:
        enclosed = tuple(POCKET_SEEDS) if args.pocket == 'both' else (args.pocket,)
        build(REPORT / f'trial-bed-pockets-{args.pocket}', sample, offset, meshes, occupied, CEILING, enclosed=enclosed)
