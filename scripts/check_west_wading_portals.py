"""Test both directions through measured west shallow-water land portals."""
from pathlib import Path
import ast
import json
import math

here=Path(__file__);h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
audit=json.loads((ROOT/'data/derived/noaa_west_wading_guard_trial/audit.json').read_text())
portals=[p for part in audit['parts'] for p in part['portal_crossings']]
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_west_wading_jump.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value.args[0]) for n in tree.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='execute' and n.value.args and isinstance(n.value.args[0],ast.Constant) and 'Temporary west inland terrain' in str(n.value.args[0].value))
execute(setup);time.sleep(5);execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
out=ROOT/'reports/local/west-wading-portals.json';rows=[]
try:
 for index,p in enumerate(portals):
  for direction in (0,1):
   start,end=p['crossing_endpoints_east_north_m'][direction],p['crossing_endpoints_east_north_m'][1-direction]
   x,y=start[0]*100,-start[1]*100;vx,vy=end[0]-start[0],-(end[1]-start[1]);length=math.hypot(vx,vy);vx/=length;vy/=length
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True)");time.sleep(3)
   execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shore_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shore_start=time.monotonic();unreal._shore_frames=[]
def _shore_tick(dt):
 p=unreal._shore_p;q=p.get_actor_location();t=time.monotonic()-unreal._shore_start
 if t<.8:
  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()});p.add_movement_input(unreal.Vector(DX,DY,0),1,False)
unreal._shore_callback=unreal.register_slate_post_tick_callback(_shore_tick)
'''.replace('DX',str(vx)).replace('DY',str(vy)));time.sleep(1.2)
   execute("import json;unreal.unregister_slate_post_tick_callback(unreal._shore_callback);open("+repr(str(out))+",'w').write(json.dumps(unreal._shore_frames))")
   frames=json.loads(out.read_text());valid=bool(frames) and abs(frames[0]['x']-x)<100 and abs(frames[0]['y']-y)<100
   progress=((frames[-1]['x']-x)*vx+(frames[-1]['y']-y)*vy)/100 if valid else None
   row={'portal':index,'direction':direction,'requires_jump_uphill':p['requires_jump_toward_higher_side'],'valid_spawn':valid,'progress_m':progress,'crossed_target':valid and progress>=length,'airborne_ticks':sum(not f['grounded'] for f in frames),'frames':len(frames)};rows.append(row);print(row,flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 out.write_text(json.dumps({'routes':rows,'limitation':'Short synthetic editor-tick checks; not physical controls, swept-capsule proof or all possible routes.'},indent=2))
