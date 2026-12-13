"""Register existing terrain meshes with the unsaved native water zone."""
from pathlib import Path
import json
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):raise RuntimeError('Use disposable project')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
assert len([a for a in actors if a.get_actor_label()=='Disposable native ocean'])==1
terrain=[a for a in actors if isinstance(a,unreal.StaticMeshActor) and (a.get_actor_label().startswith('SM_Shore_') or a.get_actor_label().startswith('SM_Coast_') or a.get_actor_label() in ('SM_Beach_5m_Cutout','SM_AOI_10m_Provisional','SM_Lanikai_1m_Provisional','SM_Lanikai_Corner_Provisional','SM_Lanikai_Stitch_Provisional','SM_Mokulua_Provisional'))]
if len(terrain)<10:raise RuntimeError('Unexpected terrain actor set')
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
rows=[]
for a in terrain:
    if a.get_components_by_class(unreal.WaterTerrainComponent):raise RuntimeError('Already registered: '+a.get_actor_label())
    handles=sub.k2_gather_subobject_data_for_instance(a)
    if not handles:raise RuntimeError('Missing actor root handle')
    result=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.WaterTerrainComponent))
    components=a.get_components_by_class(unreal.WaterTerrainComponent)
    if len(components)!=1:raise RuntimeError('Terrain registration failed '+a.get_actor_label()+': '+str(result))
    rows.append(a.get_actor_label())
(root/'reports/local/native-ocean-terrain-markers.json').write_text(json.dumps({'terrain_actors':rows,'count':len(rows),'limitation':'Unsaved editor markers only; GPU water info capture and visual depth remain to be verified.'},indent=2)+'\n',encoding='utf-8')
print('NATIVE_WATER_TERRAIN_MARKERS',len(rows))
