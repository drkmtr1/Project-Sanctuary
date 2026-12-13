"""Verify saved fine-sand graph and map material assignments."""
from pathlib import Path
import json,unreal
root=Path(__file__).resolve().parents[1];project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'.local/RebuildCheck33').resolve() and project!=(root/'unreal/Sanctuary').resolve():raise RuntimeError('Unexpected project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);lib=unreal.MaterialEditingLibrary;levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
def audit(m,terrain):
 def nodes(n):
  stack=[n];out={}
  while stack:
   v=stack.pop()
   if not v or v.get_name() in out:continue
   out[v.get_name()]=v;stack.extend(x for x in lib.get_inputs_for_material_expression(m,v) if x)
  return out
 base=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_BASE_COLOR);normal=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_NORMAL)
 if terrain:
  n=nodes(base);n.update(nodes(normal));base=lib.get_inputs_for_material_expression(m,n['MaterialExpressionLinearInterpolate_0'])[0];normal=lib.get_inputs_for_material_expression(m,n['MaterialExpressionLinearInterpolate_1'])[0]
 if base.get_class().get_name()!='MaterialExpressionLinearInterpolate' or normal.get_class().get_name()!='MaterialExpressionLinearInterpolate':raise RuntimeError('Missing refinement nodes')
 color=lib.get_inputs_for_material_expression(m,base)[0];flat,tex=lib.get_inputs_for_material_expression(m,normal)[:2];uv=lib.get_inputs_for_material_expression(m,color)[0]
 result={'uv_per_cm':uv.get_editor_property('const_b'),'color_blend':base.get_editor_property('const_alpha'),'normal_strength':normal.get_editor_property('const_alpha'),'color_texture':color.get_editor_property('texture').get_name(),'normal_texture':tex.get_editor_property('texture').get_name()}
 if abs(result['uv_per_cm']-.008)>.00001 or abs(result['color_blend']-.28)>.0001 or abs(result['normal_strength']-.4)>.0001:raise RuntimeError('Unexpected material parameters')
 return result
m=assets.load_asset('/Game/GeneratedLocal/Materials/M_ParkLawn');s=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx');assert m and s
result={'terrain':audit(m,True),'seabed':audit(s,False),'maps':{}}
for name in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot load map')
 aa=actors.get_all_level_actors();shore=next(x for x in aa if x.get_actor_label()=='SM_Shore_1m_Provisional');floor=next(x for x in aa if x.get_actor_label()=='CUDEM seabed - provisional')
 if shore.static_mesh_component.get_material(0)!=m or floor.static_mesh_component.get_material(0)!=s:raise RuntimeError('Material assignment mismatch')
 result['maps'][name]={'shore_material':m.get_path_name(),'seabed_material':s.get_path_name()}
out=root/'reports/local'/('fine-sand-'+project.name.lower()+'-reload.json');out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print('FINE_SAND_VERIFIED',str(out))
