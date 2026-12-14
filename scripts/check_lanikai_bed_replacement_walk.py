"""Sample three routes across the unsaved Lanikai seabed replacement."""
from pathlib import Path
import sys

path=Path(__file__).with_name('check_shared_shore_walk.py')
source=path.read_text(encoding='utf-8')
insertion='''
execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
retained=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiRetainedBed');replacement=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiBedReplacement')
if not retained or not replacement:raise RuntimeError('Import replacement with compare_lanikai_bed_replacement.py first')
bed.static_mesh_component.set_static_mesh(retained);bed.static_mesh_component.set_material(0,material)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai bed replacement');c=a.static_mesh_component;c.set_static_mesh(replacement);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
""");time.sleep(5)
'''
source=source.replace("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')",insertion+"\nexecute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')")
source=source.replace("if '--lanikai-only' in sys.argv:routes=[r for r in routes if r[0]=='lanikai']", "if '--lanikai-only' in sys.argv:routes=[('west',117023,39530,0,-1),('center',117323,39530,0,-1),('east',117623,39530,0,-1)]")
source=source.replace("'reports/local/shared-baseline-walk.json' if baseline", "'reports/local/lanikai-bed-replacement-walk.json' if baseline")
if '--seam-blend' in sys.argv:
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedSeam').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementSeam')
 source=source.replace('lanikai-bed-replacement-walk.json','lanikai-bed-seam-walk.json')
if '--multi-gap' in sys.argv:
 source=source.replace('Trial_LanikaiRetainedBed','Trial_LanikaiRetainedBedMulti').replace('Trial_LanikaiBedReplacement','Trial_LanikaiBedReplacementMulti')
 source=source.replace('lanikai-bed-replacement-walk.json','lanikai-bed-multi-walk.json')
 source=source.replace("[('west',117023,39530,0,-1),('center',117323,39530,0,-1),('east',117623,39530,0,-1)]", "[('west',117023,39530,0,-1),('center',117323,39530,0,-1),('east',117623,39530,0,-1),('west-gap',114800,37500,0,-1),('east-gap',121300,41500,0,-1)]")
sys.argv=[str(path),'--all-groups','--baseline','--lanikai-only']
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
