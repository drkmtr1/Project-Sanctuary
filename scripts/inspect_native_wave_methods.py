"""Inspect the current temporary native wave objects through reflected APIs."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-wave-methods.json'
execute("import json; a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable native ocean'); w=a.get_editor_property('water_waves'); g=w.get_editor_property('gerstner_wave_generator'); open("+repr(str(out))+",'w').write(json.dumps({'wave':[x for x in dir(w) if any(k in x.lower() for k in ('wave','edit','change','call','recomp'))], 'generator':[x for x in dir(g) if any(k in x.lower() for k in ('wave','edit','change','call','generat'))]},indent=2))")
print(out.read_text())
