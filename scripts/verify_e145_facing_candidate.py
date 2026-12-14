"""Verify saved candidate water material in both disposable maps."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
out=ROOT/'reports/local/e145-facing-saved-verification.json';rows=[]
for level in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
 execute('''import unreal,json
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');m=a.get_water_body_component().get_water_material();parent=m.get_editor_property('parent');base=parent.get_editor_property('parent');open(OUT,'w').write(json.dumps({'water':m.get_path_name(),'parent':parent.get_path_name(),'base':base.get_path_name(),'two_sided':base.get_editor_property('two_sided')}))
'''.replace('OUT',repr(str(out))))
 row=json.loads(out.read_text());row['level']=level
 if 'MI_E145FacingNormals' not in row['water'] or not row['two_sided']:raise RuntimeError('Saved material mismatch '+str(row))
 rows.append(row)
out.write_text(json.dumps({'maps':rows,'limitation':'Saved editor asset inspection only; package behavior not yet verified.'},indent=2));print(json.dumps(rows))
