"""Inspect a grounded E760 shoreline view found while testing mask coverage."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
out=ROOT/'reports/local/e760-ground-rays.json'
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='Native ocean - provisional');a.get_water_body_component().set_water_material(unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'));p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(76000,15500,500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(6)
 execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();c=unreal.GameplayStatics.get_player_camera_manager(w,0).get_camera_location();width,height=pc.get_viewport_size();rows=[]
for u in (.1,.3,.5,.7,.9):
 for v in (.35,.45,.55,.65,.75):
  start,d=pc.deproject_screen_position_to_world(width*u,height*v);hit=unreal.SystemLibrary.line_trace_single(w,start,start+d*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);h=hit.to_dict() if hit else None;pt=h['location'] if h and h['blocking_hit'] else None;a=h['hit_actor'] if pt else None
  rows.append({'u':u,'v':v,'position_cm':[pt.x,pt.y,pt.z] if pt else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'player_cm':[q.x,q.y,q.z],'camera_cm':[c.x,c.y,c.z],'grounded':p.character_movement.is_moving_on_ground(),'rays':rows,'limitation':'Water is noncolliding and refracts; rays are approximate and omit noncolliding meshes.'},indent=2))
'''.replace('OUT',repr(str(out))))
 data=json.loads(out.read_text());print('POSE',data['player_cm'],data['camera_cm'],'grounded',data['grounded'],flush=True)
 for tag,cmd in [('baseline',None),('no-water','r.Water.SingleLayer 0')]:
  if cmd:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,"+repr(cmd)+")");time.sleep(5)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/e760-ground-{tag}.png').write_bytes(base64.b64decode(images[0]['data']))
finally:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.SingleLayer 1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
