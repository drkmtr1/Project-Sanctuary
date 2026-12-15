"""Recheck the historical E216 phases in current and legacy steepness in one unsaved PIE world."""

import argparse
import re
import time

import capture_m01_waterline_motion as motion


def apply_legacy(editor):
    editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean, = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.WaterBodyOcean)
          if a.get_actor_label() == 'Native ocean - provisional']
original = ocean.get_editor_property('water_waves')
source = original.get_editor_property('gerstner_wave_generator')
waves = unreal.GerstnerWaterWaves(outer=ocean)
generator = unreal.GerstnerWaterWaveGeneratorSimple(outer=waves)
for key in ('num_waves', 'min_wavelength', 'max_wavelength', 'min_amplitude', 'max_amplitude'):
    generator.set_editor_property(key, source.get_editor_property(key))
generator.set_editor_property('small_wave_steepness', .4)
generator.set_editor_property('large_wave_steepness', .2)
waves.set_editor_property('gerstner_wave_generator', generator)
old, new = [data.get_editor_property('gerstner_waves') for data in (original, waves)]
assert len(old)==len(new)==4
for index, (before, after) in enumerate(zip(old, new)):
    for key in ('amplitude', 'wave_length'):
        assert abs(before.get_editor_property(key)-after.get_editor_property(key)) < .0001
    assert (before.get_editor_property('direction')-after.get_editor_property('direction')).length() < .0001
    assert abs(before.get_editor_property('steepness')-.05) < .0001
    assert abs(after.get_editor_property('steepness')-(.2 + index*.05)) < .0001
unreal._m01_phase_control = ocean,original
ocean.set_water_waves(waves)
''')


def grab_phase(editor, output, view, variant, phase):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime {phase}')
''')
    time.sleep(2.)
    path = output / f'{variant}-{int(phase):02d}'
    measured = motion.snapshot(editor, path.with_suffix('.json'), view, phase)
    motion.capture(editor, measured['world_path'], path.with_suffix('.png'))
    print(path, flush=True)


def shadow_control(editor, output, view):
    editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sun, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.DirectionalLight)
light = sun.get_component_by_class(unreal.DirectionalLightComponent)
assert light.get_editor_property('cast_shadows')
unreal._m01_shadow_control = light
light.set_cast_shadows(False)
''')
    try:
        grab_phase(editor, output, view, 'legacy-no-sun-shadow', 20.)
    finally:
        editor.python('''
import unreal
unreal._m01_shadow_control.set_cast_shadows(True)
del unreal._m01_shadow_control
''')
    grab_phase(editor, output, view, 'legacy-restored-sun-shadow', 20.)


def phase_images(editor, output, compare_shadows):
    view = motion.VIEWS['contact-e216']
    motion.camera_and_waves(editor, output, 'contact-e216', view)
    for variant in ['saved', 'legacy-control', 'restored']:
        if variant == 'legacy-control':
            apply_legacy(editor)
        elif variant == 'restored':
            editor.python('''
import unreal
ocean, original = unreal._m01_phase_control
ocean.set_water_waves(original)
del unreal._m01_phase_control
''')
        for phase in [6., 20.]:
            grab_phase(editor, output, view, variant, phase)
        if variant == 'legacy-control' and compare_shadows:
            shadow_control(editor, output, view)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--shadow-control', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a unique simple run label')
    expected = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('The verified Daylight50 maps are required')
    output = motion.REPORTS / f'm01-waterline-phase-{args.run}'
    output.mkdir()
    editor = motion.Editor(motion.TARGET / 'Sanctuary.uproject', args.port)
    with motion.play(editor, 'day'):
        phase_images(editor, output, args.shadow_control)
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('A saved map changed during the phase trial')
    motion.write_json(output / 'complete.json', {'saved_maps': expected, 'editor': editor.identity})


if __name__ == '__main__':
    main()
