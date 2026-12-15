"""Sample crossings with the deep lip assigned before play starts."""
from pathlib import Path
import sys

path=Path(__file__).with_name('check_continuous_shore_walk.py')
source=path.read_text(encoding='utf-8')
if '--local' in sys.argv:
 old="[('west',63600,11425),('west-center',77700,16500),('center',82500,19925),('east-center',95450,28975),('east',108150,36525)]"
 assert old in source
 source=source.replace(old,"[('lip',75510,15750)]")
marker="exec(compile(source, str(path), 'exec'), {'__file__': str(path), '__name__': '__main__'})"
inject='''
play="execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')"
code="aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();a=next(a for a in aa if a.get_actor_label()=='SM_Coast_1m_Provisional');mesh=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset('/Game/GeneratedLocal/NOAA/Trial_E760InlandLipDeep');assert mesh;c=a.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(mesh);c.set_material(0,mat)"
change='execute('+repr(code)+');time.sleep(5)\\n'
assert play in source
source=source.replace(play,change+play).replace('reports/local/continuous-shore-frame-walk.json','reports/local/e760-lip-frame-walk.json')
'''
if '--local' in sys.argv:inject=inject.replace('e760-lip-frame-walk.json','e760-lip-local-frame-walk.json')
assert marker in source
source=source.replace(marker,inject+'\n'+marker)
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
