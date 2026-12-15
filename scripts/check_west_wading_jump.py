"""Exercise the disposable wading boundary with a fast jump toward it."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);aa=actors.get_all_level_actors()
bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestRetainedBed');assert m;c=bed.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(m);c.set_material(0,mat)
sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
for name,label in [('Trial_WestInlandTerrain','Temporary west inland terrain'),('Trial_WestShallowCollisionGuardTestV2','Temporary west shallow collision'),('Trial_WestWadingGuardV2','Temporary west wading boundary')]:
 m=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name);assert m
 a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label(label);c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll')
 if name=='Trial_WestInlandTerrain':c.set_material(0,sand)
 else:a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
 if name=='Trial_WestWadingGuardV2':
  c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN,unreal.CollisionResponseType.ECR_BLOCK);c.set_editor_property('can_character_step_up_on',unreal.CanBeCharacterBase.ECB_NO)
''');time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
output=ROOT/'reports/local/west-wading-jump-frames.json';routes={}
try:
 for name,dx,dy in [('straight',0,-1),('diagonal',-.3,-1)]:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(-97000,-61000,500),False,True);p.character_movement.set_editor_property('max_walk_speed',900.0)");time.sleep(4)
  execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shore_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shore_start=time.monotonic();unreal._shore_frames=[];unreal._jumped=False
def _shore_tick(dt):
 p=unreal._shore_p;q=p.get_actor_location();t=time.monotonic()-unreal._shore_start
 if t<5:
  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()})
  if t>=.9 and not unreal._jumped:p.jump();unreal._jumped=True
  p.add_movement_input(unreal.Vector(DX,DY,0),1,False)
unreal._shore_callback=unreal.register_slate_post_tick_callback(_shore_tick)
'''.replace('DX',str(dx)).replace('DY',str(dy)));time.sleep(5.5)
  execute("import json;unreal.unregister_slate_post_tick_callback(unreal._shore_callback);open("+repr(str(output))+",'w').write(json.dumps(unreal._shore_frames))")
  frames=json.loads(output.read_text());assert frames and abs(frames[0]['x']+97000)<200 and abs(frames[0]['y']+61000)<300,'Invalid spawn or reset'
  routes[name]=frames;print(name,'frames',len(frames),'last',frames[-1],flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 output.write_text(json.dumps({'routes':routes,'limitation':'Synthetic movement and jump with 900 cm/s target; not physical controls or proof between ticks.'},indent=2))
