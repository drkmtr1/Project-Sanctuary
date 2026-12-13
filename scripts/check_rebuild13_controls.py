"""Check movement, L, R and Q in the fresh disposable reconstruction."""
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--main',action='store_true')
parser.add_argument('--report',help='Optional output report path relative to the repository')
args=parser.parse_args()
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
header=header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'", "ROOT / 'unreal/Sanctuary/Sanctuary.uproject'") if args.main else header.replace('RebuildCheck9','RebuildCheck13')
exec(header)
state=ROOT/'.local/rebuild13-controls-state.json'
code="import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; q=p.get_actor_location(); open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))"
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
time.sleep(5)
rows={}
try:
    execute(code); rows['start']=json.loads(state.read_text())
    for key in ('W','L','R'):
        try:
            call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':key},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':1 if key=='W' else .15}})
        except RuntimeError as error:
            if key!='R' or 'target world was destroyed' not in str(error): raise
        time.sleep(2)
        execute(code); rows[key]=json.loads(state.read_text())
    try:
        call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':'Q'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':.15}})
    except RuntimeError as error:
        if not any(message in str(error) for message in ('target world was destroyed','local player is shutting down')): raise
    time.sleep(2)
    execute('assert not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(), "Q did not close PIE"')
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
import math
assert all(row['grounded'] for row in rows.values()),rows
assert math.hypot(rows['W']['x']-rows['start']['x'],rows['W']['y']-rows['start']['y'])>100,rows
assert rows['L']['x']>100000 and 10000<rows['R']['x']<30000,rows
out=ROOT/(args.report or ('reports/local/park-lawn-main-controls.json' if args.main else 'reports/local/rebuild13-controls.json'))
out.write_text(json.dumps({'samples':rows,'limitations':'Synthetic inputs and sampled grounded states in PIE; not standalone or physical input.'},indent=2)+'\n')
print('Movement, L, R and Q passed:',rows)
