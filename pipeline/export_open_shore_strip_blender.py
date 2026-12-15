"""Export the source-supported open-strip trial for disposable testing."""
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1];folder=root/'data/derived/noaa_e760_open_shore_strip_trial_default'
for name in ('strip_replacement','strip_retained_bed'):
 source=folder/(name+'.obj');target=folder/(name+'.fbx')
 if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing to overwrite '+name)
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('EXPORTED',name,len(mesh.data.vertices),len(mesh.data.polygons))
