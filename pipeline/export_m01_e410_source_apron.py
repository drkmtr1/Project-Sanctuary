"""Export the verified E410 source apron to Unreal in metres."""

import json
from pathlib import Path

import bpy


WORK = Path(__file__).resolve().parents[1] / 'reports/local/m01-e410-water-corner/source-apron-verified'
SOURCE = WORK / 'restored_shore_apron.obj'
FBX = WORK / 'restored_shore_apron.fbx'
manifest = json.loads((WORK / 'audit.json').read_text(encoding='utf-8'))['audit']
if not SOURCE.exists() or FBX.exists() or manifest['potential_exposed_boundary_edges']:
    raise RuntimeError('Expected a verified source apron and fresh FBX destination')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(SOURCE),forward_axis='Y',up_axis='Z')
mesh, = bpy.context.selected_objects
if len(mesh.data.vertices)!=manifest['vertices'] or len(mesh.data.polygons)!=manifest['triangles']:
    raise RuntimeError('Blender import changed the audited mesh counts')
for polygon in mesh.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(FBX),use_selection=True,object_types={'MESH'},
                         axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
