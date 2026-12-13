"""Read stock ocean foam controls from the disposable candidate."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck34'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(7)
out=ROOT/'reports/local/native-ocean-foam-parameters.json'
code='''import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');m=a.get_water_body_component().get_water_material();lib=unreal.MaterialEditingLibrary
names=[str(x) for x in lib.get_scalar_parameter_names(m) if 'foam' in str(x).lower() or 'wave' in str(x).lower()];result={'material':m.get_path_name(),'methods':[x for x in dir(lib) if 'switch' in x.lower()],'scalar':{x:lib.get_material_instance_scalar_parameter_value(m,x) for x in names}}
open(OUT,'w').write(json.dumps(result,indent=2));print('FOAM_PARAMETERS_READ')
'''.replace('OUT',repr(str(out)))
execute(code);print(out.read_text())
