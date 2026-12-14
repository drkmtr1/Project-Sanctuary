"""Compare saved baseline and unsaved joined trial in day and morning PIE."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
for level in ('L_BeachPreview','L_BeachMorning'):
 for tag in ('baseline','trial'):
  execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
  if tag=='baseline':
   execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');assert 'SM_Shore_1m_Provisional' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name();a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Shallow waterguided trial');assert 'SM_ShallowWaterguidedTrial' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name()")
  if tag=='trial':
   execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for label,path in [('SM_Shore_1m_Provisional','/Game/GeneratedLocal/NOAA/SM_E121_JoinedShoreTrial'),('Shallow waterguided trial','/Game/GeneratedLocal/NOAA/SM_E121_JoinedFillTrial')]:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);m=assets.load_asset(path)
 if not m:raise RuntimeError('Unsaved trial mesh missing')
 a.static_mesh_component.set_static_mesh(m)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
""");time.sleep(5)
  execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(8)
  try:
   for view,x,y,yaw,pitch in [('e134',13400,-5900,-104,-5),('e121',12100,-7300,17,-25),('shore',13400,-3500,-90,-10)]:
    execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0));pc=unreal.GameplayStatics.get_player_controller(w,0);unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(5)
    r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(ims)==1
    (ROOT/f'reports/local/e121-paired-{level}-{tag}-{view}.png').write_bytes(base64.b64decode(ims[0]['data']))
   print('CAPTURED',level,tag,flush=True)
  finally:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
