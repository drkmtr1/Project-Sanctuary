"""Use existing supported vertices to reduce grid steps in one Kailua shore reach."""

from collections import Counter
from hashlib import sha256
import json
from math import hypot
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / 'data/derived'
INPUTS = {
    'noaa_10335': DERIVED / 'noaa_10335_shore/shore_1m.obj',
    'cudem_9428_gap': DERIVED / 'noaa_cudem_9428/shore_gap_fallback.obj',
}
OUTPUT = DERIVED / 'noaa_10335_shore_triangle_experiment'
# Integer millimetres preserve the precision of the input OBJs and avoid
# tolerance-dependent welding. The bounds cover the approximate walking view.
BOUNDS = (-60_000, 50_000, 120_000, 230_000)
CELL = 1000
UPPER_HEIGHT = 1500


def triangle_edges(face):
    a, b, c = face
    return tuple(tuple(sorted(pair)) for pair in ((a, b), (b, c), (c, a)))


def load_support():
    vertices = {}
    noaa = set()
    edges = Counter()
    face_cells = set()
    input_faces = 0
    for source, path in INPUTS.items():
        index = [None]  # OBJ indices start at 1.
        with path.open(encoding='ascii') as stream:
            for line in stream:
                if line.startswith('v '):
                    x, y, z = (round(float(v) * 1000) for v in line.split()[1:])
                    xy = (x, y)
                    if xy in vertices and vertices[xy] != z:
                        raise ValueError(f'Conflicting source elevations at {xy}')
                    vertices[xy] = z
                    if source == 'noaa_10335':
                        noaa.add(xy)
                    index.append(xy)
                elif line.startswith('f '):
                    face = tuple(index[int(v)] for v in line.split()[1:])
                    if len(face) != 3 or len(set(face)) != 3:
                        raise ValueError(f'Expected triangular input faces in {path}')
                    west, north = min(x for x, _ in face), max(y for _, y in face)
                    if max(x for x, _ in face) - west != CELL or north - min(y for _, y in face) != CELL:
                        raise ValueError(f'Face does not fit one grid cell in {path}')
                    face_cells.add((west, north))
                    edges.update(triangle_edges(face))
                    input_faces += 1
    if not input_faces or any(n > 2 for n in edges.values()):
        raise ValueError('Expected a nonempty manifold edge union')
    return vertices, noaa, edges, face_cells, input_faces


def within_bounds(x, y):
    west, south, east, north = BOUNDS
    return west <= x <= east and south <= y <= north


def boundary_stats(edges):
    boundary = [(a, b) for (a, b), incidence in edges.items()
                if incidence == 1 and within_bounds((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
    return {
        'edges': len(boundary),
        'diagonal_edges': sum(a[0] != b[0] and a[1] != b[1] for a, b in boundary),
        'projected_length_m': round(sum(hypot(a[0] - b[0], a[1] - b[1]) for a, b in boundary) / 1000, 3),
    }


def main():
    vertices, noaa, existing_edges, face_cells, input_faces = load_support()
    after = existing_edges.copy()
    triangles = []
    provenance = Counter()
    for x, y in vertices:
        # This order winds counterclockwise as seen from above in east/north coordinates.
        corners = ((x, y), (x, y - CELL), (x + CELL, y - CELL), (x + CELL, y))
        if (x, y) in face_cells or not within_bounds(x + CELL / 2, y - CELL / 2):
            continue
        face = tuple(xy for xy in corners if xy in vertices)
        if len(face) != 3 or not all(0 < vertices[xy] < UPPER_HEIGHT for xy in face):
            continue
        edges = triangle_edges(face)
        # Only replace a right-angle corner with a diagonal. Two sides must
        # already be supported boundary edges and the remaining edge must be new.
        if sorted(existing_edges[e] for e in edges) != [0, 1, 1]:
            continue
        diagonal = next((a, b) for a, b in edges if a[0] != b[0] and a[1] != b[1])
        if existing_edges[diagonal]:
            continue
        triangles.append(face)
        provenance[str(sum(xy in noaa for xy in face))] += 1
        after.update(edges)

    if not triangles or any(n > 2 for n in after.values()):
        raise ValueError('Patch is empty or introduces non-manifold edges')
    index = {xy: i for i, xy in enumerate(sorted({xy for face in triangles for xy in face}), 1)}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / 'shore_corner_triangles.obj').open('w', encoding='ascii', newline='\n') as stream:
        stream.write('# Visual-only trial. X east, Y north, Z provisional mixed source, metres.\n')
        for x, y in index:
            stream.write(f'v {x / 1000:.3f} {y / 1000:.3f} {vertices[x, y] / 1000:.3f}\n')
        for a, b, c in triangles:
            stream.write(f'f {index[a]} {index[b]} {index[c]}\n')

    report = {
        'inputs': {key: {'file': value.relative_to(ROOT).as_posix(), 'sha256': sha256(value.read_bytes()).hexdigest()}
                   for key, value in INPUTS.items()},
        'bounds_east_north_m': [v / 1000 for v in BOUNDS],
        'vertex_height_range_filter_m': [0, UPPER_HEIGHT / 1000],
        'input_triangles_retained': input_faces,
        'added_triangles': len(triangles),
        'added_area_m2': len(triangles) * 0.5,
        'output_vertices': len(index),
        'added_triangles_by_noaa_10335_vertex_count': dict(sorted(provenance.items())),
        'boundary_before': boundary_stats(existing_edges),
        'boundary_after': boundary_stats(after),
        'nonmanifold_edges_after': sum(n > 2 for n in after.values()),
        'vertical_datums': {'noaa_10335': 'NAVD88 GEOID12B', 'cudem_9428_gap': 'local MSL, unaligned to NAVD88'},
        'limitations': 'Adds half-cell interpolation between existing supported vertices, never an unavailable vertex. '
                       'Geometric edge metrics are not surveyed shoreline accuracy. '
                       'Visual trial only. Import without collision and retain the existing terrain and water elevation.',
    }
    (OUTPUT / 'shore-corner-triangles.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
