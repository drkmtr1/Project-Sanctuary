"""Disable native water refraction in an unsaved disposable material chain."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);lib=unreal.MaterialEditingLibrary
body=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional').get_water_body_component();source=body.get_water_material();parent=source.get_editor_property('parent');base=parent.get_editor_property('parent')
paths=['/Game/GeneratedLocal/Materials/M_E145NoRefraction','/Game/GeneratedLocal/Materials/MI_E145NoRefractionParent','/Game/GeneratedLocal/Materials/MI_E145NoRefraction']
if any(assets.does_asset_exist(x) for x in paths):raise RuntimeError('Trial assets already exist')
m=assets.duplicate_asset(base.get_path_name().split('.')[0],paths[0]);mid=assets.duplicate_asset(parent.get_path_name().split('.')[0],paths[1]);inst=assets.duplicate_asset(source.get_path_name().split('.')[0],paths[2])
if not all((m,mid,inst)):raise RuntimeError('Material copy failed')
mid.set_editor_property('parent',m);inst.set_editor_property('parent',mid)
m.set_editor_property('refraction_method',unreal.RefractionMode.RM_NONE)
if m.get_editor_property('refraction_method')!=unreal.RefractionMode.RM_NONE:raise RuntimeError('Refraction readback mismatch')
errors=lib.recompile_material(m)
if errors:raise RuntimeError('Material compile errors '+str(errors))
body.set_water_material(inst);print('NO_REFRACTION_TRIAL_READY')
