"""Export the experimental Lanikai floor; never overwrite a prior trial."""
from pathlib import Path
import bpy
import sys
root=Path(__file__).resolve().parents[1]
if '--route-collision' in sys.argv: folder=root/'data/derived/noaa_10335_lanikai_route_collision_only_trial'
elif '--supported-extension' in sys.argv: folder=root/'data/derived/noaa_10335_lanikai_shallow_floor_supported_extension_experiment'
elif '--wide-ends' in sys.argv: folder=root/'data/derived/noaa_10335_lanikai_shallow_floor_wide_ends_experiment'
else: folder=root/'data/derived/noaa_10335_lanikai_shallow_floor_experiment'
name='lanikai_route_floor_collision' if '--route-collision' in sys.argv else 'lanikai_shallow_floor'
source=folder/(name+'.obj');target=folder/(name+'.fbx')
if not source.is_file() or target.exists():raise RuntimeError('Missing input or refusing to overwrite output')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z')
mesh=bpy.context.selected_objects[0]
for face in mesh.data.polygons:face.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('EXPORTED',len(mesh.data.vertices),len(mesh.data.polygons))
