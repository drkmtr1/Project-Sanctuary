"""Read the disposable candidate pawn's actual jump and capsule settings."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
out=ROOT/'reports/local/candidate-wading-physics.json'
try:
 execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);m=p.character_movement;c=p.capsule_component
water=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean) if a.get_actor_label()=='Native ocean - provisional');waves=water.get_editor_property('water_waves').get_editor_property('gerstner_waves')
data={'jump_z_velocity_cm_s':m.get_editor_property('jump_z_velocity'),'gravity_z_cm_s2':m.get_gravity_z(),'jump_max_hold_time_s':p.get_editor_property('jump_max_hold_time'),'jump_max_count':p.get_editor_property('jump_max_count'),'capsule_radius_cm':c.get_scaled_capsule_radius(),'capsule_half_height_cm':c.get_scaled_capsule_half_height(),'max_step_height_cm':m.get_editor_property('max_step_height'),'walkable_floor_angle_deg':m.get_walkable_floor_angle(),'max_walk_speed_cm_s':m.get_editor_property('max_walk_speed'),'wave_amplitudes_cm':[wave.get_editor_property('amplitude') for wave in waves]}
open(OUT,'w').write(json.dumps(data,indent=2))
'''.replace('OUT',repr(str(out))))
 print(out.read_text())
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
