"""Retest land/water portals with the source-edge boundary present."""
from pathlib import Path
path=Path(__file__).with_name('check_west_wading_portals.py');source=path.read_text(encoding='utf-8')
play="execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')"
install='''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestSourceEdgeGuard');assert m
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west source-edge boundary');c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll');c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN,unreal.CollisionResponseType.ECR_BLOCK);c.set_editor_property('can_character_step_up_on',unreal.CanBeCharacterBase.ECB_NO);a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
'''
assert play in source
source=source.replace(play,'execute('+repr(install)+');time.sleep(5)\n'+play).replace('west-wading-portals.json','west-source-edge-portals.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
