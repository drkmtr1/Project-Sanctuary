"""Inspect stock ocean material-instance parameter names in disposable scene."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-ocean-material-parameters.json'
code="""import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable native ocean')
m=a.get_water_body_component().get_water_material(); lib=unreal.MaterialEditingLibrary
methods=[x for x in dir(lib) if 'parameter' in x and ('instance' in x or 'name' in x)]
result={'material':m.get_path_name(),'methods':methods}
for kind in ('scalar','vector'):
 f=getattr(lib,'get_'+kind+'_parameter_names',None)
 if f:
  names=f(m); result[kind]=[str(x) for x in names]
open(OUT,'w').write(json.dumps(result,indent=2))
""".replace('OUT',repr(str(out)))
execute(code); print(out.read_text())
