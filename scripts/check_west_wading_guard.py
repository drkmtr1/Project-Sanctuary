"""Test the audited hidden wading boundary with the west collision trial."""
from pathlib import Path
import json

root=Path(__file__).resolve().parents[1];folder=root/'data/derived/noaa_west_wading_guard_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('collision_only') is not True or audit.get('temporary_invisible_wading_boundary') is not True or audit.get('geometry_generated') is not True:raise RuntimeError('Wading boundary failed its numerical guards')
path=Path(__file__).with_name('check_west_shallow_collision.py');source=path.read_text(encoding='utf-8')
source=source.replace('Trial_WestShallowCollision','Trial_WestShallowCollisionGuardTestV2').replace('west-shallow-collision-frame-walk.json','west-wading-guard-frame-walk.json')
old='a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)'
guard='''
path='/Game/GeneratedLocal/NOAA/Trial_WestWadingGuardV2'
if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite wading boundary')
t=unreal.AssetImportTask();t.filename=GUARD_FILE;t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_WestWadingGuardV2';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
if not m:raise RuntimeError('Cannot import wading boundary')
m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west wading boundary');c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll');c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN,unreal.CollisionResponseType.ECR_BLOCK);c.set_editor_property('can_character_step_up_on',unreal.CanBeCharacterBase.ECB_NO);a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
'''.replace('GUARD_FILE',repr((folder/'west_wading_guard.fbx').as_posix()))
assert old in source
source=source.replace(old,old+'\n'+guard)
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
