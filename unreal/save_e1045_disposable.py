"""Save the audited coast and inland trial only in the backed-up test copy."""
from pathlib import Path
import json
import unreal

root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
backup=root/'.local/backups/e1045-candidate-before';maps=('L_BeachPreview','L_BeachMorning')
if not all((backup/(name+'.umap')).is_file() for name in maps):raise RuntimeError('Map backups required')
audit=json.loads((root/'data/derived/noaa_e1045_inland_coverage_trial_paired_closure/audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('paired_trial',{}).get('status')!='passed numerical guards' or audit.get('geometry_generated') is not True:raise RuntimeError('Source trial is not accepted')
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
names=('Trial_ContinuousCoarse','Trial_CoastLipsCombined','Trial_E1045PairedBed','Trial_ContinuousFloor','Trial_E1045PairedLand')
meshes={name:assets.load_asset('/Game/GeneratedLocal/NOAA/'+name) for name in names}
if not all(meshes.values()):raise RuntimeError('Required trial assets not loaded in disposable editor')
expected={'SM_Beach_5m_Cutout':'SM_Coast_5m_Cutout_Provisional','SM_Coast_1m_Provisional':'SM_SharedCoastBlendTrial','CUDEM seabed - provisional':'Trial_LanikaiRetainedBedCoast','Combined shoreline replacement':'Trial_LanikaiBedReplacementCoast'}
for level in maps:
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot load '+level)
 aa=actors.get_all_level_actors()
 for label,name in expected.items():
  matches=[a for a in aa if a.get_actor_label()==label]
  if len(matches)!=1 or name not in matches[0].static_mesh_component.get_editor_property('static_mesh').get_path_name():raise RuntimeError('Unexpected source '+label)
 if any(a.get_actor_label() in ('Continuous shoreline replacement','E1045 inland restoration') for a in aa):raise RuntimeError('Trial actor already installed')
for name,mesh in meshes.items():
 if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Cannot save '+name)
for level in maps:
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot reload '+level)
 aa=actors.get_all_level_actors()
 for label,name in [('SM_Beach_5m_Cutout','Trial_ContinuousCoarse'),('SM_Coast_1m_Provisional','Trial_CoastLipsCombined'),('CUDEM seabed - provisional','Trial_E1045PairedBed')]:
  c=next(a for a in aa if a.get_actor_label()==label).static_mesh_component;mat=c.get_material(0);c.set_static_mesh(meshes[name]);c.set_material(0,mat)
 bedmat=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional').static_mesh_component.get_material(0)
 sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
 for label,name,material in [('Continuous shoreline replacement','Trial_ContinuousFloor',bedmat),('E1045 inland restoration','Trial_E1045PairedLand',sand)]:
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label(label);c=a.static_mesh_component;c.set_static_mesh(meshes[name]);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
 if not levels.save_current_level():raise RuntimeError('Cannot save '+level)
 print('E1045_DISPOSABLE_SAVED',level)
