"""Test arrow-key look in isolated PIE; this does not test physical input."""
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--main',action='store_true')
parser.add_argument('--wide-pitch',action='store_true')
parser.add_argument('--project',help='Workspace-relative disposable uproject')
args=parser.parse_args()
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
if args.project:
    project=(Path(__file__).resolve().parents[1]/args.project).resolve()
    if not project.is_relative_to(Path(__file__).resolve().parents[1]/'.local'):
        raise ValueError('Project override must be in .local')
    header=header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'", 'Path('+repr(str(project))+')')
elif args.main:
    header=header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'", "ROOT / 'unreal/Sanctuary/Sanctuary.uproject'")
else:
    header=header.replace('RebuildCheck9','RebuildCheck12')
exec(header)
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
time.sleep(5)
path=ROOT/'.local/keyboard-look-state.json'
state_code="import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); c=unreal.GameplayStatics.get_player_controller(w,0); r=c.get_control_rotation(); open("+repr(str(path))+",'w').write(json.dumps({'yaw':r.yaw,'pitch':r.pitch}))"
results={}
try:
    for key in ('Right','Left','Up','Down'):
        execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); c=unreal.GameplayStatics.get_player_controller(w,0); c.set_control_rotation(unreal.Rotator(0,0,0))")
        call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':key},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':1.0}})
        execute(state_code)
        results[key]=json.loads(path.read_text())
        print(key,results[key],flush=True)
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); c=unreal.GameplayStatics.get_player_controller(w,0); c.set_control_rotation(unreal.Rotator(0,0,0))")
    angles=[0.0]
    for _ in range(5):
        call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':'Right'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':1.0}})
        execute(state_code)
        angles.append(json.loads(path.read_text())['yaw'])
    total=sum((b-a+180)%360-180 for a,b in zip(angles,angles[1:]))
    print('unwrapped rotation',total,flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
signed=lambda angle: (angle+180)%360-180
if not (signed(results['Right']['yaw'])>5 and signed(results['Left']['yaw'])< -5 and signed(results['Up']['pitch'])>5 and signed(results['Down']['pitch'])< -5):
    raise RuntimeError('Unexpected keyboard look direction or magnitude: '+str(results))
if total < 360:
    raise RuntimeError('Did not turn through a full circle: '+str(total))
if args.wide_pitch and not (signed(results['Up']['pitch'])>=88 and signed(results['Down']['pitch'])<=-88):
    raise RuntimeError('Wide pitch limits did not persist: '+str(results))
report=('reports/local/keyboard-look-'+project.stem.lower()+'-pie.json') if args.project else ('reports/local/keyboard-look-main-pie.json' if args.main else 'reports/local/keyboard-look-pie.json')
(ROOT/report).write_text(json.dumps({'results':results,'full_turn_unwrapped_degrees':total,'limitations':'Synthetic Unreal inputs in PIE; no physical keyboard or standalone check.'},indent=2)+'\n')
print('Keyboard look PIE check passed.')
