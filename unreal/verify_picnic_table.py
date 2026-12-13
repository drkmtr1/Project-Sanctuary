"""Check saved table assignment, support, and blocking collision in both maps."""
import json
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
project = Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project != (root / 'unreal/Sanctuary').resolve() and not project.is_relative_to(root / '.local'):
    raise RuntimeError('Unexpected project')
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report = {}
for level in ('/Game/GeneratedLocal/Maps/L_BeachPreview', '/Game/GeneratedLocal/Maps/L_BeachMorning'):
    if not levels.load_level(level):
        raise RuntimeError('Cannot load ' + level)
    aa = actors.get_all_level_actors()
    tables = [a for a in aa if a.get_actor_label() == 'Illustrative picnic table']
    colliders = [a for a in aa if a.get_actor_label() == 'Picnic table collision']
    terrain = [a for a in aa if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(tables) != 1 or len(colliders) != 1 or len(terrain) != 12:
        raise RuntimeError('Unexpected table, collider or terrain count')
    table, collider = tables[0], colliders[0]
    if table.static_mesh_component.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION or collider.static_mesh_component.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
        raise RuntimeError('Unexpected collision settings')
    if not table.static_mesh_component.get_editor_property('static_mesh').get_path_name().startswith('/Game/ThirdPartyLocal/PolyHaven/PicnicTable/SM_PicnicTable.'):
        raise RuntimeError('Unexpected table mesh')
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    p = table.get_actor_location()
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(p.x,p.y,10000), unreal.Vector(p.x,p.y,-1000), unreal.TraceTypeQuery.ECC_VISIBILITY, True, [a for a in aa if a not in terrain], unreal.DrawDebugTrace.NONE, True)
    if not hit or abs(p.z-hit.to_dict()['location'].z+2) > 1:
        raise RuntimeError('Unexpected table support')
    blocker = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(p.x,p.y,p.z+200), unreal.Vector(p.x,p.y,p.z), unreal.TraceTypeQuery.ECC_VISIBILITY, True, [a for a in aa if a != collider], unreal.DrawDebugTrace.NONE, True)
    if not blocker:
        raise RuntimeError('Collider trace missed')
    report[level] = {'table_xyz_cm':[p.x,p.y,p.z], 'center_ground_z_cm':hit.to_dict()['location'].z, 'collider_hit_z_cm':blocker.to_dict()['location'].z}
out = root / 'reports/local' / ('picnic-table-' + project.name.lower() + '-reload.json')
out.write_text(json.dumps({'maps':report,'limitations':'One center support and one collider trace per map; not a survey or full physical gameplay validation.'},indent=2)+'\n')
print('PICNIC_TABLE_RELOAD_OK',out)
