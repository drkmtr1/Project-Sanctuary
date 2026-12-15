"""Per-tick crossing checks for the unsaved E760 source-supported strip."""
from pathlib import Path
import sys
path=Path(__file__).with_name('check_expanded_shore_frame_walk.py');source=path.read_text(encoding='utf-8')
inject='''
execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');mat=bed.static_mesh_component.get_material(0)
retained=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_E760RetainedBed');strip=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_E760OpenStrip')
if not retained or not strip:raise RuntimeError('Import E760 trial first')
bed.static_mesh_component.set_static_mesh(retained);bed.static_mesh_component.set_material(0,mat)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary E760 supported strip');c=a.static_mesh_component;c.set_static_mesh(strip);c.set_material(0,mat);c.set_collision_profile_name('BlockAll')
""");time.sleep(5)
'''
source=source.replace("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')",inject+"\nexecute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')")
source=source.replace("[('main-west',-13350,-17775),('main-far-west',-18850,-19275),('main-east',41150,12725),('main-far-east',43650,14225)]", "[('west',76300,15700),('center',76800,15800),('east',77800,16600)]")
source=source.replace('reports/local/coast-shore-frame-walk.json','reports/local/e760-strip-frame-walk.json')
sys.argv=[str(path),'--coast-gaps']
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
