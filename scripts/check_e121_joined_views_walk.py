"""Inspect the unsaved joined terrain and sample two synthetic walk routes."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for label,path in [('SM_Shore_1m_Provisional','/Game/GeneratedLocal/NOAA/SM_E121_JoinedShoreTrial'),('Shallow waterguided trial','/Game/GeneratedLocal/NOAA/SM_E121_JoinedFillTrial')]:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);m=assets.load_asset(path)
 if not m:raise RuntimeError('Unsaved trial mesh missing')
 a.static_mesh_component.set_static_mesh(m)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
""");time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
rows={};state=ROOT/'reports/local/e121-walk-state.json'
try:
 for tag,x,y,yaw,pitch in [('shore',13400,-3500,-90,-10),('west-end',10000,-8300,-90,-10),('east-end',17400,-2500,-90,-10)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(5)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/e121-trial-wide-{tag}.png').write_bytes(base64.b64decode(ims[0]['data']))
 for tag,x,y,dx,dy in [('along',12100,-7300,.74,.67),('across',13400,-5900,0,-1)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True)");time.sleep(4)
  execute("import unreal,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._e121_p=unreal.GameplayStatics.get_player_character(w,0);unreal._e121_start=time.monotonic();exec(\"def _e121_tick(dt):\\n if time.monotonic()-unreal._e121_start<8: unreal._e121_p.add_movement_input(unreal.Vector("+str(dx)+","+str(dy)+",0),1,False)\");unreal._e121_handle=unreal.register_slate_post_tick_callback(_e121_tick)")
  samples=[]
  try:
   for i in range(8):
    time.sleep(1);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(state.read_text()))
  finally:execute('unreal.unregister_slate_post_tick_callback(unreal._e121_handle)')
  rows[tag]=samples;print('WALK',tag,'grounded',sum(q['grounded'] for q in samples),'/',len(samples),flush=True)
  if len(samples)!=8 or not all(q['grounded'] for q in samples):raise RuntimeError('Walk did not remain grounded in sampled frames: '+tag)
  if ((samples[-1]['x']-samples[0]['x'])**2+(samples[-1]['y']-samples[0]['y'])**2)**.5<500:raise RuntimeError('Walk did not advance: '+tag)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 (ROOT/'reports/local/e121-joined-walk.json').write_text(json.dumps({'routes':rows,'limitation':'Sampled synthetic movement on two routes; not continuous contact or physical keyboard.'},indent=2))
