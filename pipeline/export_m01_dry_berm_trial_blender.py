"""Export the guarded dry berm candidate using the installed shoreline's import axes."""

import hashlib
import json
from pathlib import Path

import bpy


folder = Path(__file__).resolve().parents[1] / 'data/derived/noaa_m01_dry_berm_shoulder_trial'
source = folder / 'shore_1m.obj'
target = folder / 'shore_1m.fbx'
audit = json.loads((folder / 'audit.json').read_text(encoding='utf-8'))
with source.open('rb') as stream:
    checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
if target.exists() or audit['status'] != 'passed numerical guards' or audit['output']['sha256'] != checksum:
    raise RuntimeError('Expected verified source and a fresh FBX destination')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(source), forward_axis='Y', up_axis='Z')
(mesh,) = bpy.context.selected_objects
mesh.name = 'M01DryBermShoulders'
for polygon in mesh.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True, object_types={'MESH'}, axis_forward='-Y',
                         axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
with target.open('rb') as stream:
    checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
with (folder / 'export.json').open('x', encoding='utf-8') as stream:
    json.dump({'sha256': checksum, 'vertices': len(mesh.data.vertices), 'faces': len(mesh.data.polygons)}, stream, indent=2)
print('EXPORTED', target, len(mesh.data.vertices), len(mesh.data.polygons))
