"""Export the separate Lanikai smoothing candidates for disposable UE tests."""
from pathlib import Path
import bpy

root=Path(__file__).resolve().parents[1]
folder=root/'data/derived/noaa_10335_lanikai_shore_smooth_experiment'
for stem in ('lanikai_1m_inset_smooth','shore_corner_triangles_smooth'):
    source=folder/(stem+'.obj'); target=folder/(stem+'.fbx')
    if not source.is_file() or target.exists(): raise RuntimeError('Missing source or refusing to overwrite: '+str(target))
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    bpy.ops.wm.obj_import(filepath=str(source),forward_axis='Y',up_axis='Z')
    mesh=bpy.context.selected_objects[0]
    for polygon in mesh.data.polygons: polygon.use_smooth=True
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
    print('EXPORTED',stem,len(mesh.data.vertices),len(mesh.data.polygons),flush=True)
