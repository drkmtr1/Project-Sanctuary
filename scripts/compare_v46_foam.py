"""Compare the v46 terrain-gated foam in a disposable editor, without saving."""
from pathlib import Path
import json,statistics,sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
level='L_BeachMorning' if '--morning' in sys.argv else 'L_BeachPreview'
coast='--coast' in sys.argv
variant='v46coast' if coast else 'v46'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');assert 'SM_E121_JoinedShore' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name();a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Shallow waterguided trial');assert 'SM_E121_JoinedFill' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name()")
execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_v44_shore_gate.py'))+',init_globals={"SHORE_GATE_VARIANT":'+repr(variant)+'});print("GATE_READY")');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
state=ROOT/'reports/local/v46-foam-material-state.json';pose=ROOT/'reports/local/v46-foam-pose.json';profiles=[]
views=[('spawn',14500,-3900,400,-90,-14),('owner',21600,1700,400,-90,-20),('e462',46200,13900,500,-4,-12),('east-edge',76000,15500,400,-90,-14),('lanikai',117323,39530,375,4.79,0)]
try:
 for tag,path in [('baseline','/Water/Materials/WaterSurface/Water_Material_Ocean'),('gated','/Game/GeneratedLocal/Materials/MI_GatedOceanTest')]:
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();o=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='Native ocean - provisional');b=o.get_water_body_component();m=unreal.load_asset("+repr(path)+");assert m;b.set_water_material(m);open("+repr(str(state))+",'w').write(json.dumps({'material':b.get_water_material().get_path_name()}))")
  assert path in json.loads(state.read_text())['material'];time.sleep(8)
  for view,x,y,z,yaw,pitch in views:
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(5)
   execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
   p=json.loads(pose.read_text())
   if abs(p['x']-x)>200 or abs(p['y']-y)>200 or not p['grounded']:
    print('INVALID_VIEW',view,p,flush=True);continue
   if view=='spawn':
    samples=[]
    for i in range(12):
     samples.append(call('PerfToolset.StatsToolset','GetFrameTimings',{})['result']['structuredContent']['returnValue']);time.sleep(.25)
    profiles.append({'label':tag,'gpu_median_ms':statistics.median(s['gpuMs'] for s in samples),'samples':samples})
   for i in range(4):
    r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(images)==1
    (ROOT/f'reports/local/{variant}-foam-{level}-{tag}-{view}-{i:02}.png').write_bytes(base64.b64decode(images[0]['data']));time.sleep(1)
   print('CAPTURED',level,tag,view,flush=True)
finally:
 (ROOT/f'reports/local/{variant}-foam-{level}-profile.json').write_text(json.dumps({'runs':profiles,'limitations':'Hidden editor, stationary sampled GPU timings, not packaged performance or moving FPS.'},indent=2))
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
