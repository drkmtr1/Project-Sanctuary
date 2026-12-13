"""Export the CC0 picnic table for a local Unreal visual trial."""
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
if Path(bpy.data.filepath).resolve() != (root / 'data/raw/polyhaven_wooden_picnic_table/wooden_picnic_table_1k.blend').resolve():
    raise RuntimeError('Unexpected source')
out = root / 'data/derived/polyhaven_wooden_picnic_table/picnic_table.fbx'
if out.exists():
    raise FileExistsError('Refusing to overwrite trial export')
obj = bpy.data.objects.get('wooden_picnic_table')
if not obj or obj.type != 'MESH':
    raise RuntimeError('Missing source table')
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'MESH'}, axis_forward='-Y', axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
print('PICNIC_TABLE_EXPORTED', len(obj.data.polygons), tuple(obj.dimensions))
