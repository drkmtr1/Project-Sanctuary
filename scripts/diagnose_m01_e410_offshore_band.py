"""Isolate the offshore color band with matched, unsaved E410 controls."""

import argparse
import re
import shutil

import check_m01_e410_water_corner as corner
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_e462_pale_strip import hide, hide_water
from diagnose_m01_west_water_zone import STOCK, control, frame, set_wave, snapshot_zone
import stage_m01_e410_source_apron as saved


ROOT = saved.ROOT
SOURCE = saved.TARGET
TARGET = ROOT / '.local/E410OffshoreBandQA'
OUTPUT = saved.route.REPORTS / 'm01-e410-offshore-band'
LEGACY = 'Ocean plane - datum and material approximation'
BED = 'CUDEM seabed - provisional'
PATCH = 'M01 E410 experimental submerged CUDEM'
FBX = OUTPUT/'submerged-bed/submerged_bed.fbx'
SCENES = ('day', 'morning')
PHASE = 20.
PIXELS = [(u, v) for u in (.008,.03,.06,.10,.14,.18,.22,.26,.30,.38,.48)
          for v in (.48,.52,.55,.58,.61,.64,.67,.70,.73,.76)]


def clone():
    saved.guard()
    expected = saved.west.read_json(saved.OUTPUT/'reopen.json')['maps']
    if (TARGET.parent.resolve() != (ROOT/'.local').resolve()
            or any(p.exists() for p in (TARGET, OUTPUT)) or saved.west.hashes(SOURCE) != expected):
        raise RuntimeError('Expected the exact verified E410 maps and a fresh local test clone')
    TARGET.mkdir()
    OUTPUT.mkdir()
    shutil.copy2(SOURCE/'Sanctuary.uproject', TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder, TARGET/folder, ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    files = saved.central.files(SOURCE)
    if saved.central.files(TARGET) != files:
        raise RuntimeError('The test clone differs from the source')
    saved.west.write_json(OUTPUT/'clone.json', dict(source=str(SOURCE), target=str(TARGET), maps=expected, files=files))


def guard():
    record = saved.west.read_json(OUTPUT/'clone.json')
    if (record['source'] != str(SOURCE) or record['target'] != str(TARGET)
            or any(saved.central.files(path) != record['files'] for path in (SOURCE,TARGET))):
        raise RuntimeError('A source or test asset changed in the no-save control')
    return record


def controls(port, label, scenes):
    original = guard()
    output = OUTPUT/label
    output.mkdir()
    editor = corner.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject', port)
    plans = saved.west.read_json(saved.OUTPUT/'reopen.json')['poses']
    results = {}
    corner.ready(lambda: editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
unreal._m01_west_stock=assets.load_asset({STOCK!r})
assert unreal._m01_west_stock
'''))
    try:
        for scene in scenes:
            corner.ready(lambda: saved.route.load(editor,scene))
            with corner.play_current(editor):
                east,north,z,heading,pitch = plans[scene]['corner']
                fixed_camera(editor,dict(E=east,N=north,feet=z-.96,grid_heading_deg=heading),pitch)
                view = (scene,east,north,heading,pitch)
                before = snapshot_zone(editor,output/f'{scene}-water-before.json')
                if before['world_bounds_m'] != [-600.,1320.,-552.,360.]:
                    raise RuntimeError('Unexpected ocean zone on the test candidate')
                captures = {'baseline': frame(editor,output,f'{scene}-baseline',view,PHASE)}
                corner.PIXELS = PIXELS
                corner.trace(editor,output/f'{scene}-pixel-rays.json')
                for name in ('bed-off','legacy-off','apron-off','native-off','stock-water'):
                    if name=='native-off':
                        selected = hide_water(editor)
                    elif name=='stock-water':
                        selected = control(editor,'stock')
                    else:
                        selected = hide(editor,{'bed-off':BED,'legacy-off':LEGACY,'apron-off':corner.PATCH}[name])
                    with selected:
                        captures[name] = frame(editor,output,f'{scene}-{name}',view,PHASE)
                captures['restored'] = frame(editor,output,f'{scene}-restored',view,PHASE)
                after = snapshot_zone(editor,output/f'{scene}-water-after.json')
                if before != after:
                    raise RuntimeError('Native water settings changed during the control')
                camera = captures['baseline']['snapshot']['camera']
                dims = captures['baseline']['frame']['dimensions_px']
                if any(max(abs(a-b) for a,b in zip(camera,c['snapshot']['camera'])) > .004
                       or c['frame']['dimensions_px'] != dims for c in captures.values()):
                    raise RuntimeError('The paired rendering camera or dimensions moved')
                results[scene] = captures
                print(scene,'same-camera offshore controls completed',flush=True)
    finally:
        guard()
    saved.west.write_json(output/'complete.json',dict(editor=editor.identity,maps=original['maps'],captures=results))


def patch_actor(editor, complete=False, remove=False):
    common = f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
found=[a for a in actors.get_all_level_actors() if a.get_actor_label()=={PATCH!r}]
'''
    if remove:
        corner.ready(lambda: editor.python(common+'''
for actor in found:
    assert actors.destroy_actor(actor)
'''))
        return
    geometry = OUTPUT/'submerged-complete/submerged_bed.fbx' if complete else FBX
    asset_name = 'SubmergedBedComplete' if complete else 'SubmergedBed'
    if not geometry.is_file():
        raise RuntimeError('The verified submerged trial FBX is missing')
    corner.ready(lambda: editor.python(common+f'''
assert not found
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
folder='/Game/GeneratedLocal/M01E410OffshoreQA'
path=folder+{('/'+asset_name)!r}
base,=[a for a in actors.get_all_level_actors() if a.get_actor_label()=={BED!r}]
base_component=base.static_mesh_component
assert base_component.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
mesh=assets.load_asset(path) if assets.does_asset_exist(path) else None
if not mesh:
    task=unreal.AssetImportTask()
    task.filename={str(geometry)!r}
    task.destination_path=folder
    task.destination_name={asset_name!r}
    task.automated=True
    task.save=False
    options=unreal.FbxImportUI()
    options.import_materials=False
    options.import_textures=False
    options.static_mesh_import_data.auto_generate_collision=False
    options.static_mesh_import_data.build_nanite=False
    options.static_mesh_import_data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options=options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=assets.load_asset(path)
assert mesh
new=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0.,0.,0.),unreal.Rotator())
new.set_actor_label({PATCH!r})
c=new.static_mesh_component
c.set_static_mesh(mesh)
c.set_material(0,base_component.get_material(0))
c.set_cast_shadow(base_component.get_editor_property('cast_shadow'))
c.set_collision_profile_name('NoCollision')
c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
new.set_actor_enable_collision(False)
assert c.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION and not new.get_actor_enable_collision()
'''))


def extra_pose(editor,scene,path,complete):
    views = [('west-limit',-429.,262.,26.,-12.),('east-limit',-389.,260.,325.,-13.)]
    if complete:
        views.append(('natural-west',-446.,262.,20.,-13.))
    corner.collision_traces(editor,path,[(e,n) for _,e,n,_,_ in views])
    hits = saved.west.read_json(path)['vertical']
    if not all(h and h['xyz'][2]>1.1 and h['normal_xyz'][2]>.87 for h in hits):
        raise RuntimeError(f'Expected two grounded off-axis viewpoints: {hits}')
    return {f'{scene}-{name}':(scene,e,n,z+.96,heading,pitch)
            for (name,_,_,heading,pitch), hit in zip(views,hits)
            for e,n,z in [hit['xyz']]}


def trial(port,label,scenes,complete):
    protected = guard()
    output = OUTPUT/label
    output.mkdir()
    editor = corner.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)
    plans = saved.west.read_json(saved.OUTPUT/'reopen.json')['poses']
    stable_points = saved.route.probe_plan()+[(e,n) for e in range(-445 if complete else -425,-380,2)
                                             for n in range(265,291,2)]
    results = {}
    for scene in scenes:
        corner.ready(lambda: saved.route.load(editor,scene))
        try:
            patch_actor(editor,complete=complete)
            with corner.play_current(editor):
                poses = {f'{scene}-corner':(scene,*plans[scene]['corner'])}
                poses.update(extra_pose(editor,scene,output/f'{scene}-dry-cameras.json',complete))
                before = snapshot_zone(editor,output/f'{scene}-before.json')
                corner.collision_traces(editor,output/f'{scene}-shown-collision.json',stable_points)
                with hide(editor,PATCH):
                    corner.collision_traces(editor,output/f'{scene}-hidden-collision.json',stable_points)
                if saved.west.read_json(output/f'{scene}-shown-collision.json') != saved.west.read_json(output/f'{scene}-hidden-collision.json'):
                    raise RuntimeError('Render-only submerged trial altered collision')
                for site,pose in poses.items():
                    scene,e,n,z,heading,pitch = pose
                    fixed_camera(editor,dict(E=e,N=n,feet=z-.96,grid_heading_deg=heading),pitch)
                    view = (scene,e,n,heading,pitch)
                    sample_motion = site.endswith(('corner','natural-west'))
                    phases = (7.,20.,33.) if sample_motion else (20.,)
                    shots = {}
                    for phase in phases:
                        with hide(editor,PATCH):
                            old=frame(editor,output,f'{site}-{int(phase)}-baseline',view,phase)
                        new=frame(editor,output,f'{site}-{int(phase)}-candidate',view,phase)
                        dev=max(abs(a-b) for a,b in zip(old['snapshot']['camera'],new['snapshot']['camera']))
                        if dev>.004 or old['frame']['dimensions_px']!=new['frame']['dimensions_px']:
                            raise RuntimeError('The paired offshore trial view moved')
                        shots[str(phase)]=dict(baseline=old,candidate=new)
                    if sample_motion:
                        set_wave(editor,-1.)
                        for variant in ('baseline','candidate'):
                            key=f'{site}-{variant}'
                            corner.motion.VIEWS[key]=view
                            if variant=='baseline':
                                with hide(editor,PATCH):
                                    corner.motion.record(editor,output,key,9.,6.)
                            else:
                                corner.motion.record(editor,output,key,9.,6.)
                            video=saved.west.read_json(output/f'{key}.json')
                            corner.motion.sampled_clip(output/key,video['frames'])
                    results[site]=shots
                    print(site,'matched submerged trial shots complete',flush=True)
                if before!=snapshot_zone(editor,output/f'{scene}-after.json'):
                    raise RuntimeError('Visual-only geometry changed water settings')
        finally:
            patch_actor(editor,remove=True)
            guard()
    saved.west.write_json(output/'complete.json',dict(maps=protected['maps'],results=results,collision_probes=len(stable_points)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone','controls','trial'))
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--run', default='radeon')
    parser.add_argument('--scene', choices=SCENES)
    parser.add_argument('--complete-bed',action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple fresh run label')
    if args.action=='clone':
        clone()
    elif args.action=='controls':
        controls(args.port,args.run,(args.scene,) if args.scene else SCENES)
    else:
        trial(args.port,args.run,(args.scene,) if args.scene else SCENES,args.complete_bed)
