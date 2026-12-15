"""Export E462 refinement variants with inherited normals along the fixed wet band and seam."""

import hashlib
import json
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'data/derived/noaa_m01_e462_dry_submeter_trial'
DRY_PARENT_MINIMUM_M = .93625


def read_obj(path):
    vertices, faces = [], []
    with path.open(encoding='ascii') as stream:
        for row in stream:
            values = row.split()
            if not values:
                continue
            if values[0] == 'v':
                vertices.append(tuple(map(float, values[1:4])))
            elif values[0] == 'f':
                faces.append(tuple(int(item.split('/')[0])-1 for item in values[1:4]))
    if not vertices or not faces:
        raise RuntimeError(f'Missing triangular geometry in {path}')
    return vertices, faces


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def geometry(name, positions, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(positions, [], faces, shade_flat=False)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def pinned_original_vertices(positions, faces):
    wet_band = set()
    edges = {}
    for a,b,c in faces:
        if min(positions[index][2] for index in (a,b,c)) <= DRY_PARENT_MINIMUM_M:
            wet_band.update((a,b,c))
        for edge in ((a,b),(b,c),(c,a)):
            key = tuple(sorted(edge))
            edges[key] = edges.get(key,0)+1
    wet_band.update(index for edge,value in edges.items() if value == 1 for index in edge)
    return wet_band


def export():
    audit = json.loads((FOLDER/'audit.json').read_text(encoding='utf-8'))
    mapping = json.loads((FOLDER/'normal-map.json').read_text(encoding='utf-8'))
    if audit['status'] != 'passed numerical guards' or (FOLDER/'export.json').exists():
        raise RuntimeError('Expected verified inputs and fresh export targets')
    for item in [audit['parent_source'], *audit['outputs'].values()]:
        source = ROOT/item['path']
        if digest(source) != item['sha256']:
            raise RuntimeError(f'Verified OBJ changed: {source}')
    for name in audit['outputs']:
        if (FOLDER/f'{name}.fbx').exists():
            raise FileExistsError(f'Refusing to replace {name}.fbx')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    positions, faces = read_obj(ROOT/audit['parent_source']['path'])
    baseline = geometry('InstalledE462CoastInset', positions, faces)
    inherited = [v.normal.copy() for v in baseline.data.vertices]
    if len(inherited) != mapping['original_vertices'] or min(normal.length for normal in inherited) < .9:
        raise RuntimeError('Unexpected original smooth normals')
    pins = pinned_original_vertices(positions, faces)
    for label in ['midpoint_endpoints','transition_centres']:
        for parents in mapping[label]:
            index = len(inherited)
            inherited.append(sum((inherited[k] for k in parents), Vector((0.,0.,0.))).normalized())
            if any(k in pins for k in parents):
                pins.add(index)
    allowed_detail = set(mapping['refresh_detail_normals']) - pins
    result = {}
    for name in ['coplanar', 'dry-detail']:
        target = FOLDER/f'{name}.fbx'
        points, faces = read_obj(FOLDER/f'{name}.obj')
        obj = geometry('E462' + name.replace('-','').title(), points, faces)
        normals = inherited.copy()
        if name == 'dry-detail':
            for index in allowed_detail:
                normals[index] = obj.data.vertices[index].normal.copy()
        obj.data.normals_split_custom_set_from_vertices(normals)
        obj.data.update()
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True, object_types={'MESH'},
                                 axis_forward='-Y', axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
        result[name] = {'sha256': digest(target), 'vertices':len(points),'faces':len(faces),
                        'pinned_inherited_vertex_normals':len(pins),
                        'recomputed_vertex_normals':len(allowed_detail) if name == 'dry-detail' else 0}
    with (FOLDER/'export.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    export()
