"""Compare an unsaved Lanikai terrain replacement in disposable PIE."""
from pathlib import Path

header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck35'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(6)
code='''
from pathlib import Path
import unreal
root=Path(ROOT)
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==(root/'.local/RebuildCheck35').resolve()
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); tools=unreal.AssetToolsHelpers.get_asset_tools()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('lanikai_1m_inset_smooth','SM_Lanikai_1m_Provisional'),('shore_corner_triangles_smooth','SM_Lanikai_Corner_Provisional')]
for stem,label in items:
 path='/Game/GeneratedLocal/NOAA/Trial_'+stem
 if assets.does_asset_exist(path): raise RuntimeError('Refusing to replace existing trial asset')
 task=unreal.AssetImportTask();task.set_editor_property('filename',str(root/'data/derived/noaa_10335_lanikai_shore_smooth_experiment'/(stem+'.fbx')));task.set_editor_property('destination_path','/Game/GeneratedLocal/NOAA');task.set_editor_property('destination_name','Trial_'+stem);task.set_editor_property('automated',True);task.set_editor_property('save',False)
 options=unreal.FbxImportUI();options.set_editor_property('import_materials',False);options.set_editor_property('import_textures',False);options.static_mesh_import_data.set_editor_property('auto_generate_collision',False);task.set_editor_property('options',options)
 tools.import_asset_tasks([task]);mesh=assets.load_asset(path)
 if not mesh: raise RuntimeError('Import failed '+path)
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
 a=[a for a in actors.get_all_level_actors() if a.get_actor_label()==label]
 if len(a)!=1:raise RuntimeError('Unexpected actor '+label)
 c=a[0].static_mesh_component;m=c.get_material(0);c.set_static_mesh(mesh);c.set_material(0,m)
'''.replace('ROOT',repr(str(ROOT)))
execute(code)
time.sleep(3)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for x,y in ((117323,39000),(119500,39100),(121800,40600)):
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector({x},{y},500),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-24,yaw=8,roll=0))")
  time.sleep(5)
  result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
  images=[v for v in result.get('result',{}).get('content',[]) if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected one image')
  (ROOT/f'reports/local/user-shore-triangle-smooth-pie-{x}-{y}.png').write_bytes(base64.b64decode(images[0]['data']))
  print(x,y,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
