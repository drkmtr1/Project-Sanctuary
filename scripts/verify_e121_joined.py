"""Verify saved joined meshes in both explicitly selected maps."""
import argparse,json
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--project',required=True);args=parser.parse_args()
root=Path(__file__).resolve().parents[1];project=(root/args.project).resolve();copy=(root/'.local/ProductionCheckE462/Sanctuary.uproject').resolve();main=(root/'unreal/Sanctuary/Sanctuary.uproject').resolve()
if project not in (copy,main):raise ValueError('Unexpected project')
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'",'Path('+repr(str(project))+')'))
state=ROOT/'reports/local/e121-joined-verify-state.json';rows={}
for level in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
 execute('''import unreal,json
aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();rows={}
for label in ('SM_Shore_1m_Provisional','Shallow waterguided trial'):
 a=next(a for a in aa if a.get_actor_label()==label);m=a.static_mesh_component.get_editor_property('static_mesh');rows[label]={'mesh':m.get_path_name(),'collision':str(m.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))}
open(OUT,'w').write(json.dumps(rows))
'''.replace('OUT',repr(str(state))))
 row=json.loads(state.read_text());assert 'SM_E121_JoinedShore' in row['SM_Shore_1m_Provisional']['mesh'];assert 'SM_E121_JoinedFill' in row['Shallow waterguided trial']['mesh'];assert all('CTF_USE_COMPLEX_AS_SIMPLE' in q['collision'] for q in row.values());rows[level]=row;print('VERIFIED',level,flush=True)
(ROOT/('reports/local/e121-joined-main-verification.json' if project==main else 'reports/local/e121-joined-copy-verification.json')).write_text(json.dumps(rows,indent=2))
