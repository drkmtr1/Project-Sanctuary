"""Compare the deep lip using separate play sessions and pre-play assignment."""
from pathlib import Path
import ast
import json

here=Path(__file__)
h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_continuous_shore_walk.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='setup' for t in n.targets));exec(setup)
for tag in ('baseline','trial'):
 if tag=='trial':
  execute("aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();a=next(a for a in aa if a.get_actor_label()=='SM_Coast_1m_Provisional');mesh=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset('/Game/GeneratedLocal/NOAA/Trial_E760InlandLipDeep');assert mesh;c=a.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(mesh);c.set_material(0,mat)");time.sleep(5)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(76000,15500,500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
  pose=ROOT/'reports/local/e760-lip-fresh-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();aa=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor);a=next(a for a in aa if a.get_actor_label()=='SM_Coast_1m_Provisional');open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground(),'mesh':a.static_mesh_component.get_editor_property('static_mesh').get_name()}))")
  p=json.loads(pose.read_text());expected='Trial_E760InlandLipDeep' if tag=='trial' else 'Trial_ContinuousFine';assert p['mesh']==expected and p['grounded'] and abs(p['x']-76000)<200 and abs(p['y']-15500)<200,f'Invalid pose or mesh {p}'
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/e760-lip-fresh-{tag}.png').write_bytes(base64.b64decode(images[0]['data']));print(tag,p,flush=True)
 finally:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
  time.sleep(3)
