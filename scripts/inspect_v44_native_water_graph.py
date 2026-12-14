"""Read native water material inheritance and graph outputs in disposable v44 copy."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
out=ROOT/'reports/local/v44-native-water-graph.json'
execute('''import unreal,json
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);body=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional').get_water_body_component();m=body.get_water_material();rows=[]
while m:
 row={'path':m.get_path_name(),'class':m.get_class().get_name()};rows.append(row)
 try:m=m.get_editor_property('parent')
 except Exception:m=None
lib=unreal.MaterialEditingLibrary
if rows:
 asset=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset(rows[-1]['path']);rows[-1]['refraction_method']=str(asset.get_editor_property('refraction_method'));rows[-1]['single_layer_nodes']=[{'class':n.get_class().get_name(),'inputs':list(lib.get_material_expression_input_names(n))} for n in lib.get_material_expressions(asset) if 'SingleLayerWater' in n.get_class().get_name()];rows[-1]['outputs']={}
 for prop in ('MP_BASE_COLOR','MP_EMISSIVE_COLOR','MP_OPACITY','MP_MATERIAL_ATTRIBUTES'):
  try:
   n=lib.get_material_property_input_node(asset,getattr(unreal.MaterialProperty,prop));rows[-1]['outputs'][prop]=n.get_class().get_name() if n else None
  except Exception as e:rows[-1]['outputs'][prop]='ERROR '+str(e)
open(OUT,'w').write(json.dumps(rows,indent=2))
'''.replace('OUT',repr(str(out))))
print(out.read_text())
