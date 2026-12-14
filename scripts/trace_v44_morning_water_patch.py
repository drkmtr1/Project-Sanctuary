"""Trace a pre-existing dark water patch from the v44 morning shore view."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
out=ROOT/'reports/local/v44-morning-dark-patch-rays.json'
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(6)
 execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);p=unreal.GameplayStatics.get_player_character(w,0);width,height=pc.get_viewport_size();rows=[]
for u in (.46,.48,.50,.52,.54):
 for v in (.395,.405,.415,.425,.435):
  start,d=pc.deproject_screen_position_to_world(width*u,height*v);hit=unreal.SystemLibrary.line_trace_single(w,start,start+d*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);h=hit.to_dict() if hit else None;q=h['location'] if h and h['blocking_hit'] else None;a=h['hit_actor'] if q else None
  rows.append({'u':u,'v':v,'position_cm':[q.x,q.y,q.z] if q else None,'actor':a.get_actor_label() if a else None})
q=p.get_actor_location();open(OUT,'w').write(json.dumps({'viewpoint_cm':[q.x,q.y,q.z],'grounded':p.character_movement.is_moving_on_ground(),'viewport':[width,height],'rays':rows,'limitation':'Visible water is noncolliding, refractive and time varying; rays are approximate, not direct pixel attribution.'},indent=2))
'''.replace('OUT',repr(str(out))))
 print(out.read_text())
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
