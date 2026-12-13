"""Isolate the stock native ocean front-foam bias in a disposable project."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
state=ROOT/'reports/local/front-foam-parameters.json'
execute('''import unreal,json
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);lib=unreal.MaterialEditingLibrary;actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
a=next(x for x in actors.get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');body=a.get_water_body_component();source=body.get_water_material();path='/Game/GeneratedLocal/Materials/MI_FrontFoamDiagnostic'
if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite trial')
m=assets.duplicate_asset(source.get_path_name().split('.')[0],path)
if not m:raise RuntimeError('Cannot duplicate water material')
body.set_water_material(m);unreal._front_foam_m=m
open(OUT,'w').write(json.dumps({str(n):lib.get_material_instance_scalar_parameter_value(m,n) for n in ('Front Height Bias','Height Bias','Front Foam Scale','Foam Boost','Foam Opacity')}))
'''.replace('OUT',repr(str(state))))
values=json.loads(state.read_text());print('PARAMETERS',values,flush=True);base=values['Front Height Bias']
for tag,value in [('baseline',base),('plus',base+0.5),('minus',base-0.5)]:
 execute("assert unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(unreal._front_foam_m,'Front Height Bias',"+str(value)+");unreal.MaterialEditingLibrary.update_material_instance(unreal._front_foam_m)")
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(6)
  for i in range(3):
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/front-foam-{tag}-{i:02}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(1)
  print('CAPTURED',tag,value,flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
