"""Audit horizontal coverage of the compact coast experiment's emitted OBJs."""

from decimal import Decimal
import json
from pathlib import Path

from shapely.geometry import Polygon
from shapely.ops import unary_union


ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / 'data/derived'
COMPACT = DERIVED / 'noaa_10335_coast_detail_experiment_compact'
INPUTS = {
    'original_coarse': DERIVED / 'noaa_10335_preview/beach_5m.obj',
    'retained_coarse': COMPACT / 'coast_5m_cutout.obj',
    'fine': COMPACT / 'coast_1m_inset.obj',
    'connector': COMPACT / 'coast_1m_5m_connector.obj',
}
REPORT = ROOT / 'reports/local/coast-compact-coverage-audit.json'
MM2_PER_M2 = 1_000_000
# The OBJ coordinates are exact millimetres. Allow only sub-square-millimetre
# noise from the geometry library's floating-point intersections.
AREA_TOLERANCE_MM2 = 1e-3


def read_obj(path):
    vertices = []
    faces = set()
    with path.open(encoding='ascii') as stream:
        for line in stream:
            fields = line.split()
            if not fields:
                continue
            if fields[0] == 'v':
                scaled = [Decimal(number) * 1000 for number in fields[1:]]
                if len(scaled) != 3 or any(value != value.to_integral_value() for value in scaled):
                    raise ValueError(f'Expected XYZ millimetre coordinates in {path}')
                vertices.append(tuple(int(value) for value in scaled))
            elif fields[0] == 'f':
                indices = tuple(int(token.split('/')[0]) - 1 for token in fields[1:])
                if len(set(indices)) != 3 or len(indices) != 3 or min(indices) < 0 or max(indices) >= len(vertices):
                    raise ValueError(f'Expected a triangle with valid indices in {path}')
                face = tuple(sorted(indices))
                if face in faces:
                    raise ValueError(f'Duplicate face in {path}')
                faces.add(face)
    if not faces:
        raise ValueError(f'No faces in {path}')
    return vertices, faces


def polygons(vertices, faces):
    for face in sorted(faces):
        polygon = Polygon([vertices[index][:2] for index in face])
        if polygon.area <= 0:
            raise ValueError('Degenerate projected triangle')
        yield polygon


def main():
    original_vertices, original_faces = read_obj(INPUTS['original_coarse'])
    retained_vertices, retained_faces = read_obj(INPUTS['retained_coarse'])
    if retained_vertices != original_vertices or not retained_faces < original_faces:
        raise RuntimeError('Coarse cutout does not preserve its original vertex table and face subset')
    removed_faces = original_faces - retained_faces
    fine_vertices, fine_faces = read_obj(INPUTS['fine'])
    connector_vertices, connector_faces = read_obj(INPUTS['connector'])

    removed_triangles = list(polygons(original_vertices, removed_faces))
    removed = unary_union(removed_triangles)
    fine_triangles = list(polygons(fine_vertices, fine_faces))
    connector_triangles = list(polygons(connector_vertices, connector_faces))
    fine = unary_union(fine_triangles)
    connector = unary_union(connector_triangles)
    replacement = fine.union(connector)

    # Only nearby retained 5 m faces can intersect the patch. Filter by
    # bounding boxes before building any geometry for those faces.
    west, south, east, north = replacement.bounds
    retained_nearby = set()
    for face in retained_faces:
        x, y, _ = zip(*(retained_vertices[index] for index in face))
        if min(x) <= east and max(x) >= west and min(y) <= north and max(y) >= south:
            retained_nearby.add(face)
    retained = unary_union(list(polygons(retained_vertices, retained_nearby)))

    areas = {
        'removed_original_coarse': removed.area,
        'covered_original_coarse': removed.intersection(replacement).area,
        'uncovered_original_coarse': removed.difference(replacement).area,
        'fine': fine.area,
        'connector': connector.area,
        'replacement_union': replacement.area,
        'new_coverage_outside_removed_coarse': replacement.difference(removed).area,
        'fine_connector_overlap': fine.intersection(connector).area,
        'replacement_retained_coarse_overlap': replacement.intersection(retained).area,
        'fine_internal_overlap': max(0.0, sum(p.area for p in fine_triangles) - fine.area),
        'connector_internal_overlap': max(0.0, sum(p.area for p in connector_triangles) - connector.area),
    }
    checks = ('uncovered_original_coarse', 'fine_connector_overlap', 'replacement_retained_coarse_overlap',
              'fine_internal_overlap', 'connector_internal_overlap')
    failures = [key for key in checks if areas[key] > AREA_TOLERANCE_MM2]
    report = {
        'inputs': {name: path.relative_to(ROOT).as_posix() for name, path in INPUTS.items()},
        'triangle_counts': {'original_coarse': len(original_faces), 'retained_coarse': len(retained_faces),
                            'removed_original_coarse': len(removed_faces), 'fine': len(fine_faces),
                            'connector': len(connector_faces)},
        'projected_areas_m2': {key: round(value / MM2_PER_M2, 9) for key, value in areas.items()},
        'area_tolerance_m2': AREA_TOLERANCE_MM2 / MM2_PER_M2,
        'failures': failures,
        'limitations': 'This compares the horizontal OBJ footprint. Collision, height agreement, and rendering require separate checks.',
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    result = json.dumps(report, indent=2)
    REPORT.write_text(result + '\n', encoding='utf-8')
    print(result)
    if failures:
        raise RuntimeError(f'Compact coast footprint audit failed: {", ".join(failures)}')


if __name__ == '__main__':
    main()
