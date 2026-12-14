"""Exercise low-steepness waves at several coast views in disposable PIE."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
state=ROOT/'reports/local/steepness-coast-wave-state.json'
levels=('L_BeachPreview','L_BeachMorning')
views=[('e216',21600,1700,400,-90,-20),('e145',14500,-3900,400,-90,-14),('e462',46200,13900,500,-4,-12),('lanikai',117323,39530,375,4.79,0)]
all_rows={}
for level in levels:
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
 execute("""import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional')
old=a.get_editor_property('water_waves');oldwaves=old.get_editor_property('gerstner_waves')
def vals(waves):
 return [{'amplitude':q.get_editor_property('amplitude'),'wavelength':q.get_editor_property('wave_length'),'steepness':q.get_editor_property('steepness'),'direction':[q.get_editor_property('direction').x,q.get_editor_property('direction').y]} for q in waves]
before=vals(oldwaves)
w=unreal.GerstnerWaterWaves(outer=a);g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w)
for key,value in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.),('small_wave_steepness',0.05),('large_wave_steepness',0.05)]:g.set_editor_property(key,value)
w.set_editor_property('gerstner_wave_generator',g);a.set_water_waves(w);a.get_water_body_component().set_water_material(unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'));a.get_water_body_component().call_method('FillWaterZoneWithOcean');a.get_water_body_component().call_method('FillWaterZoneWithOcean')
open(STATE,'w').write(json.dumps({'before':before,'after':vals(w.get_editor_property('gerstner_waves'))}))
""".replace('STATE',repr(str(state))))
 rows=json.loads(state.read_text());assert len(rows['before'])==len(rows['after'])==4
 for before,after in zip(rows['before'],rows['after']):
  assert all(abs(before[k]-after[k])<1e-4 for k in ('amplitude','wavelength'))
  assert all(abs(a-b)<1e-4 for a,b in zip(before['direction'],after['direction']))
  assert abs(after['steepness']-.05)<1e-5
 all_rows[level]=rows
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  for tag,x,y,z,yaw,pitch in views:
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(5)
   for phase in (0,6,12,20,26):
    execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}',pc)");time.sleep(.5)
    r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
    (ROOT/f'reports/local/steepness-coast-{level}-{tag}-{phase:02}.png').write_bytes(base64.b64decode(ims[0]['data']))
   print('CAPTURED',level,tag,flush=True)
 finally:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
(ROOT/'reports/local/steepness-coast-wave-comparison.json').write_text(json.dumps(all_rows,indent=2))
