"""Export only the numerically accepted west inland terrain trial."""
import json
from pathlib import Path
import bpy

folder=Path(__file__).resolve().parents[1]/'data/derived/noaa_west_inland_coverage_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('geometry_generated') is not True:raise RuntimeError('West terrain has not passed its numerical guards')
for name in ('restored_west_terrain','retained_bed'):
 source=folder/(name+'.obj');target=folder/(name+'.fbx')
 if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing overwrite '+name)
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('EXPORTED',name,len(mesh.data.vertices),len(mesh.data.polygons))
