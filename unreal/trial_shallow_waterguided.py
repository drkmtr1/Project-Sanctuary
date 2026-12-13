"""Import existing source-based shallow extension into disposable map for diagnosis."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
p=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if p!=(root/'.local/RebuildCheck32').resolve(): raise RuntimeError('Disposable reconstruction required')
a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
old=[x for x in a.get_all_level_actors() if x.get_actor_label()=='Shallow tapered trial']
if len(old)!=1: raise RuntimeError('Expected original trial')
old[0].destroy_actor()
t=unreal.AssetImportTask(); t.filename=str(root/'data/derived/noaa_cudem_9428/shore_gap_waterguided_trial.fbx');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='SM_ShallowWaterguidedTrial';t.automated=True;t.save=False
o=unreal.FbxImportUI();o.import_materials=False;o.import_textures=False;o.static_mesh_import_data.auto_generate_collision=False;t.options=o
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset('/Game/GeneratedLocal/NOAA/SM_ShallowWaterguidedTrial');assert m
print('TRIAL_STATIC_MESH',m.get_path_name(),'BODY',m.get_editor_property('body_setup'))
b=m.get_editor_property('body_setup');b.set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
actor=a.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));actor.set_actor_label('Shallow waterguided trial');comp=actor.static_mesh_component;comp.set_static_mesh(m);comp.set_material(0,assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx'));comp.set_collision_profile_name('BlockAll');comp.set_cast_shadow(False)
print('SHALLOW_EXTENSION_TRIAL_CREATED',comp.get_collision_profile_name())

gap=[x for x in a.get_all_level_actors() if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional'];assert len(gap)==1;gap[0].set_actor_hidden_in_game(True);gap[0].set_actor_enable_collision(False);comp.set_editor_property('can_ever_affect_navigation',False)
