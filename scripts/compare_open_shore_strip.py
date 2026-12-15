"""Compare the supported strip on the saved disposable combined candidate."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
for tag in ('baseline','trial'):
 if tag=='trial':
  execute('''import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
for name,filename in [('Trial_E760RetainedBed','strip_retained_bed.fbx'),('Trial_E760OpenStrip','strip_replacement.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite '+name)
 t=unreal.AssetImportTask();t.filename=str(Path(ROOT)/'data/derived/noaa_e760_open_shore_strip_trial_default'/filename);t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name=name;t.automated=True;t.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
 if not m:raise RuntimeError('Import failed '+name)
 if name=='Trial_E760RetainedBed':bed.static_mesh_component.set_static_mesh(m);bed.static_mesh_component.set_material(0,material)
 else:
  m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary E760 supported strip');c=a.static_mesh_component;c.set_static_mesh(m);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
'''.replace('ROOT',repr(str(ROOT))));time.sleep(5)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(76000,15500,500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
  pose=ROOT/'reports/local/e760-strip-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
  p=json.loads(pose.read_text());assert p['grounded'] and abs(p['x']-76000)<200 and abs(p['y']-15500)<200,f'Invalid pose {p}'
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/e760-strip-{tag}.png').write_bytes(base64.b64decode(images[0]['data']));print('CAPTURED',tag,flush=True)
 finally:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
