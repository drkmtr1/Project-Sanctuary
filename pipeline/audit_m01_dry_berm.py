"""Trace reported dry scarps from packaged camera poses to the audited terrain OBJ faces."""

import argparse
import json
from pathlib import Path

import numpy as np
import shapely

import audit_m01_beach_traverse as route
import build_e1045_inland_coverage_trial as terrain


REPORTS = route.ROOT / 'reports/local'
CAPTURE = REPORTS / 'm01-packaged-beach-visual-radeon-day/capture.json'
OUTPUT = REPORTS / 'm01-dry-berm-audit.json'
WINDOW = (100., -145., 430., 75.)
PIXELS = {
    '06-south-bend-a': [(894, 487), (907, 474), (919, 459), (932, 445), (945, 427), (968, 418), (998, 409), (1025, 413)],
    '09-northwest-coast': [(762, 451), (775, 455), (785, 459), (795, 469), (805, 477), (817, 481), (831, 487)],
}


def pixel_ray(view, pixel):
    width, height = view['dimensions_px']
    focal = width / (2. * np.tan(np.radians(view['fov']) / 2.))
    bearing, pitch = np.radians([view['grid_heading_deg'], view['pitch']])
    direction_2d = np.array([np.sin(bearing), np.cos(bearing), 0.])
    right = np.array([np.cos(bearing), -np.sin(bearing), 0.])
    up = np.array([0., 0., 1.])
    forward = direction_2d * np.cos(pitch) + up * np.sin(pitch)
    camera_up = up * np.cos(pitch) - direction_2d * np.sin(pitch)
    dx, dy = (pixel[0] + .5 - width / 2.) / focal, (height / 2. - pixel[1] - .5) / focal
    ray = forward + dx * right + dy * camera_up
    return np.array([view['E'], view['N'], view['eye'] + view['feet']]), ray / np.linalg.norm(ray)


def hits(triangles, position, direction):
    edge1, edge2 = (triangles[:, 1:] - triangles[:, :1]).transpose(1, 0, 2)
    p = np.cross(direction, edge2)
    det = np.einsum('ij,ij->i', edge1, p)
    safe = np.where(np.abs(det) > 1e-12, det, 1.)
    origin = position - triangles[:, 0]
    u = np.einsum('ij,ij->i', origin, p) / safe
    q = np.cross(origin, edge1)
    v = q @ direction / safe
    distance = np.einsum('ij,ij->i', edge2, q) / safe
    found = np.flatnonzero((np.abs(det) > 1e-12) & (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1.00000001)
                           & (distance > .02) & (distance < 170.))
    return [(float(distance[index]), int(index)) for index in found]


def native_sample(grid, complete, transform, xy):
    value = float(terrain.native_heights(grid, complete, transform, xy[None, :])[0])
    fractional = np.array(((xy[0] - transform.c) / transform.a, (xy[1] - transform.f) / transform.e))
    col, row = cell = np.floor(fractional).astype(int)
    nw, ne, sw, se = grid[row, col], grid[row, col + 1], grid[row + 1, col], grid[row + 1, col + 1]
    differences = [ne - nw, sw - nw] if (fractional - cell).sum() <= 1. else [se - sw, se - ne]
    grade = np.linalg.norm(np.asarray(differences) / [transform.a, transform.e])
    return value, float(grade)


def trace(source_meshes, capture, grid, complete, transform):
    result = {}
    for name, pixels in PIXELS.items():
        view = capture['views'][name]
        if terrain.digest(CAPTURE.parent / view['image']) != view['sha256']:
            raise RuntimeError(f'{name} screenshot changed')
        rows = []
        for pixel in pixels:
            position, ray = pixel_ray(view, pixel)
            interval = sorted((distance, label, index) for label, faces in source_meshes.items()
                              for distance, index in hits(faces, position, ray))
            if not interval:
                rows.append({'pixel_xy': pixel, 'hit': None})
                continue
            distance, label, index = interval[0]
            face = source_meshes[label][index]
            xyz = position + ray * distance
            try:
                native, native_grade = native_sample(grid, complete, transform, xyz[:2])
                native_delta = float(xyz[2] - native)
            except RuntimeError:
                native, native_grade, native_delta = None, None, None
            rows.append({'pixel_xy': pixel, 'actor': label, 'east_north_z_m': xyz.tolist(),
                         'distance_m': distance, 'face_xyz_m': face.tolist(),
                         'grade': float(terrain.face_grades(face[None])[0]), 'native_z_m': native,
                         'native_grade': native_grade, 'candidate_minus_native_m': native_delta,
                         'other_hits': [{'actor': other, 'distance_m': d} for d, other, _ in interval[1:]]})
        result[name] = {'view': view, 'rays': rows}
    return result


def analyze():
    capture = json.loads(CAPTURE.read_text(encoding='utf-8'))
    if terrain.digest(route.MAP) != capture['map_sha256']:
        raise RuntimeError('Disposable map differs from the photographed candidate')
    meshes, provenance, obstacles = route.active_receivers(shapely.box(*WINDOW),
        json.loads(route.INVENTORY.read_text(encoding='utf-8')))
    grid, complete, transform, _, source = terrain.read_native_source(WINDOW)
    result = trace(meshes, capture, grid, complete, transform)
    recognized = sorted({row['actor'] for view in result.values() for row in view['rays'] if 'actor' in row})
    return {'map_sha256': capture['map_sha256'], 'window': WINDOW, 'source': source,
            'receiver_meshes': [record for record in provenance if record['actor'] in recognized],
            'colliding_nonterrain_bounds_in_window': [name for name, _ in obstacles], 'views': result,
            'limitations': 'Sightlines approximate the first opaque terrain from audited source OBJ geometry and logged camera pose. '
                           'Vegetation and water rendering are excluded; confirm suspect faces by rendered scene and runtime traces.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write a fresh local audit')
    parser.add_argument('--output', type=Path, default=OUTPUT, help='Path for a fresh audit JSON')
    args = parser.parse_args()
    report = analyze()
    if args.write:
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    for name, view in report['views'].items():
        print(name)
        for row in view['rays']:
            if 'actor' in row:
                print(row['pixel_xy'], row['actor'], np.round(row['east_north_z_m'], 3),
                      round(row['grade'], 3), row['native_grade'], row['candidate_minus_native_m'])


if __name__ == '__main__':
    main()
