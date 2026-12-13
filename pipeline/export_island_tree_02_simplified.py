"""Export a reduced CC0 coastal-tree LOD for a corrected upright trial."""
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1]
if Path(bpy.data.filepath).resolve()!=(root/'data/raw/polyhaven_island_tree_02/island_tree_02_1k.blend').resolve(): raise RuntimeError('Unexpected source')
out=root/'data/derived/polyhaven_island_tree_02/island_tree_02_simplified.fbx'
if out.exists(): raise FileExistsError('Refusing to overwrite tree export')
tree=bpy.data.objects.get('island_tree_02_LOD1')
if not tree or tree.type!='MESH': raise RuntimeError('Missing source LOD1')
bpy.ops.object.select_all(action='DESELECT'); tree.select_set(True); bpy.context.view_layer.objects.active=tree
modifier=tree.modifiers.new('LocalTrialSimplify','DECIMATE'); modifier.ratio=.2
bpy.ops.object.modifier_apply(modifier=modifier.name)
out.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
print('ISLAND_TREE_02_SIMPLIFIED',len(tree.data.vertices),len(tree.data.polygons),tuple(tree.dimensions))
