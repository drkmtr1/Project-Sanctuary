"""Lower a submerged v44 shore seam for a bounded sunrise rendering trial."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from build_e462_gentle_floor_experiment import grades, mesh_edges
from build_lanikai_shore_smooth_experiment import DERIVED, ROOT, WATER_Z_M, read_mesh


OUTPUT = DERIVED / "noaa_10335_e145_submerged_seam_trial"
INPUTS = {
    "shore_1m": DERIVED / "noaa_10335_shore/shore_1m.obj",
    "shore_gap_waterguided_trial": DERIVED / "noaa_cudem_9428/shore_gap_waterguided_trial.obj",
}
CAP_M = 0.650
TARGETS_M = ((144.18, 53.58), (145.0, 53.56), (145.38, 52.44), (145.74, 52.36))


def feather(distance, inner, outer):
    t = np.clip((distance - inner) / (outer - inner), 0, 1)
    return 1 - t * t * (3 - 2 * t)


def proposed_adjustment(vertices):
    east, north, height = vertices.T
    east_offset = east - 145.0
    shore_offset = north - 53.0 + 0.85 * east_offset
    weight = feather(abs(east_offset), 3.0, 8.0) * feather(abs(shore_offset), 2.25, 5.0)
    return np.round(-np.clip(height - CAP_M, 0, 0.18) * weight, 3)


def point_sample(vertices, faces, point):
    xyz = vertices[faces]
    xy = xyz[:, :, :2]
    point = np.asarray(point)
    nearby = ((xy.min(axis=1) <= point) & (xy.max(axis=1) >= point)).all(axis=1)
    for triangle in xyz[nearby]:
        a, b, c = triangle
        basis = np.column_stack((b[:2] - a[:2], c[:2] - a[:2]))
        determinant = np.linalg.det(basis)
        if abs(determinant) < 1e-10:
            continue
        u, v = np.linalg.solve(basis, point - a[:2])
        if min(u, v, 1 - u - v) >= -1e-9:
            return float(a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]))
    return None


def fit():
    sources = {name: read_mesh(path) for name, path in INPUTS.items()}
    mesh_edges_by_xyz = defaultdict(list)
    frozen = set()
    for name, (vertices, faces) in sources.items():
        # Keeping every vertex in a dry or crossing face preserves the still-water
        # contour and dry ground point-for-point, not just the dry vertex heights.
        dry_faces = (vertices[faces, 2] >= WATER_Z_M).any(axis=1)
        frozen.update(map(tuple, vertices[np.unique(faces[dry_faces])]))
        for (a, b), count in mesh_edges(faces).items():
            if count == 1:
                edge = tuple(sorted((tuple(vertices[a]), tuple(vertices[b]))))
                mesh_edges_by_xyz[edge].append(name)
    for edge, names in mesh_edges_by_xyz.items():
        # Pin open edges and other terrain contacts. Only the shared 1 m seam moves.
        if len(set(names)) != 2:
            frozen.update(edge)

    meshes = {}
    corrections = {}
    mesh_audit = {}
    for name, (vertices, faces) in sources.items():
        delta = proposed_adjustment(vertices)
        adjust_ids = np.flatnonzero(delta)
        delta[adjust_ids] = [0 if tuple(vertices[i]) in frozen else delta[i] for i in adjust_ids]
        after = vertices.copy()
        after[:, 2] += delta
        changed = (delta[faces] != 0).any(axis=1)
        if not changed.any() or (vertices[faces[changed], 2] >= WATER_Z_M).any():
            raise RuntimeError(f"Missing submerged correction or touched dry terrain in {name}")
        xy = vertices[faces[changed], :2]
        jacobian = xy[:, 1:] - xy[:, :1]
        operator = np.linalg.inv(jacobian) @ np.array([[-1, 1, 0], [-1, 0, 1]])
        before_grade = grades(operator, faces[changed], vertices[:, 2])
        after_grade = grades(operator, faces[changed], after[:, 2])
        if ((before_grade <= 0.50) & (after_grade > 0.50)).any():
            raise RuntimeError(f"Introduced a new steep face in {name}")
        mesh_audit[name] = {
            "modified_vertices": int(np.count_nonzero(delta)),
            "maximum_lowering_m": round(float(-delta.min()), 3),
            "max_grade_changed_faces_before": round(float(before_grade.max()), 4),
            "max_grade_changed_faces_after": round(float(after_grade.max()), 4),
        }
        meshes[name] = (after, faces)
        corrections[name] = {tuple(vertices[i]): delta[i] for i in np.flatnonzero(delta)}

    shared_changed = []
    for edge, names in mesh_edges_by_xyz.items():
        if len(set(names)) == 2:
            for vertex in edge:
                a, b = [corrections[name].get(vertex, 0) for name in names]
                if a != b:
                    raise RuntimeError("Shared boundary vertex displacement mismatch")
            if any(vertex in corrections[names[0]] for vertex in edge):
                shared_changed.append(edge)
    if not shared_changed:
        raise RuntimeError("Trial did not reach the shared seam")

    def top_at(terrain, point):
        hits = [point_sample(points, faces, point) for points, faces in terrain.values()]
        return max((height for height in hits if height is not None), default=None)

    targets = []
    for point in TARGETS_M:
        before, after = top_at(sources, point), top_at(meshes, point)
        if before is None or after is None or after >= before:
            raise RuntimeError(f"Target depth failed at {point}")
        targets.append({"east_north_m": point, "before_m": round(before, 4), "after_m": round(after, 4)})
    audit = {
        "inputs": {name: path.relative_to(ROOT).as_posix() for name, path in INPUTS.items()},
        "water_height_m": WATER_Z_M,
        "changed_meshes": mesh_audit,
        "shared_seam_modified_m": round(sum(np.linalg.norm(np.subtract(a[:2], b[:2]))
                                             for a, b in shared_changed), 3),
        "max_shared_displacement_mismatch_m": 0.0,
        "samples": targets,
        "limitations": "Bounded artistic submerged grading. XY, topology and still-water contour preserved. "
                       "Requires rendering, refraction and player collision validation in Unreal.",
    }
    return meshes, audit


def build(output):
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    meshes, audit = fit()
    output.mkdir(parents=True)
    for name, (vertices, faces) in meshes.items():
        with (output / f"{name}.obj").open("x", encoding="ascii", newline="\n") as stream:
            stream.write("# E145 submerged shoreline trial. Local east, north and height in metres.\n")
            np.savetxt(stream, vertices, fmt="v %.3f %.3f %.3f")
            np.savetxt(stream, faces + 1, fmt="f %d %d %d")
    (output / "floor_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    build(parser.parse_args().output)
