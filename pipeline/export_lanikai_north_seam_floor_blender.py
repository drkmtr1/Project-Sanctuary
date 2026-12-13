"""Export isolated northern seam-floor mesh for a disposable Unreal trial."""
from pathlib import Path
import bpy
folder=Path(__file__).resolve().parents[1]/'data/derived/noaa_10335_lanikai_north_seam_floor_experiment'
for stem in ('lanikai_north_seam_floor','lanikai_supported_floor_adjusted'):
 source=folder/(stem+'.obj');target=folder/(stem+'.fbx')
 if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing overwrite')
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('EXPORTED',stem,len(mesh.data.vertices),len(mesh.data.polygons))
