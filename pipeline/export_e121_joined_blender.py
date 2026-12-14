"""Export both bounded E121 trial meshes using the project's existing axes."""
from pathlib import Path
import bpy
import sys
variant='lanikai' if '--lanikai' in sys.argv else 'coast' if '--coast' in sys.argv else 'beach' if '--shared' in sys.argv else None
folder=Path(__file__).resolve().parents[1]/('data/derived/noaa_10335_e121_joined_shallow_trial' if variant is None else 'data/derived/noaa_shared_shore_blend_trial' if variant=='beach' else f'data/derived/noaa_shared_shore_blend_{variant}_trial')
names=('shore_1m','shore_gap_waterguided_trial')
for name in names:
 if not (folder/(name+'.obj')).is_file() or (folder/(name+'.fbx')).exists():raise RuntimeError('Missing input or output already exists: '+name)
for name in names:
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(folder/(name+'.obj')),forward_axis='Y',up_axis='Z')
 (mesh,)=bpy.context.selected_objects;mesh.name=name
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('E121_JOINED_EXPORTED',name,len(mesh.data.vertices),len(mesh.data.polygons))
