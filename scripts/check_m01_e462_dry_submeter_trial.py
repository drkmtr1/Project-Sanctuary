"""Render the E462 dry sub-meter refinement while keeping the installed collision active."""

import argparse
from contextlib import contextmanager
import json
import re
import time

import numpy as np

from analyze_m01_waterline_motion import REGIONS, frame_scores, strongest
import capture_m01_waterline_motion as motion
import check_m01_daylight_route as daylight
import check_m01_dry_wedge_lighting as wedge
import check_m01_e462_wet_sand as prior
from stage_m01_daylight_50 import immutable_content


SOURCE_FOLDER = daylight.qa.ROOT / 'data/derived/noaa_m01_e462_dry_submeter_trial'
LABEL = 'SM_Coast_1m_Provisional'
ORIGINAL = '/Game/GeneratedLocal/NOAA/Trial_CoastLipsCombined.Trial_CoastLipsCombined'
REPLACEMENT = 'M01 E462 submeter renderer'


def verify_source():
    audit = json.loads((SOURCE_FOLDER/'audit.json').read_text(encoding='utf-8'))
    exported = json.loads((SOURCE_FOLDER/'export.json').read_text(encoding='utf-8'))
    if audit['status'] != 'passed numerical guards':
        raise RuntimeError('Expected verified terrain refinement')
    for name,item in exported.items():
        if motion.digest(SOURCE_FOLDER/f'{name}.fbx') != item['sha256']:
            raise RuntimeError(f'FBX no longer matches its export receipt: {name}')
    return audit, exported


def prepare_replacement(editor, tag):
    editor.python(f'''
import unreal
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
source, = [a for a in actors.get_all_level_actors() if a.get_actor_label()=={LABEL!r}]
c = source.static_mesh_component
original = c.get_editor_property('static_mesh')
assert original.get_path_name() == {ORIGINAL!r}
assert c.get_num_materials() == 1
assert not any(a.get_actor_label()=={REPLACEMENT!r} for a in actors.get_all_level_actors())
options = unreal.FbxImportUI()
options.import_materials = False
options.import_textures = False
options.static_mesh_import_data.auto_generate_collision = False
options.static_mesh_import_data.build_nanite = original.get_editor_property('nanite_settings').get_editor_property('enabled')
options.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
unreal._m01_e462_variants = {{}}
for variant, name in [('coplanar','Coplanar'),('dry-detail','DryDetail')]:
    path = f'/Game/GeneratedLocal/M01E462NormalQA/E462{{name}}_{tag}'
    assert not assets.does_asset_exist(path)
    task = unreal.AssetImportTask()
    task.filename = {str(SOURCE_FOLDER)!r} + '/' + variant + '.fbx'
    task.destination_path = '/Game/GeneratedLocal/M01E462NormalQA'
    task.destination_name = f'E462{{name}}_{tag}'
    task.automated = True
    task.save = False
    task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    loaded = assets.load_asset(path)
    assert loaded
    unreal._m01_e462_variants[variant] = loaded
copy = actors.spawn_actor_from_class(unreal.StaticMeshActor,source.get_actor_location(),source.get_actor_rotation())
assert copy
copy.set_actor_label({REPLACEMENT!r})
copy.set_actor_scale3d(source.get_actor_scale3d())
copy.set_actor_enable_collision(False)
v = copy.static_mesh_component
v.set_visibility(False)
v.set_static_mesh(unreal._m01_e462_variants['coplanar'])
v.set_material(0,c.get_material(0))
v.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
v.set_cast_shadow(c.get_editor_property('cast_shadow'))
assert not v.get_editor_property('visible')
''')


@contextmanager
def display_variant(editor, mode):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor)
source, = [a for a in actors if a.get_actor_label()=={LABEL!r}]
replacement, = [a for a in actors if a.get_actor_label()=={REPLACEMENT!r}]
old, new = source.static_mesh_component, replacement.static_mesh_component
collision_before = old.get_collision_enabled()
assert old.get_editor_property('static_mesh').get_path_name()=={ORIGINAL!r}
assert new.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION and not replacement.get_actor_enable_collision()
mode = {mode!r}
if mode != 'baseline':
    new.set_static_mesh(unreal._m01_e462_variants[mode])
    new.set_material(0,old.get_material(0))
new.set_visibility(mode != 'baseline')
old.set_visibility(mode == 'baseline')
assert old.get_collision_enabled()==collision_before
unreal._m01_e462_active = old,new,collision_before
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
old,new,collision = unreal._m01_e462_active
new.set_visibility(False)
old.set_visibility(True)
assert old.get_collision_enabled()==collision and new.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
del unreal._m01_e462_active
''')


def stills(editor, output, mode, resumed=False):
    cameras = [('owner', motion.VIEWS['e462-east']), ('near', prior.CLOSE_VIEW)]
    for camera, view in cameras:
        motion.camera_and_waves(editor, output, f'{mode}-{camera}', view)
        for phase in [20.] if resumed or camera == 'near' else [6.,20.,32.]:
            prior.set_phase(editor, phase)
            time.sleep(2.)
            tag = f'{mode}-{camera}-{int(phase):02d}'
            pose = motion.snapshot(editor, output/f'{tag}.json', view, phase)
            motion.capture(editor,pose['world_path'],output/f'{tag}.png')
            print(tag,flush=True)


def compare_collision(baseline, trial):
    first = [i for i,row in enumerate(baseline['vertical']) if row]
    second = [i for i,row in enumerate(trial['vertical']) if row]
    if first != second or len(first) < 60:
        raise RuntimeError('Original collision coverage changed while switching the renderer')
    return daylight.compare_probes(*[{'vertical':[item['vertical'][i] for i in first]}
                                    for item in (baseline,trial)])


def warm_mask(image):
    red,green,blue = np.moveaxis(image.astype(np.int16),-1,0)
    return (red > 100) & (red >= green-2) & (red-blue >= 10)


def review_rendered(output):
    views = {}
    for camera, phases, region in [
        ('owner',[6,20,32],(slice(187,205),slice(362,574))),
        ('near',[20],(slice(155,260),slice(200,800))),
    ]:
        for phase in phases:
            identifier = f'{camera}-{phase:02d}'
            baseline = wedge.read_image(output/f'baseline-{identifier}.png')[region]
            warm_base = warm_mask(baseline)
            luma_base = wedge.luma(baseline)
            comparison = {}
            for variant in ['coplanar','dry-detail'] + (['restored'] if phase == 20 else []):
                candidate = wedge.read_image(output/f'{variant}-{identifier}.png')[region]
                warm_test = warm_mask(candidate)
                delta = wedge.luma(candidate)-luma_base
                comparison[variant] = {
                    'warm_mask_intersection_over_union': float((warm_base & warm_test).sum() / (warm_base | warm_test).sum()),
                    'warm_pixels_before_after': [int(warm_base.sum()),int(warm_test.sum())],
                    'mean_absolute_luma_change': float(np.abs(delta).mean()),
                    'p95_absolute_luma_change': float(np.percentile(np.abs(delta),95)),
                }
            views[identifier] = comparison
    motion_report = {}
    for variant in ['baseline','dry-detail']:
        root = output/f'{variant}-motion'
        direct = root/'e462-east'
        evidence = json.loads((root/'e462-east.json').read_text(encoding='utf-8'))
        rows = frame_scores(direct,evidence['frames'],REGIONS['e462-east'])
        out = root/'analysis'
        out.mkdir()
        peaks = strongest(rows,out,direct)
        motion.sampled_clip(direct,evidence['frames'])
        motion_report[variant] = {'frames':len(rows), 'world_seconds':evidence['sampled_seconds'],
                                  'maximum_sample_gap_seconds':evidence['max_frame_gap_s'],
                                  'scores':{name:row['maximum'] for name,row in peaks.items()}}
    motion.write_json(output/'visual-checks.json',dict(matched_warm_strip_views=views,motion=motion_report,
        limitation='Color segmentation is a repeatable inspection aid, not a measurement of shoreline position.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--analyze-only', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+', args.run):
        parser.error('Use a unique simple label')
    output = motion.REPORTS / f'm01-e462-submeter-{args.run}'
    if args.analyze_only:
        review_rendered(output)
        return
    audit, exported = verify_source()
    map_hashes = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
    content = immutable_content(motion.TARGET)
    if motion.hashes(motion.TARGET) != map_hashes:
        raise RuntimeError('Expected the verified Daylight50 maps')
    output.mkdir()
    editor = motion.Editor(motion.TARGET/'Sanctuary.uproject',args.port)
    motion.load(editor,'day')
    prepare_replacement(editor,args.run)
    collision = {}
    walk = {}
    with wedge.play_in_editor(editor):
        for variant in ['baseline','coplanar','dry-detail']:
            with display_variant(editor, variant):
                collision[variant] = prior.collision(editor, output/f'{variant}-collision.json')
                if variant != 'coplanar':
                    walk[variant] = prior.walk(editor,output,variant)
                stills(editor,output,variant)
                if variant != 'coplanar':
                    sample_output = output/f'{variant}-motion'
                    sample_output.mkdir()
                    motion.camera_and_waves(editor,sample_output,'e462-east',motion.VIEWS['e462-east'])
                    motion.record(editor,sample_output,'e462-east',8.,8.)
        stills(editor,output,'restored',resumed=True)
    editor.python(f'''
import unreal
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
replacement, = [actor for actor in sub.get_all_level_actors() if actor.get_actor_label()=={REPLACEMENT!r}]
assert sub.destroy_actor(replacement)
del unreal._m01_e462_variants
''')
    if motion.hashes(motion.TARGET) != map_hashes or immutable_content(motion.TARGET) != content:
        raise RuntimeError('The unsaved renderer trial wrote project files')
    checks = {key: compare_collision(collision['baseline'],value) for key,value in collision.items() if key!='baseline'}
    motion.write_json(output/'complete.json',dict(map_hashes=map_hashes, editor=editor.identity,collision=checks,
        walk=walk,variant_triangles={key:row['faces'] for key,row in exported.items()},numerical_source=audit['parent_source']))


if __name__ == '__main__':
    main()
