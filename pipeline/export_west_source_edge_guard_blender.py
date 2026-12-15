"""Export only an audited temporary west source-edge collision boundary."""
import json
from pathlib import Path
import bpy

folder=Path(__file__).resolve().parents[1]/'data/derived/noaa_west_source_edge_guard_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('collision_only') is not True or audit.get('temporary_invisible_source_edge_boundary') is not True or audit.get('geometry_generated') is not True:raise RuntimeError('Source-edge boundary failed its numerical guards')
source=folder/'west_source_edge_guard.obj';target=folder/'west_source_edge_guard.fbx'
if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing overwrite')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('EXPORTED',len(mesh.data.vertices),len(mesh.data.polygons))
