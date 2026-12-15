"""Inspect the west candidate with hidden collision and wading boundary."""
from pathlib import Path
path=Path(__file__).with_name('capture_west_source_edge.py');source=path.read_text(encoding='utf-8')
play="execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')"
install='''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for name,label in [('Trial_WestShallowCollisionGuardTestV2','Temporary west shallow collision'),('Trial_WestWadingGuardV2','Temporary west wading boundary')]:
 m=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name);assert m
 a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label(label);c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll');a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
 if name=='Trial_WestWadingGuardV2':
  c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN,unreal.CollisionResponseType.ECR_BLOCK);c.set_editor_property('can_character_step_up_on',unreal.CanBeCharacterBase.ECB_NO)
'''
assert play in source
source=source.replace(play,'execute('+repr(install)+');time.sleep(5)\n'+play).replace("[('north',-99000,-59000,-90),('northwest',-104000,-69000,-90),('along',-97000,-61000,180)]","[('north',-99000,-59000,-90),('northwest',-104000,-69000,-90)]").replace('west-source-edge-','west-guard-visibility-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
