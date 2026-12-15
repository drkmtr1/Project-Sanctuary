"""Find land-facing pockets and steep pinned edges in the open E760 gap.

The audit reconstructs the original v46 mesh footprints, then compares the
current four-node shallow-water eligibility with all finite source support.
It classifies topology and source constraints without generating terrain.
"""

import argparse
import hashlib
import json

import numpy as np
import shapely

from audit_open_shore_support import SCAN_HI, SCAN_LO, PROBE, component_at_probe, source_nodes
from build_lanikai_route_bed_replacement import (
    MAX_GRADE, MIN_CONTACT_M, PRECISION_M, TOLERANCE_M, V46_SURFACES,
    boundary_segments, coast, support_footprint,
)


REPORT = coast.ROOT / 'reports/local/shore-open-e760-topology.json'
DEFAULT_APRON_DISTANCE_M = 4.0
RIM_SAMPLE_INTERVAL_M = 0.25


def polygonal(geometry):
    return shapely.union_all(coast.polygonal(geometry), grid_size=PRECISION_M)


def linear(geometry):
    lines = [part for part in shapely.get_parts(geometry)
             if part.geom_type in ('LineString', 'MultiLineString')]
    return shapely.union_all(lines, grid_size=PRECISION_M)


def contact(first, second):
    return linear(shapely.intersection(first, second, grid_size=PRECISION_M))


def source_support(nodes, lower, upper):
    mask = nodes[:-1, :-1] & nodes[1:, :-1] & nodes[:-1, 1:] & nodes[1:, 1:]
    row, column = np.where(mask)
    return support_footprint(lower + np.column_stack((column, row)), lower, upper)


def shoreline_meshes(lower, upper):
    coast.LO, coast.HI = SCAN_LO, SCAN_HI
    ground = {}
    for label, relative in V46_SURFACES.items():
        path = coast.DERIVED / relative
        if path != coast.BED:
            nearby = coast.local_faces([path], 10)
            if len(nearby):
                ground[label] = nearby
    land = shapely.union_all(shapely.polygons(np.concatenate(list(ground.values()))[:, :, :2]),
                             grid_size=PRECISION_M)
    vertices, faces = coast.read_mesh(coast.BED)
    triangles = vertices[faces, :2]
    clip = shapely.box(*lower, *upper).buffer(12)
    faces = shapely.polygons(triangles)
    seabed = shapely.union_all(faces[shapely.intersects(faces, clip)], grid_size=PRECISION_M)
    return ground, land, seabed


def line_summary(line):
    parts = sorted((part for part in shapely.get_parts(shapely.line_merge(line)) if part.length > PRECISION_M),
                   key=lambda part: (-part.length, part.bounds))
    return {'length_m': line.length, 'connected_sections': [
        {'length_m': part.length, 'bounds_east_north_m': part.bounds} for part in parts
    ]}


def rim_distances(line, geometry):
    points = np.unique(shapely.get_coordinates(shapely.segmentize(line, RIM_SAMPLE_INTERVAL_M)), axis=0)
    distances = shapely.distance(shapely.points(points), geometry)
    return {'samples': len(points), 'median_m': float(np.median(distances)), 'max_m': float(distances.max())}


def land_edge_grade(ground, land, rim):
    summaries = []
    for label, triangles in ground.items():
        edges = boundary_segments(triangles, land)
        if not len(edges):
            continue
        lines = shapely.linestrings(edges[:, :, :2])
        widths = shapely.length(shapely.intersection(lines, rim, grid_size=PRECISION_M))
        hits = widths > PRECISION_M
        if not hits.any():
            continue
        edges = edges[hits]
        vector = edges[:, 1, :] - edges[:, 0, :]
        run = np.linalg.norm(vector[:, :2], axis=1)
        if (run <= PRECISION_M).any():
            raise RuntimeError(f'{label} has an exposed vertical segment in the source footprint')
        rise = np.abs(vector[:, 2])
        grades = rise / run
        steep = grades > MAX_GRADE
        maximum = np.argmax(grades)
        lower_bound = np.maximum(rise - MAX_GRADE * run, 0) / 2
        summaries.append({
            'mesh_actor': label,
            'overlapping_land_rim_m': float(widths[hits].sum()),
            'exposed_source_edges': len(edges),
            'edges_above_grade_limit': int(steep.sum()),
            'rim_on_edges_above_grade_limit_m': float(widths[hits][steep].sum()),
            'max_source_edge_grade': float(grades[maximum]),
            'max_grade_edge_endpoints_east_north_z_m': edges[maximum].tolist(),
            'at_least_one_vertex_must_move_by_at_least_m': float(lower_bound.max()),
        })
    return summaries


def inspect_pockets(finite_gap, shallow_gap, finite_support, land, seabed, scan, apron_distance):
    land_band = land.buffer(apron_distance)
    inherited_rim = shapely.union(land.boundary, seabed.boundary, grid_size=PRECISION_M)
    fringe = polygonal(shapely.difference(finite_gap, shallow_gap, grid_size=PRECISION_M))
    accepted = []
    records = []
    for piece in sorted(coast.polygonal(fringe), key=lambda part: (-part.area, part.bounds)):
        shallow_contact = contact(piece.boundary, shallow_gap.boundary).length
        if shallow_contact <= TOLERANCE_M:
            continue
        land_contact = contact(piece.boundary, land.boundary).length
        outside_apron = piece.difference(land_band).area
        if piece.distance(scan.boundary) <= TOLERANCE_M:
            classification = 'cropped inland branch'
        elif piece.distance(finite_support.boundary) <= TOLERANCE_M:
            classification = 'open to missing source data'
        elif min(shallow_contact, land_contact) < MIN_CONTACT_M:
            classification = 'insufficient original terrain attachment'
        elif outside_apron > 1e-5:
            classification = 'outside the near-land apron'
        else:
            classification = 'bounded land-facing pocket'
            accepted.append(piece)
        records.append({
            'bounds_east_north_m': piece.bounds,
            'area_m2': piece.area,
            'shallow_gap_contact_m': shallow_contact,
            'land_contact_m': land_contact,
            'area_beyond_land_apron_m2': outside_apron,
            'classification': classification,
        })
    pocket_union = shapely.union_all(accepted, grid_size=PRECISION_M)
    expanded = shapely.union(shallow_gap, pocket_union, grid_size=PRECISION_M)
    open_rim = linear(shapely.difference(expanded.boundary, inherited_rim, grid_size=PRECISION_M))
    return {
        'max_apron_distance_m': apron_distance,
        'accepted_pocket_count': len(accepted),
        'accepted_pocket_area_m2': pocket_union.area,
        'proposed_connected_area_m2': expanded.area,
        'remaining_unattached_rim': line_summary(open_rim),
        'pockets': records,
    }


def provenance(ground):
    sources = {'NOAA CUDEM raster': coast.CUDEM, 'CUDEM rendered bed': coast.BED}
    sources.update({name: coast.DERIVED / V46_SURFACES[name] for name in ground})
    result = {}
    for name, path in sources.items():
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        result[name] = {'path': path.relative_to(coast.ROOT).as_posix(), 'sha256': digest}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apron-distance', type=float, default=DEFAULT_APRON_DISTANCE_M,
                        help='Maximum horizontal distance from an existing land footprint in meters.')
    args = parser.parse_args()
    if not np.isfinite(args.apron_distance) or args.apron_distance <= 0:
        parser.error('The apron distance must be finite and positive')
    output = REPORT if args.apron_distance == DEFAULT_APRON_DISTANCE_M else REPORT.with_name(
        f'{REPORT.stem}-{args.apron_distance:g}m.json')
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    scan = shapely.box(*lower, *upper)
    raster = source_nodes()
    finite = np.isfinite(raster)
    finite_support = source_support(finite, lower, upper)
    shallow_support = source_support(finite & (raster <= coast.MAX_SOURCE_HEIGHT_M), lower, upper)
    ground, land, seabed = shoreline_meshes(lower, upper)
    occupied = shapely.union(land, seabed, grid_size=PRECISION_M)
    finite_gap = component_at_probe(shapely.difference(finite_support, occupied, grid_size=PRECISION_M))
    shallow_gap = component_at_probe(shapely.difference(shallow_support, occupied, grid_size=PRECISION_M))
    land_rim = contact(shallow_gap.boundary, land.boundary)
    bed_rim = contact(shallow_gap.boundary, seabed.boundary)
    free_rim = linear(shapely.difference(shallow_gap.boundary, shapely.union(land_rim, bed_rim,
                      grid_size=PRECISION_M), grid_size=PRECISION_M))
    result = {
        'scan_bounds_east_north_m': [*lower, *upper],
        'probe_east_north_m': [PROBE.x, PROBE.y],
        'shallow_source_node_ceiling_m': coast.MAX_SOURCE_HEIGHT_M,
        'max_grade_for_replacement': MAX_GRADE,
        'finite_support_component_m2': finite_gap.area,
        'shallow_component_m2': shallow_gap.area,
        'nonfinite_source_nodes': int((~finite).sum()),
        'boundaries': {
            'land': line_summary(land_rim),
            'bed': line_summary(bed_rim),
            'unattached': line_summary(free_rim),
            'unattached_distance_to_land': rim_distances(free_rim, land),
        },
        'source_edge_grades': land_edge_grade(ground, land, land_rim),
        'land_apron_topology': inspect_pockets(finite_gap, shallow_gap, finite_support, land, seabed,
                                               scan, args.apron_distance),
        'sources': provenance(ground),
        'limitations': ('The near-land apron is an exact XY eligibility test within finite source support. '
                        'It does not designate water or author a surface. The projected heights are '
                        'from different vertical datums. Grades are for existing rim edges and '
                        'establish lower bounds on required regrading, not feasible final slopes.'),
    }
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(output)


if __name__ == '__main__':
    main()
