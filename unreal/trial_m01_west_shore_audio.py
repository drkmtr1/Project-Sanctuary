"""Align the existing native stereo surf source to the audited wider strand."""

import math
from pathlib import Path
import runpy

import unreal


SUPPORT = runpy.run_path(str(Path(__file__).with_name('trial_m01_shore_audio.py')))


def placement(preset):
    e, n = preset['center']
    x, y = preset['axis']
    point = unreal.Vector(e*100., -n*100., 82.5)
    rotation = unreal.MathLibrary.make_rot_from_z(unreal.Vector(x, -y, 0.))
    return point, rotation


def matches(actor, audio, preset):
    target, _ = placement(preset)
    axis = actor.get_actor_up_vector()
    got = audio.get_editor_property('attenuation_overrides')
    wanted = SUPPORT['native_preset'](preset)
    keys = ('attenuation_shape', 'attenuation_shape_extents', 'distance_algorithm', 'falloff_mode',
            'd_b_attenuation_at_max', 'falloff_distance', 'attenuate', 'spatialize')
    return (audio.get_editor_property('override_attenuation') and audio.get_editor_property('allow_spatialization')
            and (actor.get_actor_location()-target).length() <= .05
            and math.hypot(axis.x-preset['axis'][0], -axis.y-preset['axis'][1]) < .0001
            and abs(axis.z) < .0001
            and all(got.get_editor_property(key) == wanted.get_editor_property(key) for key in keys))


def gain_sampler(audit):
    subsystem = unreal.get_editor_subsystem(unreal.AudioAssetEditorSubsystem)
    profiles = []
    for key in ('prior', 'plan'):
        source = audit[key]
        center, rotation = placement(source)
        transform = unreal.Transform(location=center, rotation=rotation, scale=unreal.Vector(1.,1.,1.))
        profiles.append((SUPPORT['native_preset'](source), transform))

    def gains(e, n, z):
        point = unreal.Vector(e*100., -n*100., z*100.)
        return [20.*math.log10(max(subsystem.get_attenuation_gain_at_location(settings, xform, point), .00001))
                for settings, xform in profiles]
    return gains


def check(project, plan, level, output):
    audit = SUPPORT['read'](plan)
    _, actor, audio = SUPPORT['target'](project)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith(level+'.') or not matches(actor, audio, audit['plan']):
        raise RuntimeError('Expected the isolated map with its native fitted capsule')
    gains = gain_sampler(audit)
    shore = [item['e_n'] for item in audit['west_edge']] + audit['prior']['line']
    coastal = [dict(e=e, n=n, gains=gains(e,n,2.5)) for e,n in shore]
    if any(row['gains'][1] < -1.9 for row in coastal):
        raise RuntimeError('The finite candidate capsule is too weak on a source-supported strand sample')

    def ground(e, n):
        x, y = e*100., -n*100.
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x,y,4000.), unreal.Vector(x,y,-100.),
            unreal.TraceTypeQuery.ECC_VISIBILITY, True, [actor], unreal.DrawDebugTrace.NONE, True)
        data = hit.to_dict() if hit else {}
        if not data.get('blocking_hit') or data['hit_actor'].get_actor_label() not in SUPPORT['GROUND']:
            return None
        feet = data['impact_point'].z / 100.
        if feet < 1.25 or feet > 14.8 or data['impact_normal'].z < .84:
            return None
        old, new = gains(e,n,feet+1.65369)
        return dict(e=e, n=n, feet=feet, prior_db=old, trial_db=new)

    controls = {label:ground(p['e'],p['n']) for label,p in audit['center_controls'].items()}
    if (any(row is None for row in controls.values())
            or any(abs(row['trial_db']-row['prior_db']) > 1.05 for row in controls.values())):
        raise RuntimeError('Central near, mid and inland gain must remain within the declared margin')
    # North offsets sample the verified western beach and cross-shore inland area.
    west = [p for n in range(206,279,2) if (p:=ground(-410., float(n))) is not None]
    near = [p for p in west if p['n'] >= 251. and p['trial_db'] - p['prior_db'] >= 15.]
    inland = [p for p in west if p['n'] <= 232. and p['trial_db'] <= -15.]
    if not near or not inland:
        raise RuntimeError(f'No grounded pair with the intended western gain contrast: {west}')
    shore_pose = min(near, key=lambda row: abs(row['n']-267.))
    inland_pose = min(inland, key=lambda row: abs(row['n']-217.))
    result = dict(case={'near':shore_pose, 'mid':controls['near'], 'inland':inland_pose},
                  central_controls=controls, coast=coastal, west_grounded_transect=west)
    with Path(output).open('x', encoding='utf-8') as stream:
        SUPPORT['json'].dump(result, stream, indent=2)


def install(project, plan, level, output):
    audit = SUPPORT['read'](plan)
    levels, actor, audio = SUPPORT['target'](project)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith(level+'.') or not matches(actor, audio, audit['prior']):
        raise RuntimeError('Start with the original verified central surf source')
    assign(actor, audio, audit['plan'])
    try:
        check(project, plan, level, output)
        if not levels.save_current_level():
            raise RuntimeError('The verified isolated audio placement did not save')
    except Exception:
        assign(actor, audio, audit['prior'])
        raise


def assign(actor, audio, preset):
    point, rotation = placement(preset)
    if not actor.set_actor_location(point, False, True) or not actor.set_actor_rotation(rotation, True):
        raise RuntimeError('Could not place the isolated western surf capsule')
    audio.set_editor_property('attenuation_overrides', SUPPORT['native_preset'](preset))


def inspect(project, plan, level, output):
    check(project, plan, level, output)
