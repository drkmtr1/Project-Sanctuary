"""Reproduce and trace the owner's E462/N-139 shoreline view in disposable PIE."""
from pathlib import Path
import sys
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
project_dir='main' if '--main' in sys.argv else 'ProductionCheckE462' if '--production-copy' in sys.argv else 'RebuildCheck36'
if project_dir=='main' and ('--trial' in sys.argv or '--save-trial' in sys.argv):raise RuntimeError('Main-project diagnostic must be read-only')
if project_dir=='main':header=header.replace('.local/RebuildCheck9/RebuildCheck9.uproject','unreal/Sanctuary/Sanctuary.uproject')
elif project_dir=='ProductionCheckE462':header=header.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject')
else:header=header.replace('RebuildCheck9','RebuildCheck36')
exec(header)
save_trial='--save-trial' in sys.argv;saved='--saved-trial' in sys.argv
if save_trial and saved:raise RuntimeError('Choose save or saved trial')
morning='--morning' in sys.argv;morning_floor='--morning-floor' in sys.argv;joined='--joined-shore' in sys.argv
if joined and not ('--gentle' in sys.argv and '--matched-toe' in sys.argv):raise RuntimeError('--joined-shore requires matched candidate')
if morning_floor and not (morning and '--gentle' in sys.argv):raise RuntimeError('--morning-floor requires --morning --gentle')
if morning and (save_trial or saved):raise RuntimeError('--morning uses an unsaved trial')
level='L_E462_Trial3' if save_trial or saved else 'L_BeachMorning' if morning else 'L_BeachPreview';trial='--trial' in sys.argv;walk='--walk' in sys.argv;gentle='--gentle' in sys.argv;longwalk='--longwalk' in sys.argv;shelf='--shelf' in sys.argv;far='--far-toe' in sys.argv;matched='--matched-toe' in sys.argv;farwalk='--far-walk' in sys.argv
offset=300 if '--south-offset-3m' in sys.argv else -300 if '--north-offset-3m' in sys.argv else 0
if offset and not walk:raise RuntimeError('Route offset requires --walk')
if longwalk and not walk:raise RuntimeError('--longwalk requires --walk')
if gentle and not trial:raise RuntimeError('--gentle requires --trial')
if shelf and not gentle:raise RuntimeError('--shelf requires --gentle --trial')
if far and not shelf:raise RuntimeError('--far-toe requires --shelf')
if matched and (not shelf or far):raise RuntimeError('--matched-toe requires --shelf and excludes --far-toe')
if farwalk and not ((matched or saved or project_dir in ('ProductionCheckE462','main')) and longwalk):raise RuntimeError('--far-walk requires matched or saved trial and --longwalk --walk')
if save_trial and not matched:raise RuntimeError('--save-trial requires matched candidate')
if saved and trial:raise RuntimeError('--saved-trial loads existing map without imports')
suffix=('-main' if project_dir=='main' else '')+('-joined' if joined else '')+('-production' if project_dir=='ProductionCheckE462' else '')+('-lowered' if morning_floor else '')+('-morning' if morning else '')+('-saved' if saved else '-save' if save_trial else '')+('-farwalk' if farwalk else '-matched' if matched else '-far' if far else '')+('-south3m' if offset>0 else '-north3m' if offset<0 else '')+('-shelf' if shelf else '')+('-gentle' if gentle else '-trial' if trial else '')+('-longwalk' if longwalk else '-walk' if walk else '');out=ROOT/f'reports/local/shore-e462{suffix}-rays.json';rows=[]
if save_trial:
 execute("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);target='/Game/GeneratedLocal/Maps/L_E462_Trial3';assert not assets.does_asset_exist(target);dup=assets.duplicate_asset('/Game/GeneratedLocal/Maps/L_BeachPreview',target);assert dup;assert assets.save_loaded_asset(dup,False)");time.sleep(20)
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
if trial:
 code='''
import unreal
from pathlib import Path
root=Path(ROOT);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_E462Floor'
if assets.does_asset_exist(path):raise RuntimeError('Trial asset already exists; refusing overwrite')
t=unreal.AssetImportTask();t.filename=str(root/'data/derived/noaa_10335_e462_floor_experiment/e462_floor.fbx');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_E462Floor';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path)
if not mesh:raise RuntimeError('Trial floor import failed')
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Trial E462 floor');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx'));c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
o=next(x for x in actors.get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');body=o.get_water_body_component();body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
'''.replace('ROOT',repr(str(ROOT)))
 if gentle:code=code.replace('noaa_10335_e462_floor_experiment','noaa_10335_e462_floor_gentle_experiment').replace('Trial_E462Floor','Trial_E462FloorGentle')
 if walk:code=code.replace('Trial_E462Floor','Trial_E462FloorLong' if longwalk else 'Trial_E462FloorMove')
 if morning:code=code.replace('Trial_E462Floor','Trial_E462FloorMorning')
 basecode=code
 if morning_floor:code=code.replace('noaa_10335_e462_floor_gentle_experiment','noaa_10335_e462_morning_floor_experiment')
 if joined:code=code.replace('noaa_10335_e462_floor_gentle_experiment','noaa_10335_e462_joined_shore_trial')
 execute(code);time.sleep(5)
 code=basecode
 if shelf:
  shelfcode=code.replace('noaa_10335_e462_floor_gentle_experiment/e462_floor.fbx','noaa_10335_e462_route_shelf_experiment/e462_route_shelf.fbx').replace('Trial_E462Floor','Trial_E462Shelf').replace('Trial E462 floor','Trial E462 shelf')
  execute(shelfcode);time.sleep(5)
 if far:
  farcode=code.replace('noaa_10335_e462_floor_gentle_experiment/e462_floor.fbx','noaa_10335_e462_far_toe_experiment/e462_far_toe.fbx').replace('Trial_E462Floor','Trial_E462FarToe').replace('Trial E462 floor','Trial E462 far toe')
  execute(farcode);time.sleep(5)
 if matched:
  for part in ('visible','collision'):
   matchedcode=code.replace('noaa_10335_e462_floor_gentle_experiment/e462_floor.fbx','noaa_10335_e462_far_toe_matched_experiment/e462_far_toe_'+part+'.fbx').replace('Trial_E462Floor','Trial_E462Matched'+part).replace('Trial E462 floor','Trial E462 matched '+part)
   if part=='collision':matchedcode += '\nc.set_visibility(False)\n'
   execute(matchedcode);time.sleep(5)
 if joined:
  replacecode="""
import unreal
from pathlib import Path
root=Path(ROOT);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for name,label,source in [('Trial_JoinedInset','SM_Coast_1m_Provisional','coast_1m_inset.fbx'),('Trial_JoinedConnector','SM_Coast_Connector_Provisional','coast_1m_5m_connector.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Trial replacement already exists')
 found=[a for a in actors.get_all_level_actors() if a.get_actor_label()==label]
 if len(found)!=1:raise RuntimeError('Unexpected actor count for '+label+': '+str(len(found)))
 c=found[0].static_mesh_component;material=c.get_material(0);task=unreal.AssetImportTask();task.filename=str(root/'data/derived/noaa_10335_e462_joined_shore_trial'/source);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=assets.load_asset(path)
 if not mesh:raise RuntimeError('Replacement import failed')
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE);c.set_static_mesh(mesh);c.set_material(0,material)
""".replace('ROOT',repr(str(ROOT)))
  execute(replacecode);time.sleep(5)
if save_trial:
 execute("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);trialactors=[a for a in actors.get_all_level_actors() if a.get_actor_label().startswith('Trial E462')];assert len(trialactors)==4, len(trialactors);assert all(assets.save_loaded_asset(a.static_mesh_component.get_editor_property('static_mesh'),False) for a in trialactors);assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for pitch in (-12,-20):
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(46200,13900,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw=-4,roll=0))");time.sleep(6)
  code='''
import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();width,height=pc.get_viewport_size();r=[]
for u,v in ((.50,.72),(.60,.68),(.70,.60),(.75,.51),(.80,.45),(.85,.42),(.90,.38),(.55,.324),(.58,.325),(.60,.326),(.62,.327),(.64,.328),(.66,.329)):
 start,direction=pc.deproject_screen_position_to_world(width*u,height*v);h=unreal.SystemLibrary.line_trace_single(w,start,start+direction*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);d=h.to_dict() if h else None;pt=d['location'] if d and d['blocking_hit'] else None;a=d['hit_actor'] if pt else None
 r.append({'u':u,'v':v,'position_cm':[pt.x,pt.y,pt.z] if pt else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'position_cm':[q.x,q.y,q.z],'grounded':p.character_movement.is_moving_on_ground(),'viewport':[width,height],'samples':r,'limitation':'Approximate rays; water is noncolliding, refracts, and changes with time.'}))
'''.replace('OUT',repr(str(out)))
  execute(code);state=json.loads(out.read_text());state['pitch_degrees']=pitch;rows.append(state)
  if abs(state['position_cm'][0]-46200)>100 or abs(state['position_cm'][1]-13900)>100 or not state['grounded']:raise RuntimeError('Player position not grounded as expected: '+str(state))
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/shore-e462{suffix}-pitch{pitch}.png').write_bytes(base64.b64decode(images[0]['data']))
  print('Captured',pitch,state['position_cm'],flush=True)
  if pitch == -12 and '--sequence' in sys.argv:
   for frame in range(12):
    time.sleep(1);shot=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});frames=[v for v in shot['result']['content'] if v.get('type')=='image'];assert len(frames)==1
    (ROOT/f'reports/local/shore-e462{suffix}-sequence-{frame:02}.png').write_bytes(base64.b64decode(frames[0]['data']))
 if '--raised-view' in sys.argv or gentle:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(50000,13700,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-18,yaw=-45,roll=0))");time.sleep(5)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/shore-e462{suffix}-raised-area.png').write_bytes(base64.b64decode(images[0]['data']))
 if walk:
  state_file=ROOT/'reports/local/shore-e462-walk-state.json';samples=[]
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector("+str(55000 if farwalk else 46200)+","+str(13300 if farwalk else 13900+offset)+",500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=-4,roll=0))");time.sleep(3)
  duration=12 if longwalk else 8
  execute("import unreal,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._e462_player=unreal.GameplayStatics.get_player_character(w,0);unreal._e462_start=time.monotonic();unreal._e462_duration="+str(duration)+";exec(\"def _e462_tick(dt):\\n if time.monotonic()-unreal._e462_start<unreal._e462_duration: unreal._e462_player.add_movement_input(unreal.Vector(0.997564,-0.069756,0),1.0,False)\");unreal._e462_handle=unreal.register_slate_post_tick_callback(_e462_tick)")
  sample_start=time.monotonic()
  for i in range(duration):
   time.sleep(1);execute("import json,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();v=p.get_velocity();elapsed=time.monotonic()-unreal._e462_start;open("+repr(str(state_file))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground(),'velocity_cm_s':[v.x,v.y,v.z],'input_active':elapsed<unreal._e462_duration,'input_elapsed_seconds':round(elapsed,2)}))");sample=json.loads(state_file.read_text());sample['elapsed_seconds']=round(time.monotonic()-sample_start,2);samples.append(sample)
  execute("unreal.unregister_slate_post_tick_callback(unreal._e462_handle)")
  (ROOT/f'reports/local/shore-e462{suffix}.json').write_text(json.dumps({'samples':samples,'limitation':'Sampled checkpoints on one automated movement-input walk; not physical keyboard, continuous collision or all routes.'},indent=2));print('WALK',samples,flush=True)
  if not all(sample['grounded'] for sample in samples) or samples[-1]['x']<samples[0]['x']+500:raise RuntimeError('Synthetic walk failed or did not advance')
  if longwalk and max(sample['x'] for sample in samples)<(59000 if farwalk else 50500):raise RuntimeError('Long walk did not reach beyond the connector')
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
out.write_text(json.dumps({'views':rows,'limitation':'Approximate pitch at owner-reported grid position and heading; not same water/cloud phase.'},indent=2))
