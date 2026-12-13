from pathlib import Path
h=Path('scripts/compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck34'))
out=ROOT/'reports/local/native-ocean-static-switches.json'
code='''import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');m=a.get_water_body_component().get_water_material();lib=unreal.MaterialEditingLibrary;names=lib.get_static_switch_parameter_names(m);data={str(x):lib.get_material_instance_static_switch_parameter_value(m,x) for x in names};open(OUT,'w').write(json.dumps(data,indent=2))
'''.replace('OUT',repr(str(out)));execute(code);print(out.read_text())
