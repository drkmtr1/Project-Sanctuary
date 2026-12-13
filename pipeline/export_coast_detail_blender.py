"""Export the isolated coast-detail meshes using the existing UE axis convention."""
from pathlib import Path
import sys
import bpy
root=Path(__file__).resolve().parents[1]
folder=root/('data/derived/noaa_10335_coast_detail_experiment_compact' if '--beach-compact' in sys.argv else 'data/derived/noaa_10335_coast_detail_experiment_beach' if '--beach-focused' in sys.argv else 'data/derived/noaa_10335_coast_detail_experiment')
for stem in ('coast_5m_cutout','coast_1m_inset','coast_1m_5m_connector'):
    src=folder/(stem+'.obj')
    if not src.is_file(): raise RuntimeError('Missing mesh: '+str(src))
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.ops.wm.obj_import(filepath=str(src),forward_axis='Y',up_axis='Z')
    objects=list(bpy.context.selected_objects)
    if len(objects)!=1 or objects[0].type!='MESH': raise RuntimeError('Expected one mesh: '+stem)
    mesh=objects[0];mesh.name=stem
    for poly in mesh.data.polygons:poly.use_smooth=True
    bpy.ops.export_scene.fbx(filepath=str(folder/(stem+'.fbx')),use_selection=True,
                             object_types={'MESH'},axis_forward='-Y',axis_up='Z',
                             apply_unit_scale=True,add_leaf_bones=False)
    print('COAST_DETAIL_EXPORTED',stem,len(mesh.data.vertices),len(mesh.data.polygons))
