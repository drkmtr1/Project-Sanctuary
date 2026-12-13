"""Check saved ridge shrubs against sampled terrain in both maps."""
import json
from pathlib import Path
import unreal

root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'): raise RuntimeError('Unexpected project')
placements=json.loads((root/'config/ridge_shrubs.json').read_text())['placements']
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report={}
for level in ('/Game/GeneratedLocal/Maps/L_BeachPreview','/Game/GeneratedLocal/Maps/L_BeachMorning'):
    if not levels.load_level(level): raise RuntimeError('Cannot load '+level)
    aa=actors.get_all_level_actors(); shrubs=[a for a in aa if a.get_actor_label().startswith('Illustrative ridge shrub ')]
    terrain=[a for a in aa if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(shrubs)!=6 or len(terrain)!=12: raise RuntimeError('Unexpected actor count')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); rows=[]
    for i,(x,y,scale,yaw) in enumerate(placements):
        match=[a for a in shrubs if a.get_actor_label()=='Illustrative ridge shrub '+str(i+1)]
        if len(match)!=1: raise RuntimeError('Missing shrub')
        a=match[0]; p=a.get_actor_location(); c,e=a.get_actor_bounds(False)
        if abs(p.x-x)>.1 or abs(p.y-y)>.1 or a.static_mesh_component.get_collision_enabled()!=unreal.CollisionEnabled.NO_COLLISION: raise RuntimeError('Unexpected shrub location or collision')
        hit=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in aa if a not in terrain],unreal.DrawDebugTrace.NONE,True)
        if not hit: raise RuntimeError('Missing shrub support')
        z=hit.to_dict()['location'].z; offset=c.z-e.z-z
        if abs(offset+5)>1: raise RuntimeError('Unexpected shrub ground offset')
        rows.append({'id':i+1,'x_cm':x,'y_cm':y,'ground_z_cm':z,'bounds_bottom_offset_cm':offset})
    report[level]=rows
out=root/'reports/local'/('ridge-shrubs-'+project.name.lower()+'-reload.json')
out.write_text(json.dumps({'maps':report,'limitations':'Center support and bounds only; exact vegetation and continuous grounding are not established.'},indent=2)+'\n')
print('RIDGE_SHRUBS_RELOAD_OK',out)
