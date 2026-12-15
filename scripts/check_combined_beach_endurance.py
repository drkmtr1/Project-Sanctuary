"""Run a three-minute synthetic beach walk in the disposable combined trial."""
from pathlib import Path
import json
import sys

path=Path(__file__).with_name('check_expanded_shore_frame_walk.py')
source=path.read_text(encoding='utf-8').split("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')")[0]
dry='--dry' in sys.argv
sys.argv=[str(path),'--coast-gaps','--shared','--skip-lanikai']
exec(compile(source,str(path),'exec'),globals())
output=ROOT/('reports/local/combined-dry-endurance.json' if dry else 'reports/local/combined-beach-endurance.json')
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 start_y=12000 if dry else 0
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(19000,"+str(start_y)+",500),False,True)");time.sleep(4)
 execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._end_p=unreal.GameplayStatics.get_player_character(w,0);unreal._end_start=time.monotonic();unreal._end_frames=[]
def _end_tick(dt):
 p=unreal._end_p;q=p.get_actor_location();t=time.monotonic()-unreal._end_start
 if t<180:
  unreal._end_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()});p.add_movement_input(unreal.Vector(1 if int(t/20)%2==0 else -1,0,0),1,False)
unreal._end_handle=unreal.register_slate_post_tick_callback(_end_tick)
''')
 for elapsed in range(0,180,30):
  time.sleep(30);print('SAMPLED_SECONDS',elapsed+30,flush=True)
 execute("import json;unreal.unregister_slate_post_tick_callback(unreal._end_handle);open("+repr(str(output))+",'w').write(json.dumps(unreal._end_frames))")
 frames=json.loads(output.read_text());assert frames and abs(frames[0]['x']-19000)<200 and abs(frames[0]['y']-start_y)<200,'Invalid start'
 summary={'duration_s':frames[-1]['t'],'samples':len(frames),'ungrounded_samples':sum(not f['grounded'] for f in frames),'east_range_m':[min(f['x'] for f in frames)/100,max(f['x'] for f in frames)/100],'min_capsule_z_m':min(f['z'] for f in frames)/100,'max_tick_gap_s':max(b['t']-a['t'] for a,b in zip(frames,frames[1:])), 'limitation':'Repeated synthetic back-and-forth route, not physical input, continuous between-tick collision, audio, offline or packaged gameplay.'}
 (ROOT/('reports/local/combined-dry-endurance-summary.json' if dry else 'reports/local/combined-beach-endurance-summary.json')).write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
