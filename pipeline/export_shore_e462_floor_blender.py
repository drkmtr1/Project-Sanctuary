"""Export an isolated E462 shoreline candidate for Unreal testing."""
from pathlib import Path
import bpy
import sys
part='visible' if '--matched-visible' in sys.argv else 'collision' if '--matched-collision' in sys.argv else None
folder=Path(__file__).resolve().parents[1]/('data/derived/noaa_10335_e462_far_toe_matched_experiment' if part else 'data/derived/noaa_10335_e462_route_shelf_experiment' if '--shelf' in sys.argv else 'data/derived/noaa_10335_e462_floor_gentle_experiment' if '--gentle' in sys.argv else 'data/derived/noaa_10335_e462_floor_experiment')
name='e462_far_toe_'+part if part else 'e462_route_shelf' if '--shelf' in sys.argv else 'e462_floor'
source=folder/(name+'.obj');target=folder/(name+'.fbx')
if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing overwrite')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
for face in mesh.data.polygons:face.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('EXPORTED',len(mesh.data.vertices),len(mesh.data.polygons))
