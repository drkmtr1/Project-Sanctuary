"""Export the bounded experimental inland lip, without replacing outputs."""
from pathlib import Path
import sys
import bpy

name='noaa_continuous_coast_walkable_lips_trial_combined' if '--combined' in sys.argv else 'noaa_continuous_coast_walkable_lips_trial' if '--coast' in sys.argv else 'noaa_e760_inland_lip_trial_deep' if '--deep' in sys.argv else 'noaa_e760_inland_lip_trial'
folder=Path(__file__).resolve().parents[1]/'data/derived'/name
source=folder/'coast_1m_inset.obj';target=folder/'coast_1m_inset.fbx'
if not source.is_file() or target.exists():raise RuntimeError('Missing source or refusing to overwrite output')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z');mesh=bpy.context.selected_objects[0]
for face in mesh.data.polygons:face.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('EXPORTED',len(mesh.data.vertices),len(mesh.data.polygons))
