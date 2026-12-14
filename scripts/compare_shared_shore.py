"""Compare current and shared-shore terrain in disposable PIE."""
from pathlib import Path
import json,sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
level='L_BeachMorning' if '--morning' in sys.argv else 'L_BeachPreview';state=ROOT/'reports/local/shared-shore-pose.json';all_groups='--all-groups' in sys.argv;prefix='shared-all' if all_groups else 'shared-shore'
views=[('owner176',17600,-1900,400,19,-25),('e134',13400,-5900,400,-104,-5),('e121',12100,-7300,400,17,-25),('e250',25000,3110,400,-90,-15),('e300',30000,5610,400,-90,-15),('e350',35000,7410,400,-90,-15)]
if all_groups:views += [('coast',55000,13900,500,-4,-12),('lanikai',117323,39530,375,4.79,0)]
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');assert 'SM_E121_JoinedShore' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name();a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Shallow waterguided trial');assert 'SM_E121_JoinedFill' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name();o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().set_water_material(unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'))")
for tag in ('baseline','trial'):
 if tag=='trial':
  if '--reuse' in sys.argv:
   execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial'),('Shallow waterguided trial','SM_SharedFillBlendTrial')]
if ALL:items += [('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial'),('SM_E462_FarVisible','SM_SharedToeBlendTrial'),('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial')]
for label,name in items:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);m=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not m:raise RuntimeError('Missing unsaved trial mesh '+name)
 a.static_mesh_component.set_static_mesh(m)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
""".replace('ALL',str(all_groups)))
  else:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_shared_shore_blend.py'))+',init_globals={"SHARED_GROUPS":'+repr(('beach','coast','lanikai') if all_groups else ('beach',))+'});print("SHARED_TRIAL_READY")')
  time.sleep(5)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
 try:
  for view,x,y,z,yaw,pitch in views:
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(5)
   execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");pose=json.loads(state.read_text())
   if abs(pose['x']-x)>200 or abs(pose['y']-y)>200 or not pose['grounded']:print('INVALID_VIEW',view,pose,flush=True);continue
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/{prefix}-{level}-{tag}-{view}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,view,flush=True)
 finally:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
