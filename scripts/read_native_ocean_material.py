"""Read selected stock Water Ocean appearance parameters."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-ocean-stock-values.json'
code="""import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable native ocean')
m=a.get_water_body_component().get_water_material(); lib=unreal.MaterialEditingLibrary
names=['Water Roughness','Water Specular','Default Distant Normal Strength','Default Distant Normal StrengthB','Default Near Normal Strength','Foam Opacity','Water Depth to Mask Waves']
result={'scalar':{x:lib.get_material_instance_scalar_parameter_value(m,x) for x in names}}
for x in ('Water Albedo','Scattering','Absorption'):
 c=lib.get_material_instance_vector_parameter_value(m,x); result[x]=[c.r,c.g,c.b,c.a]
open(OUT,'w').write(json.dumps(result,indent=2))
""".replace('OUT',repr(str(out)))
execute(code); print(out.read_text())
