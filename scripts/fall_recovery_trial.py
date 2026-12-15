"""Attach and test fall recovery in an explicitly isolated Sanctuary editor copy."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
BLUEPRINT = '/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter.BP_FirstPersonCharacter'
BLUEPRINT_FILE = Path('Content/FirstPerson/Blueprints/BP_FirstPersonCharacter.uasset')
DSL_TOOL = 'BlueprintToolsets.BlueprintDslToolset'
PYTHON_TOOL = 'editor_toolset.toolsets.python_scripting.PythonScriptingTools'
TICK_HEADER = '(event `self.ReceiveTick`'


class Editor:
    def __init__(self, project, port):
        self.url = f'http://127.0.0.1:{port}/mcp'
        self.session = None
        self.next_id = 0
        response, headers = self.request('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                                                         'clientInfo': {'name': 'Sanctuary fall recovery trial', 'version': '1'}})
        self.identity = response['_meta']['com.epicgames.unrealengine/instance']
        if Path(self.identity['projectFile']).resolve() != project:
            raise RuntimeError(f'Unexpected editor project {self.identity["projectFile"]}')
        self.session = headers['Mcp-Session-Id']

    def request(self, method, params):
        self.next_id += 1
        data = json.dumps({'jsonrpc': '2.0', 'id': self.next_id, 'method': method, 'params': params}).encode()
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.session:
            headers['Mcp-Session-Id'] = self.session
        with urlopen(Request(self.url, data, headers), timeout=40) as body:
            response = json.load(body)
        if 'error' in response or response.get('result', {}).get('isError'):
            raise RuntimeError(response)
        return response['result'], body.headers

    def tool(self, toolset, method, args):
        result, _ = self.request('tools/call', {'name': 'call_tool', 'arguments': {
            'toolset_name': toolset, 'tool_name': method, 'arguments': args}})
        return result.get('structuredContent', result)

    def python(self, code):
        return self.tool(PYTHON_TOOL, 'execute_python', {'script': {'content': code, 'language': 'Python'}})

    def graph(self):
        result = self.tool(DSL_TOOL, 'Read', {'assetPath': BLUEPRINT, 'scope': 'EventGraph'})
        return result['returnValue']


def remove_fall_event(editor):
    editor.tool(DSL_TOOL, 'Docs', {})
    original = editor.graph()
    text = original['dsl']
    if TICK_HEADER not in text:
        return
    event_start = text.index(TICK_HEADER)
    next_event = re.search(r'(?m)^\(event ', text[event_start + len(TICK_HEADER):])
    if not next_event:
        raise RuntimeError('Expected other preserved Blueprint entries after the fallback tick')
    event_end = event_start + len(TICK_HEADER) + next_event.start()
    old_event = text[event_start:event_end].rstrip()
    expected = (old_event.count('GameplayStatics.OpenLevel') == 1 and '-1000.0' in old_event
                and '`self.K2_GetActorLocation`' in old_event)
    if not expected or text.count('GameplayStatics.OpenLevel') != 2:
        raise RuntimeError('Existing fallback differs; refusing to rewrite the pawn Blueprint')
    editor.tool(DSL_TOOL, 'Edit', {'assetPath': BLUEPRINT, 'scope': 'EventGraph', 'revision': original['revision'],
                                   'edits': [{'oldString': old_event, 'newString': '(event `self.ReceiveTick` :!delete)'}]})
    after = editor.graph()['dsl']
    if TICK_HEADER in after or after.count('GameplayStatics.OpenLevel') != 1 or '(event `Key|R`' not in after:
        raise RuntimeError('Automatic fall reset removal or manual reset preservation failed')


ADD_COMPONENT = f'''
import unreal
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
asset = unreal.load_asset({BLUEPRINT!r})
component_type = unreal.SanctuaryFallRecoveryComponent
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
library = unreal.SubobjectDataBlueprintFunctionLibrary
handles = subobjects.k2_gather_subobject_data_for_blueprint(asset)
known = [library.get_object(library.get_data(handle)) for handle in handles]
existing = [obj for obj in known if isinstance(obj, component_type)]
assert len(existing) <= 1, 'Unexpected duplicate fall recovery components'
if not existing:
    params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=component_type, blueprint_context=asset)
    new_handle, error = subobjects.add_new_subobject(params)
    assert library.is_handle_valid(new_handle), str(error)
assert unreal.BlueprintEditorLibrary.compile_blueprint(asset)
'''


def install(editor, project):
    source = ROOT / '.local/ProductionCheckE462' / BLUEPRINT_FILE
    target = project.parent / BLUEPRINT_FILE
    if hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(target.read_bytes()).digest():
        raise RuntimeError('Refusing to modify a trial pawn that differs from the saved source')
    editor.python(ADD_COMPONENT)
    remove_fall_event(editor)
    saved = editor.python(f"""
import unreal
asset = unreal.load_asset({BLUEPRINT!r})
assert unreal.BlueprintEditorLibrary.compile_blueprint(asset)
assert unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(asset, False)
""")
    print(json.dumps({'project': editor.identity, 'save': saved}))


TEST_SCENE = '''
import unreal
import time

def player():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    return unreal.GameplayStatics.get_player_character(world, 0)

def component(pawn):
    return pawn.get_component_by_class(unreal.SanctuaryFallRecoveryComponent)

def sample(pawn, elapsed):
    loc = pawn.get_actor_location()
    recovery = component(pawn)
    return {
        't': elapsed, 'location_cm': [loc.x, loc.y, loc.z],
        'grounded': pawn.character_movement.is_moving_on_ground(),
        'recoveries': recovery.get_editor_property('recovery_count'),
        'awaiting_release': recovery.get_editor_property('awaiting_movement_release'),
        'used_player_start': recovery.get_editor_property('last_recovery_used_player_start'),
        'recovery_unavailable': recovery.get_editor_property('recovery_unavailable'),
    }

'''


def play_case(editor, case, out_file):
    platform_case = case in ('supported', 'invalid_anchor', 'moving_platform')
    if platform_case:
        px, py = (19000, 0) if case == 'supported' else (-105300, -72500)
        editor.python(f'''
import unreal
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal._recovery_platform = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector({px}, {py}, 500))
unreal._recovery_platform.set_actor_label('Transient fall recovery test platform')
unreal._recovery_platform.set_editor_property('tags', [unreal.Name('SanctuaryRecoverySmokePlatform')])
unreal._recovery_platform.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube.Cube'))
unreal._recovery_platform.static_mesh_component.set_collision_profile_name('BlockAll')
if {case!r} == 'moving_platform':
    unreal._recovery_platform.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
unreal._recovery_platform.set_actor_scale3d(unreal.Vector(3, 4, 1))
''')
    if case == 'no_safe_start':
        editor.python('''
import unreal
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal._recovery_starts = [(actor, actor.get_actor_location()) for actor in actors.get_all_level_actors()
                          if isinstance(actor, unreal.PlayerStart)]
assert unreal._recovery_starts, 'Expected at least one authored PlayerStart'
for index, (actor, _) in enumerate(unreal._recovery_starts):
    actor.set_actor_location(unreal.Vector(-105300 - index * 500, -72500, 1250), False, True)
''')
    editor.python("import unreal; assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor(); "
                  "unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()")
    try:
        time.sleep(5)
        editor.python(TEST_SCENE + f'''
pawn = player()
assert pawn and component(pawn), 'The compiled native component is missing from the spawned pawn'
scenario = {case!r}
if scenario == 'unsupported':
    assert pawn.set_actor_location(unreal.Vector(-105300, -71330, 450), False, True)
elif scenario == 'supported':
    assert pawn.set_actor_location(unreal.Vector(19000, 0, 700), False, True)
elif scenario == 'steep':
    assert pawn.set_actor_location(unreal.Vector(104500, 108000, 12800), False, True)
elif scenario == 'wade':
    assert pawn.set_actor_location(unreal.Vector(-105300, -71200, 450), False, True)
elif scenario in ('invalid_anchor', 'moving_platform'):
    assert pawn.set_actor_location(unreal.Vector(-105300, -72500, 700), False, True)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    platforms = [actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
                 if actor.actor_has_tag(unreal.Name('SanctuaryRecoverySmokePlatform'))]
    assert len(platforms) == 1
    unreal._recovery_pie_platform = platforms[0]
unreal._recovery_pawn = pawn
''')
        if case != 'jump':
            time.sleep(2)
        editor.python(TEST_SCENE + f'''
unreal._recovery_start_time = time.monotonic()
unreal._recovery_frames = []
unreal._recovery_jumped = False
unreal._recovery_removed_support = False
def frame(_):
    p = player()
    if not p or p != unreal._recovery_pawn:
        return
    elapsed = time.monotonic() - unreal._recovery_start_time
    if elapsed >= (8.0 if {case!r} == 'steep' else 5.0):
        return
    unreal._recovery_frames.append(sample(p, elapsed))
    if {case!r} == 'unsupported':
        if 0.30 <= elapsed < 3.60:
            p.add_movement_input(unreal.Vector(0, -1, 0), 1.0, False)
        elif elapsed >= 4.10:
            p.add_movement_input(unreal.Vector(0, 1, 0), 1.0, False)
    elif {case!r} == 'supported' and 0.30 <= elapsed < 2.60:
        p.add_movement_input(unreal.Vector(-1, 0, 0), 1.0, False)
    elif {case!r} == 'steep' and 0.30 <= elapsed < 5.30:
        p.add_movement_input(unreal.Vector(0, 1, 0), 1.0, False)
    elif {case!r} == 'wade' and 0.30 <= elapsed < 1.60:
        p.add_movement_input(unreal.Vector(-1, 0, 0), 1.0, False)
    elif {case!r} in ('invalid_anchor', 'moving_platform') and elapsed >= 0.35 and not unreal._recovery_removed_support:
        unreal._recovery_removed_support = True
        platform = unreal._recovery_pie_platform
        if {case!r} == 'moving_platform':
            platform.add_actor_world_offset(unreal.Vector(150, 0, 0), False, True)
        platform.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    elif {case!r} == 'jump' and 0.30 <= elapsed < 0.45 and not unreal._recovery_jumped:
        p.jump()
        unreal._recovery_jumped = True
    elif {case!r} == 'jump' and 0.45 <= elapsed < 0.55:
        p.stop_jumping()
unreal._recovery_callback = unreal.register_slate_post_tick_callback(frame)
''')
        time.sleep(8.6 if case == 'steep' else 5.6)
        editor.python(f'''
import json
unreal.unregister_slate_post_tick_callback(unreal._recovery_callback)
with open({str(out_file)!r}, 'x', encoding='utf-8') as report:
    json.dump(unreal._recovery_frames, report)
''')
        return json.loads(out_file.read_text(encoding='utf-8'))
    finally:
        editor.python("unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
        time.sleep(1)
        if platform_case:
            editor.python("assert unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(unreal._recovery_platform)")
        if case == 'no_safe_start':
            editor.python("for actor, location in unreal._recovery_starts:\n    actor.set_actor_location(location, False, True)")


def check_case(case, frames):
    if len(frames) < 20:
        raise RuntimeError(f'{case}: only {len(frames)} captured frames')
    if case == 'no_safe_start':
        final_z = [sample['location_cm'][2] for sample in frames[-20:]]
        if (any(frame['grounded'] or frame['recoveries'] for frame in frames) or not frames[-1]['recovery_unavailable']
                or max(final_z) - min(final_z) > 1.0):
            raise RuntimeError('Missing-start case did not stop once without relocating or finding invalid ground')
        return {'frame_count': len(frames), 'unavailable': True, 'ending_recovery_count': 0, 'frozen_actor_z_cm': final_z[-1]}
    if not frames[0]['grounded'] or (case != 'steep' and not frames[-1]['grounded']):
        raise RuntimeError(f'{case}: missing initial ground or ordinary grounded ending ({len(frames)} frames)')
    highest = max(frame['location_cm'][2] for frame in frames)
    lowest = min(frame['location_cm'][2] for frame in frames)
    if case in ('invalid_anchor', 'moving_platform'):
        final = frames[-1]
        if (final['recoveries'] != 1 or not final['used_player_start'] or final['recovery_unavailable']
                or abs(final['location_cm'][0] - 19000) > 300):
            raise RuntimeError('Invalidated or unsupported anchor did not fall back exactly once to the verified authored start')
    elif case == 'unsupported':
        latched = [frame for frame in frames if frame['awaiting_release'] and frame['t'] < 3.60]
        if (not frames[0]['grounded'] or frames[-1]['recoveries'] != 1 or not latched
                or any(frame['recoveries'] != 1 for frame in latched) or frames[-1]['awaiting_release']
                or frames[-1]['location_cm'][1] - latched[-1]['location_cm'][1] < 100):
            raise RuntimeError('Unsupported fall failed one-shot rescue, held-input suppression, or movement resumption')
    elif case == 'wade':
        # The measured capsule half height is 96 cm and the candidate water plane is Z=82.5 cm.
        if (any(frame['recoveries'] or not frame['grounded'] or frame['location_cm'][2] > 178.5 for frame in frames)
                or frames[0]['location_cm'][0] - frames[-1]['location_cm'][0] < 350):
            raise RuntimeError('Wading was interrupted or the test did not cross shallow supported ground')
    elif (any(frame['recoveries'] for frame in frames) or all(frame['grounded'] for frame in frames)
          or highest - lowest < {'jump': 65, 'supported': 250, 'steep': 200}[case]):
        raise RuntimeError(f'{case}: insufficient intentional vertical travel or an unexpected recovery')
    return {'frame_count': len(frames), 'vertical_travel_range_cm': highest - lowest,
            'ending_recovery_count': frames[-1]['recoveries'], 'ended_grounded': frames[-1]['grounded']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'test'))
    parser.add_argument('--project', type=Path, default=Path('.local/FallRecoveryTrial/Sanctuary.uproject'))
    parser.add_argument('--port', type=int, default=8019)
    parser.add_argument('--report', default='RecoveryQA')
    cases = ('jump', 'supported', 'steep', 'unsupported', 'wade', 'invalid_anchor', 'moving_platform', 'no_safe_start')
    parser.add_argument('--case', action='append', choices=cases)
    args = parser.parse_args()
    project = (ROOT / args.project).resolve()
    if project.parent.parent != ROOT / '.local' or not re.fullmatch(r'FallRecoveryTrial[\w-]*', project.parent.name):
        raise RuntimeError('Use a staged disposable FallRecoveryTrial project')
    editor = Editor(project, args.port)
    if args.action == 'install':
        install(editor, project)
        return
    if not re.fullmatch(r'RecoveryQA[\w-]*', args.report):
        raise RuntimeError('Report name must be a local RecoveryQA directory name')
    reports = project.parent / args.report
    reports.mkdir()
    results = {}
    for case in args.case or cases:
        results[case] = check_case(case, play_case(editor, case, reports / f'{case}.json'))
        print(case, results[case], flush=True)
    (reports / 'summary.json').write_text(json.dumps({'project': editor.identity, 'results': results}, indent=2),
                                          encoding='utf-8')


if __name__ == '__main__':
    main()
