"""Render an unsaved native ocean shoreline-gate shader experiment."""
from pathlib import Path
import sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
main='--main' in sys.argv
if main and ('--baseline' not in sys.argv or any(x in sys.argv for x in ('--facing-normals','--one-sided','--e145-trial','--hide-shore','--magenta-shore'))):raise RuntimeError('Main project capture requires a read-only baseline')
project='unreal/Sanctuary/Sanctuary.uproject' if main else '.local/ProductionCheckE462/Sanctuary.uproject'
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject',project))
level='L_BeachMorning' if '--morning' in sys.argv else 'L_BeachPreview'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
baseline='--baseline' in sys.argv
facing='--facing-normals' in sys.argv
if facing:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_facing_normals.py'))+')');time.sleep(20)
one_sided='--one-sided' in sys.argv
if one_sided:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_one_sided.py'))+')');time.sleep(20)
magenta='--magenta-shore' in sys.argv
if magenta:execute("""assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);tools=unreal.AssetToolsHelpers.get_asset_tools();lib=unreal.MaterialEditingLibrary;actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);path='/Game/GeneratedLocal/Materials/M_E145DiagnosticUnlit';assert not assets.does_asset_exist(path);mat=tools.create_asset('M_E145DiagnosticUnlit','/Game/GeneratedLocal/Materials',unreal.Material,unreal.MaterialFactoryNew());mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);c=lib.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,-300,0);c.set_editor_property('constant',unreal.LinearColor(1,0,1,1));assert lib.connect_material_property(c,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR);lib.recompile_material(mat);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');a.static_mesh_component.set_material(0,mat)""")
e145='--e145-trial' in sys.argv
if e145:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_submerged_seam.py'))+')');time.sleep(4)
hide_shore='--hide-shore' in sys.argv
if hide_shore:execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');a.set_actor_hidden_in_game(True)")
if not baseline:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_v44_shore_gate.py'))+')');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 views=[('spawnshore',14500,-3900,400,-90,-14),('e462',46200,13900,500,-4,-12),('wading',14500,-5400,400,-90,-20),('underwater',14500,-12000,-100,-90,10),('lanikai',117323,39530,375,4.79,0)]
 if '--underwater-only' in sys.argv:views=[v for v in views if v[0]=='underwater']
 if '--lanikai-only' in sys.argv:views=[v for v in views if v[0]=='lanikai']
 for tag,x,y,z,yaw,pitch in views:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(6)
  for i in range(2 if tag=='underwater' else 8):
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/v44-gated-ocean-{'main-baseline' if main else 'facing' if facing else 'one-sided' if one_sided else 'magenta-shore' if magenta else 'e145-trial' if e145 else 'hidden-shore' if hide_shore else 'baseline' if baseline else 'textured-mid'}-{level}-{tag}-{i:02}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(1)
  print('CAPTURED',tag,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
