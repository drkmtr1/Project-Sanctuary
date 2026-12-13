"""Reopen and verify saved native-ocean candidate in a disposable project."""
from pathlib import Path
import json
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if not project.is_relative_to(root/'.local'):raise RuntimeError('Use disposable project')
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report={}
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot reload '+name)
    aa=actors.get_all_level_actors()
    def one(label):
        result=[a for a in aa if a.get_actor_label()==label]
        if len(result)!=1:raise RuntimeError('Expected one '+label)
        return result[0]
    zone=one('Disposable native ocean zone'); ocean=one('Disposable native ocean'); floor=one('Disposable CUDEM seabed'); old=one('Ocean plane - datum and material approximation')
    body=ocean.get_water_body_component(); wave=ocean.get_editor_property('water_waves'); assert wave
    waves=wave.get_editor_property('gerstner_waves'); amplitudes=[x.get_editor_property('amplitude') for x in waves]
    if len(amplitudes)!=4 or max(amplitudes)>4.01:raise RuntimeError('Wave settings did not persist: '+str(amplitudes))
    extent=zone.get_editor_property('zone_extent'); assert abs(extent.x-140000)<1 and abs(extent.y-90000)<1
    if body.get_collision_enabled()!=unreal.CollisionEnabled.NO_COLLISION or floor.static_mesh_component.get_collision_enabled()!=unreal.CollisionEnabled.NO_COLLISION:raise RuntimeError('Candidate collision unexpectedly enabled')
    if not old.get_editor_property('hidden'):raise RuntimeError('Original ocean is not hidden')
    markers=[a.get_actor_label() for a in aa if a.get_components_by_class(unreal.WaterTerrainComponent)]
    if len(markers)<14:raise RuntimeError('Missing terrain markers: '+str(markers))
    report[name]={'zone_extent_cm':[extent.x,extent.y],'wave_amplitudes_cm':amplitudes,'marker_count':len(markers),'ocean_collision':'disabled','seabed_collision':'disabled','old_ocean_hidden':True}
out=root/'reports/local/native-ocean-candidate-reload.json';out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print('NATIVE_CANDIDATE_RELOAD',report)
