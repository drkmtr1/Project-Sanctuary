"""Apply and inspect one native distance-attenuated stereo surf source."""

import json
import math
from pathlib import Path

import unreal


LOOP = '/Game/ThirdPartyLocal/Commons/SeaWaves_Loop.SeaWaves_Loop'
ACTOR = 'Generic sea ambience - CC BY-SA 4.0'
GROUND = {'SM_Beach_5m_Cutout', 'SM_Shore_1m_Provisional'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def target(project):
    assert Path(unreal.SystemLibrary.get_project_directory()).resolve() == Path(project).resolve()
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    assert not levels.is_in_play_in_editor()
    api = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor, = (item for item in api.get_all_level_actors() if item.get_actor_label() == ACTOR)
    audio, = actor.get_components_by_class(unreal.AudioComponent)
    sound = audio.get_editor_property('sound')
    if (sound.get_path_name() != LOOP or not sound.get_editor_property('looping')
            or sound.get_editor_property('attenuation_settings') is not None
            or abs(audio.get_editor_property('volume_multiplier') - .35) > .001
            or not audio.get_editor_property('auto_activate')):
        raise RuntimeError('The existing credited loop and gain are required')
    return levels, actor, audio


def native_preset(plan):
    settings = unreal.SoundAttenuationSettings()
    settings.set_editor_properties(dict(
        attenuation_shape=unreal.AttenuationShape.CAPSULE,
        attenuation_shape_extents=unreal.Vector(plan['total_half_length_m']*100., plan['radius_m']*100., 0.),
        distance_algorithm=unreal.AttenuationDistanceModel.NATURAL_SOUND,
        falloff_mode=unreal.NaturalSoundFalloffMode.HOLD,
        d_b_attenuation_at_max=plan['floor_db'],
        falloff_distance=plan['falloff_m']*100.,
        attenuate=True,
        spatialize=False,
    ))
    return settings


def apply(project, source):
    _, actor, audio = target(project)
    plan = read(source)
    if audio.get_editor_property('override_attenuation') or actor.get_actor_location().length() > .05:
        raise RuntimeError('Expected the original one-loop emitter before applying the distance trial')
    settings = native_preset(plan)
    east, north = plan['axis']
    rotation = unreal.MathLibrary.make_rot_from_z(unreal.Vector(east, -north, 0.))
    e, n = plan['center']
    if not actor.set_actor_location(unreal.Vector(e * 100., -n * 100., 82.5), False, True):
        raise RuntimeError('Could not position the isolated surf capsule')
    if not actor.set_actor_rotation(rotation, True):
        raise RuntimeError('Could not align the isolated surf capsule')
    audio.set_editor_properties(dict(allow_spatialization=True, override_attenuation=True,
                                    attenuation_overrides=settings))


def inspect(project, source, output):
    _, actor, audio = target(project)
    plan = read(source)
    actual = audio.get_editor_property('attenuation_overrides')
    expected = native_preset(plan)
    keys = ('attenuation_shape', 'attenuation_shape_extents', 'distance_algorithm', 'falloff_mode',
            'd_b_attenuation_at_max', 'falloff_distance', 'attenuate', 'spatialize')
    if (not audio.get_editor_property('allow_spatialization') or not audio.get_editor_property('override_attenuation')
            or any(actual.get_editor_property(key) != expected.get_editor_property(key) for key in keys)):
        raise RuntimeError('Saved audio attenuation differs from the intended native preset')
    subsystem = unreal.get_editor_subsystem(unreal.AudioAssetEditorSubsystem)
    transform = actor.get_actor_transform()
    location = actor.get_actor_location()
    measured_axis = actor.get_actor_up_vector()
    if (math.hypot(location.x/100. - plan['center'][0], -location.y/100. - plan['center'][1]) > .001
            or math.hypot(measured_axis.x - plan['axis'][0], -measured_axis.y - plan['axis'][1]) > .0001):
        raise RuntimeError('The attenuation capsule center or axis drifted')
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    transect = []
    for n in range(-58, -167, -4):
        x, y = 26700., -n * 100.
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 4000.), unreal.Vector(x, y, -100.),
            unreal.TraceTypeQuery.ECC_VISIBILITY, True, [actor], unreal.DrawDebugTrace.NONE, True)
        data = hit.to_dict() if hit else {}
        if not data.get('blocking_hit') or data['hit_actor'].get_actor_label() not in GROUND:
            continue
        feet = data['impact_point'].z / 100.
        gain = subsystem.get_attenuation_gain_at_location(actual, transform, unreal.Vector(x, y, (feet + 1.65369)*100.))
        transect.append(dict(e=267, n=n, feet=feet, gain=gain, db=20.*math.log10(max(gain,.00001)),
                            normal_z=data['impact_normal'].z))
    safe = [row for row in transect if row['normal_z'] >= .84 and 1.25 < row['feet'] < 14.8]
    near = next(row for row in safe if row['gain'] >= .9)
    mid = min((row for row in safe if .24 <= row['gain'] <= .70), key=lambda row: abs(row['gain'] - .5))
    inland = next(row for row in safe if .075 <= row['gain'] <= .16)
    if not near['n'] > mid['n'] > inland['n'] or any(a['gain'] < b['gain'] - .012 for a, b in zip(safe, safe[1:])):
        raise RuntimeError('Expected an ordered, grounded transect with smooth shore-to-inland attenuation')
    checkpoints = []
    for e, n in plan['line']:
        gain = subsystem.get_attenuation_gain_at_location(actual, transform, unreal.Vector(e*100., -n*100., 250.))
        checkpoints.append(dict(e=e, n=n, gain=gain))
    if min(row['gain'] for row in checkpoints) < .8:
        raise RuntimeError('The fitted capsule is too weak along part of the source-supported strand')
    with Path(output).open('x', encoding='utf-8') as stream:
        json.dump(dict(sound=LOOP, duration_s=19.88, component_gain=.35,
            case={'near':near, 'mid':mid, 'inland':inland}, transect=transect, shoreline=checkpoints), stream, indent=2)
