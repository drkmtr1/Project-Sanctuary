"""Create an unsaved native ocean material-instance appearance trial."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):raise RuntimeError('Use disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); lib=unreal.MaterialEditingLibrary
target='/Game/GeneratedLocal/Water/MI_NativeOcean_AppearanceTrial'
if assets.does_asset_exist(target):raise RuntimeError('Refusing to overwrite trial material')
original='/Water/Materials/WaterSurface/Water_Material_Ocean'
material=assets.duplicate_asset(original,target)
if not material:raise RuntimeError('Cannot duplicate stock ocean instance')
for name,value in [('Water Roughness',.05),('Default Distant Normal Strength',.45),('Default Distant Normal StrengthB',.35)]:
    if not lib.set_material_instance_scalar_parameter_value(material,name,value):raise RuntimeError('Cannot set '+name)
lib.update_material_instance(material)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); ocean=[a for a in actors if a.get_actor_label()=='Disposable native ocean']
if len(ocean)!=1:raise RuntimeError('Expected disposable ocean')
ocean[0].get_water_body_component().set_water_material(material)
print('NATIVE_OCEAN_APPEARANCE_TRIAL_READY; unsaved')
