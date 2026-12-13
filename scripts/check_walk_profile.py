"""Verify the isolated profiling character moves without synthetic input."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'","ROOT / '.local/WalkProfileV28/Sanctuary.uproject'"))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
state=ROOT/'.local/walkprofile-v28-pie-state.json'
def sample():
    execute("import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; q=p.get_actor_location(); open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
    return json.loads(state.read_text())
try:
    time.sleep(3); first=sample(); time.sleep(5); second=sample()
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
distance=((second['x']-first['x'])**2+(second['y']-first['y'])**2)**.5
if distance<500 or not first['grounded'] or not second['grounded']: raise RuntimeError('Auto-walk did not move grounded: '+str((first,second)))
out=ROOT/'reports/local/walkprofile-v28-pie.json'; out.write_text(json.dumps({'first':first,'second':second,'distance_cm':distance,'limitations':'Two PIE samples do not establish continuous grounding or standalone movement.'},indent=2)+'\n')
print('Isolated auto-walk passed, moved',round(distance),'cm')
