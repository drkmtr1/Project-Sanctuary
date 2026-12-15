"""Compare an unsaved Lanikai bed replacement in the guarded disposable map."""
from pathlib import Path
import sys

path=Path(__file__).with_name('compare_shared_shore.py')
source=path.read_text(encoding='utf-8')
source=source.replace("views=[('owner176'", "views=[('owner176'",1)
start=source.index('views=[');end=source.index('\nexecute(',start)
source=source[:start]+"views=[('route',117323,37500,500,0,-20),('shore',117323,39530,500,4.79,-15)]"+source[end:]
start=source.index(" if tag=='trial':");end=source.index(" execute('unreal.get_editor_subsystem",start)
source=source[:start]+''' if tag=='trial':
  execute("""import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
for name,filename in [('Trial_LanikaiRetainedBed','lanikai_retained_bed.fbx'),('Trial_LanikaiBedReplacement','lanikai_route_replacement.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Trial asset exists')
 task=unreal.AssetImportTask();task.filename=str(Path(ROOT)/'data/derived/noaa_lanikai_route_bed_replacement_trial'/filename);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=assets.load_asset(path)
 if not mesh:raise RuntimeError('Import failed '+name)
 if name=='Trial_LanikaiRetainedBed':bed.static_mesh_component.set_static_mesh(mesh);bed.static_mesh_component.set_material(0,material)
 else:
  mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai bed replacement');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
""".replace('ROOT',repr(str(ROOT))))
  time.sleep(5)
'''+source[end:]
source=source.replace("prefix='shared-all' if all_groups else 'shared-shore'", "prefix='lanikai-bed-replacement'")
if '--clearance' in sys.argv:
 source=source.replace('noaa_lanikai_route_bed_replacement_trial', 'noaa_lanikai_route_bed_replacement_trial_clearance')
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedClearance').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementClearance')
 source=source.replace("prefix='lanikai-bed-replacement'", "prefix='lanikai-bed-clearance'")
if '--seam-blend' in sys.argv:
 source=source.replace('noaa_lanikai_route_bed_replacement_trial', 'noaa_lanikai_route_bed_replacement_trial_seam_blend')
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedSeam').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementSeam')
 source=source.replace("prefix='lanikai-bed-replacement'", "prefix='lanikai-bed-seam'")
if '--multi-gap' in sys.argv:
 source=source.replace('noaa_lanikai_route_bed_replacement_trial', 'noaa_lanikai_route_bed_replacement_trial_multi_gap')
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedMulti').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementMulti')
 source=source.replace("prefix='lanikai-bed-replacement'", "prefix='lanikai-bed-multi'")
 source=source.replace("('shore',117323,39530,500,4.79,-15)","('shore',117323,39530,500,4.79,-15),('west-gap',114800,37500,500,0,-20),('east-gap',121300,41500,500,0,-20)")
if '--expanded-gaps' in sys.argv:
 source=source.replace('noaa_lanikai_route_bed_replacement_trial', 'noaa_lanikai_route_bed_replacement_trial_expanded_gaps')
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedExpanded').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementExpanded')
 source=source.replace("prefix='lanikai-bed-replacement'", "prefix='lanikai-bed-expanded'")
 source=source.replace("('shore',117323,39530,500,4.79,-15)","('shore',117323,39530,500,4.79,-15),('west-open',111000,37000,500,0,-20),('east-open',127500,51000,500,0,-20)")
if '--coast-gaps' in sys.argv:
 source=source.replace('noaa_lanikai_route_bed_replacement_trial', 'noaa_lanikai_route_bed_replacement_trial_coast_gaps')
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedCoast').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementCoast')
 source=source.replace("prefix='lanikai-bed-replacement'", "prefix='lanikai-bed-coast'")
 source=source.replace("('shore',117323,39530,500,4.79,-15)","('shore',117323,39530,500,4.79,-15),('main',17600,-1900,400,19,-25),('coast',46200,13900,500,-4,-12),('west-open',111000,37000,500,0,-20),('east-open',127500,51000,500,0,-20)")
if '--reuse' in sys.argv:
 start=source.index("  execute(\"\"\"import unreal")
 end=source.index("  time.sleep(5)",start)
 code='''  execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
retained=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiRetainedBedMulti');replacement=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiBedReplacementMulti')
if not retained or not replacement:raise RuntimeError('Import multi-gap meshes first')
bed.static_mesh_component.set_static_mesh(retained);bed.static_mesh_component.set_material(0,material)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai bed replacement');c=a.static_mesh_component;c.set_static_mesh(replacement);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
""")
'''
 if '--expanded-gaps' in sys.argv:code=code.replace('Trial_LanikaiRetainedBedMulti','Trial_LanikaiRetainedBedExpanded').replace('Trial_LanikaiBedReplacementMulti','Trial_LanikaiBedReplacementExpanded')
 if '--coast-gaps' in sys.argv:code=code.replace('Trial_LanikaiRetainedBedMulti','Trial_LanikaiRetainedBedCoast').replace('Trial_LanikaiBedReplacementMulti','Trial_LanikaiBedReplacementCoast')
 source=source[:start]+code+source[end:]
if '--shared' in sys.argv:
 needle="  time.sleep(5)\n execute('unreal.get_editor_subsystem"
 if '--shared-reuse' in sys.argv:
  insertion='''  execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial'),('Shallow waterguided trial','SM_SharedFillBlendTrial'),('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial'),('SM_E462_FarVisible','SM_SharedToeBlendTrial'),('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial')]
for label,name in items:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Import shared trial first')
 a.static_mesh_component.set_static_mesh(mesh)
""");time.sleep(5)
'''
 else:insertion="  execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_shared_shore_blend.py'))+',init_globals={\"SHARED_GROUPS\":(\"beach\",\"coast\",\"lanikai\")})');time.sleep(5)\n"
 if '--skip-lanikai' in sys.argv:
  if '--shared-reuse' not in sys.argv:raise RuntimeError('skip-lanikai requires shared-reuse')
  insertion=insertion.replace(",('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial')",'')
 if needle not in source:raise RuntimeError('Expected trial insertion point missing')
 source=source.replace(needle,insertion+needle,1)
 source=source.replace("prefix='lanikai-bed-coast'", "prefix='lanikai-bed-combined'")
 if '--skip-lanikai' in sys.argv:source=source.replace("prefix='lanikai-bed-combined'", "prefix='lanikai-bed-combined-no-lanikai'")
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
