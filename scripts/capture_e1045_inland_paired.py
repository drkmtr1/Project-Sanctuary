"""Inspect an audited E1045 restoration in the disposable editor only."""
from pathlib import Path
import ast
import json
import sys

here=Path(__file__);root=here.resolve().parents[1]
name='noaa_e1045_inland_coverage_trial_paired_closure' if '--closure' in sys.argv else 'noaa_e1045_inland_coverage_trial_paired'
folder=root/'data/derived'/name
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
assert audit.get('status')=='passed numerical guards' and audit.get('paired_trial',{}).get('status')=='passed numerical guards' and audit.get('geometry_generated') is True
h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_continuous_shore_walk.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='setup' for t in n.targets));exec(setup)
install='''import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);aa=actors.get_all_level_actors()
fine=next(a for a in aa if a.get_actor_label()=='SM_Coast_1m_Provisional');m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_CoastLipsCombined');assert m;c=fine.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(m);c.set_material(0,mat)
bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');bedmat=bed.static_mesh_component.get_material(0)
sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
for name,filename in [('Trial_E1045PairedBed','retained_bed.fbx'),('Trial_E1045PairedLand','restored_inland_terrain.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing overwrite '+name)
 t=unreal.AssetImportTask();t.filename=str(Path(FOLDER)/filename);t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name=name;t.automated=True;t.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path)
 if not mesh:raise RuntimeError('Import failed '+name)
 if name=='Trial_E1045PairedBed':bed.static_mesh_component.set_static_mesh(mesh);bed.static_mesh_component.set_material(0,bedmat)
 else:
  mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary E1045 inland restoration');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,sand);c.set_collision_profile_name('BlockAll')
'''.replace('FOLDER',repr(str(folder)))
execute(install);time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 for name,x,y in [('mouth',104500,34000),('west',103800,33800),('east',105300,34400)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
  pose=ROOT/'reports/local/e1045-paired-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
  p=json.loads(pose.read_text());assert p['grounded'] and abs(p['x']-x)<200 and abs(p['y']-y)<200,f'Invalid pose {p}'
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/e1045-paired-{name}.png').write_bytes(base64.b64decode(images[0]['data']));print('CAPTURED',name,flush=True)
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
