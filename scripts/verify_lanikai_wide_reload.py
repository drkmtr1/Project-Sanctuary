"""Verify both saved disposable maps and capture fresh PIE shoreline views."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck35'))
out=ROOT/'reports/local/lanikai-wide-reload.json';rows={}
for name in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+name+"')")
 time.sleep(6)
 code='''
import json,unreal
a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
floor=[x for x in a if x.get_actor_label()=='Lanikai shallow floor trial'];assert len(floor)==1
f=floor[0].static_mesh_component
assert f.get_collision_profile_name()=='BlockAll'
land=[x for x in a if x.get_actor_label() in ('SM_Lanikai_1m_Provisional','SM_Lanikai_Corner_Provisional')];assert len(land)==2
open(OUT,'w').write(json.dumps({'floor':f.get_editor_property('static_mesh').get_path_name(),'collision':str(f.get_collision_profile_name()),'land':[x.static_mesh_component.get_editor_property('static_mesh').get_path_name() for x in land]}))
'''.replace('OUT',repr(str(out)))
 execute(code);rows[name]=json.loads(out.read_text())
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(119500,39100,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-24,yaw=8,roll=0))")
  time.sleep(6)
  result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{name}.{name}'},'maxResolution':1920})
  images=[v for v in result.get('result',{}).get('content',[]) if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected viewport image')
  (ROOT/f'reports/local/lanikai-wide-reload-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
out.write_text(json.dumps({'maps':rows,'limitation':'Disposable map reload and one PIE view per map, no fresh reconstruction or full-coast validation.'},indent=2))
print('Verified both trial maps')
