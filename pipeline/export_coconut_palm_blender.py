"""Prepare the CC0 coconut palm FBX for the local Unreal preview."""
import bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=root/'data/raw/freegame3d_nature_palm_kit/extracted/nature-palm-kit_tree-coconut-palm.fbx'
out=root/'data/derived/freegame3d_nature_palm_kit';out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=str(source))
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
if len(meshes)!=2:raise RuntimeError('Expected bark and foliage meshes')
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:o.select_set(True)
bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join();palm=bpy.context.object;palm.name='CoconutPalm_Approx'
if len(palm.data.materials)!=2:raise RuntimeError('Expected bark and foliage material slots')
bpy.ops.export_scene.fbx(filepath=str(out/'coconut_palm.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('PALM_EXPORT',len(palm.data.vertices),len(palm.data.polygons),[m.name for m in palm.data.materials])
