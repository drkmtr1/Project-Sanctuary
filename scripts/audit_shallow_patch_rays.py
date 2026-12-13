"""Trace approximate camera rays through the morning tan patch in a disposable PIE view."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck32'))
execute("a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();old=next(x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional');new=next(x for x in a if x.get_actor_label()=='Shallow tapered trial');old.set_actor_hidden_in_game(True);old.set_actor_enable_collision(False);new.set_actor_hidden_in_game(False);new.set_actor_enable_collision(True)")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
out=ROOT/'reports/local/shallow-patch-ray-audit.json'
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(7)
 code='''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);width,height=pc.get_viewport_size();rows=[]
for u,v in [(0.70,0.44),(0.75,0.44),(0.8,0.44),(0.85,0.44),(0.75,0.46),(0.8,0.46)]:
 start,direction=pc.deproject_screen_position_to_world(width*u,height*v)
 h=unreal.SystemLibrary.line_trace_single(w,start,start+direction*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);d=h.to_dict() if h else None
 q=d['location'] if d and d['blocking_hit'] else None;rows.append({'u':u,'v':v,'x':q.x if q else None,'y':q.y if q else None,'z':q.z if q else None,'actor':d['hit_actor'].get_actor_label() if q and d['hit_actor'] else None})
open(OUT,'w').write(json.dumps({'viewport':[width,height],'samples':rows,'limitation':'Approximate screen rays; refracted water pixels and time-varying waves do not necessarily trace to the same location.'},indent=2))
'''.replace('OUT',repr(str(out)))
 execute(code);print(out.read_text())
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
