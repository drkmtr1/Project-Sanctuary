"""Test Epic's built-in ocean-foam height bias on a disposable material copy."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/RebuildCheck35').resolve():raise RuntimeError('Disposable project required')
a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);lib=unreal.MaterialEditingLibrary
x=[v for v in a.get_all_level_actors() if v.get_actor_label()=='Native ocean - provisional'];assert len(x)==1
body=x[0].get_water_body_component();source=body.get_water_material();dst='/Game/GeneratedLocal/Materials/MI_NativeShoreLapTrial'
if assets.does_asset_exist(dst):raise RuntimeError('Trial exists')
m=assets.duplicate_asset(source.get_path_name().split('.')[0],dst);assert m
if not lib.set_material_instance_scalar_parameter_value(m,'Height Bias',.5):raise RuntimeError('Foam bias not found')
assert lib.set_material_instance_static_switch_parameter_value(m,'Enable Water VS Mapping',False)
lib.update_material_instance(m);body.set_water_material(m)
print('NATIVE_FOAM_BIAS_TRIAL',lib.get_material_instance_scalar_parameter_value(m,'Height Bias'))
