"""Install camera-aware water-normal candidate in the disposable v44 copy only."""
from pathlib import Path
import runpy
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable copy required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
maps=['/Game/GeneratedLocal/Maps/L_BeachPreview','/Game/GeneratedLocal/Maps/L_BeachMorning']
if not levels.load_level(maps[0]):raise RuntimeError('Cannot open trial map')
runpy.run_path(str(root/'unreal/trial_e145_facing_normals.py'))
paths=['/Game/GeneratedLocal/Materials/M_E145FacingNormals','/Game/GeneratedLocal/Materials/MI_E145FacingNormalsParent','/Game/GeneratedLocal/Materials/MI_E145FacingNormals']
for path in paths:
 obj=assets.load_asset(path)
 if not obj or not assets.save_loaded_asset(obj,False):raise RuntimeError('Cannot save '+path)
inst=assets.load_asset(paths[-1])
for level in maps:
 if not levels.load_level(level):raise RuntimeError('Cannot load '+level)
 found=[a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional']
 if len(found)!=1:raise RuntimeError('Unexpected native ocean count')
 body=found[0].get_water_body_component();body.set_water_material(inst);body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
 if not levels.save_current_level():raise RuntimeError('Cannot save '+level)
 print('FACING_NORMALS_CANDIDATE_SAVED',level)
