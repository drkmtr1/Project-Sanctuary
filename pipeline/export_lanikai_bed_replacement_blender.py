"""Export disposable seabed replacement and retained bed without overwrites."""
from pathlib import Path
import bpy
import sys

root=Path(__file__).resolve().parents[1]
folder=root/('data/derived/noaa_lanikai_route_bed_replacement_trial_coast_gaps' if '--coast-gaps' in sys.argv else 'data/derived/noaa_lanikai_route_bed_replacement_trial_expanded_gaps' if '--expanded-gaps' in sys.argv else 'data/derived/noaa_lanikai_route_bed_replacement_trial_multi_gap' if '--multi-gap' in sys.argv else 'data/derived/noaa_lanikai_route_bed_replacement_trial_seam_blend' if '--seam-blend' in sys.argv else 'data/derived/noaa_lanikai_route_bed_replacement_trial_clearance' if '--clearance' in sys.argv else 'data/derived/noaa_lanikai_route_bed_replacement_trial')
for name in ('lanikai_route_replacement','lanikai_retained_bed'):
 source=folder/(name+'.obj');target=folder/(name+'.fbx')
 if not source.is_file() or target.exists():raise RuntimeError(f'Missing source or output exists: {name}')
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z')
 mesh=bpy.context.selected_objects[0]
 for face in mesh.data.polygons:face.use_smooth=True
 bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
 print('EXPORTED',name,len(mesh.data.vertices),len(mesh.data.polygons))
