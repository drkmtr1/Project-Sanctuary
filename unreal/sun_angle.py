"""Set or verify the artistic directional source angle in both saved maps."""
from pathlib import Path
import json
import sys
import unreal

ROOT=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project != (ROOT/'unreal/Sanctuary').resolve() and not project.is_relative_to(ROOT/'.local'):
    raise RuntimeError('Unexpected project')
install='--install' in sys.argv
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report={}
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name): raise RuntimeError('Cannot load '+name)
    suns=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.DirectionalLight)]
    if len(suns)!=1: raise RuntimeError('Expected exactly one sun in '+name)
    sun=suns[0].get_component_by_class(unreal.DirectionalLightComponent)
    before=sun.get_editor_property('light_source_angle')
    if install:
        if abs(before-0.5357)>0.001: raise RuntimeError('Unexpected original angle in '+name)
        sun.set_editor_property('light_source_angle',0.9)
        if not levels.save_current_level(): raise RuntimeError('Cannot save '+name)
    angle=sun.get_editor_property('light_source_angle')
    if abs(angle-0.9)>0.001: raise RuntimeError('Unexpected saved angle in '+name)
    report[name]={'before':before,'angle_degrees':angle}
out=ROOT/'reports/local'/('sun-angle-'+project.name.lower()+('-installed' if install else '-verified')+'.json')
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print('SUN_ANGLE',report)
