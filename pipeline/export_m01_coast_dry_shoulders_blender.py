"""Export the disjoint dry-shoulder candidate with the installed shore mesh axes."""

import hashlib
import json
from pathlib import Path

import bpy


folder = Path(__file__).resolve().parents[1] / 'data/derived/noaa_m01_coast_dry_shoulders_trial'
mesh = folder / 'shore_1m.obj'
fbx = folder / 'shore_1m.fbx'
audit = json.loads((folder / 'audit.json').read_text(encoding='utf-8'))
if fbx.exists() or audit['status'] != 'passed numerical guards' or hashlib.sha256(mesh.read_bytes()).hexdigest() != audit['output']['sha256']:
    raise RuntimeError('Expected a verified candidate and a fresh FBX path')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(mesh), forward_axis='Y', up_axis='Z')
(shore,) = bpy.context.selected_objects
shore.name = 'M01CoastDryShouldersTrial'
for polygon in shore.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, object_types={'MESH'}, axis_forward='-Y',
                         axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
checksum = hashlib.sha256(fbx.read_bytes()).hexdigest()
with (folder / 'export.json').open('x', encoding='utf-8') as stream:
    json.dump({'fbx_sha256': checksum, 'vertices': len(shore.data.vertices), 'faces': len(shore.data.polygons)}, stream, indent=2)
print('EXPORTED', fbx)
