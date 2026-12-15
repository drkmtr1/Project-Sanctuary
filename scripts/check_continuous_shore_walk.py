"""Sample grounded movement across the disposable continuous shoreline trial."""
from pathlib import Path
import sys

path = Path(__file__).with_name('check_expanded_shore_frame_walk.py')
source = path.read_text(encoding='utf-8')
start = source.index("execute('''import unreal")
end = source.index("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')", start)
setup = '''execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
aa=actors.get_all_level_actors();bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');bedmat=bed.static_mesh_component.get_material(0)
for label,name in [('SM_Beach_5m_Cutout','Trial_ContinuousCoarse'),('SM_Coast_1m_Provisional','Trial_ContinuousFine'),('CUDEM seabed - provisional','Trial_ContinuousRetained')]:
 a=next(a for a in aa if a.get_actor_label()==label);c=a.static_mesh_component;mat=c.get_material(0);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Import continuous trial first')
 c.set_static_mesh(mesh);c.set_material(0,mat)
mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_ContinuousFloor')
if not mesh:raise RuntimeError('Import continuous floor first')
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary continuous shoreline');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,bedmat);c.set_collision_profile_name('BlockAll')
""");time.sleep(5)
'''
source = source[:start] + setup + source[end:]
old = "[('main-west',-13350,-17775),('main-far-west',-18850,-19275),('main-east',41150,12725),('main-far-east',43650,14225)]"
new = "[('west',63600,11425),('west-center',77700,16500),('center',82500,19925),('east-center',95450,28975),('east',108150,36525)]"
assert old in source
source = source.replace(old, new).replace('reports/local/coast-shore-frame-walk.json', 'reports/local/continuous-shore-frame-walk.json')
sys.argv = [str(path), '--coast-gaps']
exec(compile(source, str(path), 'exec'), {'__file__': str(path), '__name__': '__main__'})
