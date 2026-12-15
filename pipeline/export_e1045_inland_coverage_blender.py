"""Export only an audited paired E1045 inland restoration trial."""
import json
from pathlib import Path
import sys
import bpy

name='noaa_e1045_inland_coverage_trial_paired_closure' if '--closure' in sys.argv else 'noaa_e1045_inland_coverage_trial_paired'
folder=Path(__file__).resolve().parents[1]/'data/derived'/name
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
assert audit.get('status')=='passed numerical guards' and audit.get('paired_trial',{}).get('status')=='passed numerical guards' and audit.get('geometry_generated') is True, 'Paired geometry did not pass its numerical guards'
for name in ('restored_inland_terrain','retained_bed'):
 source=folder/(name+'.obj');target=folder/(name+'.fbx')
 if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing overwrite: '+name)
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('EXPORTED',name,len(mesh.data.vertices),len(mesh.data.polygons))
