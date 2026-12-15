"""Capture the uninstrumented local Shipping executable from both isolated startup maps."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

import numpy as np

import check_m01_northwest_standalone as standalone


ROOT = standalone.ROOT
REPORT = ROOT / 'reports/local/m01-northwest-shipping'
LEVELS = {'day': 'L_BeachPreview', 'morning': 'L_BeachMorning'}
REQUIRED_CONTENT = ('L_BeachPreview.umap', 'L_BeachMorning.umap', 'SourceClosure.uasset',
                    'RestoredShoreApron.uasset', 'SubmergedBedComplete.uasset',
                    'BP_FirstPersonCharacter.uasset', 'BP_SanctuaryLocationHUD.uasset',
                    'WBP_Information.uasset', 'SeaWaves_Loop.uasset')
RENDER_FLAGS = ('-windowed', '-ForceRes', '-ResX=1920', '-ResY=1080', '-dx12', '-DUMPMOVIE',
                '-unattended', '-NoSplash', '-NoSound', '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0')
FRAME_COUNT = 24
MAX_CAPTURED_FRAMES = 96
MAX_CAPTURE_BYTES = 192 * 1024 * 1024


def verify_archive(build, output):
    archive = Path(build['archive']) / 'Windows'
    game = Path(build['game'])
    digest = standalone.package.digest
    checks = {
        game: 'game_sha256',
        archive / 'Sanctuary.exe': 'bootstrap_sha256',
        archive / 'CREDITS.md': 'credits_sha256',
        game.parent / 'CREDITS.md': 'credits_sha256',
        ROOT / 'docs/PROTOTYPE-CREDITS.md': 'credits_sha256',
    }
    for path, key in checks.items():
        if digest(path) != build[key]:
            raise RuntimeError(f'Unexpected Shipping executable or credits: {path}')

    target = Path(build['project']).parent
    source = Path(build['source'])
    for scene, name in LEVELS.items():
        relative = Path('Content/GeneratedLocal/Maps') / f'{name}.umap'
        expected = build['source_and_staged_maps'][scene]
        if digest(source / relative) != expected or digest(target / relative) != expected:
            raise RuntimeError(f'The verified saved {scene} map changed during Shipping preparation')
    for file in ('DefaultEngine.ini', 'DefaultGame.ini', 'DefaultInput.ini'):
        if digest(source / 'Config' / file) != digest(target / 'Config' / file):
            raise RuntimeError(f'The isolated Shipping project changed its source {file}')

    containers = archive / 'Sanctuary/Content/Paks'
    container = containers / 'Sanctuary-Windows.utoc'
    tool = Path(build['engine']) / 'Engine/Binaries/Win64/UnrealPak.exe'
    catalog = subprocess.run([str(tool), str(container), '-List', '-NoTraceServer'], check=True,
                             capture_output=True, text=True, errors='replace',
                             creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    lines = [line for line in catalog.stdout.splitlines() if any(f'/{name}"' in line for name in REQUIRED_CONTENT)]
    if not all(any(f'/{name}"' in line for line in lines) for name in REQUIRED_CONTENT):
        raise RuntimeError('Both maps, closure, player UI, and credited surf must be present in the Shipping IoStore')
    (output / 'iostore-content.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return game, {path.name: digest(path) for path in containers.iterdir() if path.is_file()}


def bounded_frames(user):
    frames = sorted(user.rglob('MovieFrame*.png'))
    byte_count = sum(frame.stat().st_size for frame in frames)
    if len(frames) > MAX_CAPTURED_FRAMES or byte_count > MAX_CAPTURE_BYTES:
        raise RuntimeError(f'Exceeded the local movie-dump limits at {user}')
    return frames, byte_count


def capture(output, scene, game):
    user = output / 'user'
    config = user / 'Saved/Config/Windows/Engine.ini'
    config.parent.mkdir(parents=True)
    url = f'/Game/GeneratedLocal/Maps/{LEVELS[scene]}'
    config.write_text(f'[/Script/EngineSettings.GameMapsSettings]\nGameDefaultMap={url}\n', encoding='ascii')
    flags = [*RENDER_FLAGS, f'-UserDir={user.as_posix()}/']
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    socket_rows = set()
    samples = 0
    start = time.monotonic()
    with subprocess.Popen([str(game), *flags], cwd=game.parent, startupinfo=startup,
                          creationflags=subprocess.CREATE_NO_WINDOW) as process:
        try:
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f'Shipping game unexpectedly exited with {process.returncode}')
                if time.monotonic() - start >= 45:
                    raise TimeoutError(f'No steady Shipping render from {scene}. See {output}')
                frames, _ = bounded_frames(user)
                if len(frames) >= FRAME_COUNT and samples >= 10:
                    break
                socket_rows.update(standalone.sample_owned_sockets(process.pid))
                samples += 1
                time.sleep(.3)
            socket_rows.update(standalone.sample_owned_sockets(process.pid))
            samples += 1
        finally:
            # DUMPMOVIE has no automatic Shipping frame limit. Stop only this owned QA process.
            if process.poll() is None:
                process.terminate()
    all_frames, captured_bytes = bounded_frames(user)
    chosen = [frames[FRAME_COUNT // 2], frames[FRAME_COUNT - 2]]
    images = []
    rec = []
    for index, frame in enumerate(chosen):
        native = standalone.package.native
        if native.visual.check_png(frame) != [1920, 1080]:
            raise RuntimeError(f'Expected an actual 1920×1080 Shipping frame at {frame}')
        rgb = native.pixels.read_image(frame)
        sample = rgb.reshape(54, 20, 96, 20, 3).mean(axis=(1, 3), dtype=np.float32)
        if float(sample.std()) < 5.:
            raise RuntimeError(f'The Shipping backbuffer is blank: {frame}')
        images.append(sample)
        copy = output / f'frame-{index + 1}.png'
        shutil.copyfile(frame, copy)
        rec.append({'file': copy.name, 'native_frame': str(frame.relative_to(output)),
                    'sha256': standalone.package.digest(copy)})
    status = standalone.socket_observations(sorted(socket_rows))
    evidence = {'expected_configured_map': url, 'pid': process.pid, 'owned_socket_snapshots': samples,
                'observed_socket_rows': sorted(socket_rows), **status, 'frames': rec, 'native_command_flags': flags,
                'sample_duration_s': time.monotonic() - start, 'closed_by_harness': True,
                'native_frame_count': len(all_frames), 'native_capture_bytes': captured_bytes}
    standalone.package.west.write_json(output / 'scene.json', evidence)
    if not status['socket_free_in_samples']:
        raise RuntimeError(f'The Shipping process opened a socket in {scene}. See {output / "scene.json"}')
    return evidence, images


def validate_distinct_scenes(day, morning):
    def distance(first, second):
        # Compare the upper sky, where the day/morning preset differs and moving surf has no effect.
        return float(np.abs(first[:18] - second[:18]).mean())

    in_scene = max(distance(*day), distance(*morning))
    between = min(distance(a, b) for a in day for b in morning)
    if between < 5. or between < in_scene * 3.:
        raise RuntimeError(f'Day/morning render is ambiguous: within={in_scene:.2f}, between={between:.2f}')
    return {'upper_image_within_preset_rgb_delta': in_scene, 'upper_image_between_preset_rgb_delta': between}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', default='release')
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', value) for value in (args.build, args.run)):
        parser.error('Use simple labels for the existing build and unused run name')
    base = REPORT / args.build
    build = json.loads((base / 'build.json').read_text(encoding='utf-8-sig'))
    output = base / args.run
    output.mkdir()
    game, container_hashes = verify_archive(build, output)
    receipts, images = {}, {}
    for scene in LEVELS:
        receipts[scene], images[scene] = capture(output / scene, scene, game)
        print(f'{scene}: isolated Shipping start, 1080p native render, and no sampled process sockets', flush=True)
    comparison = validate_distinct_scenes(**images)
    limits = ('Captured exact Shipping game render target with the native movie-dump flag and per-run map settings. '
              'No gameplay input, audio, delivered FPS, or disconnected-adapter test. Socket observations are sampled.')
    standalone.package.west.write_json(output / 'verified.json', {'startup_and_render_passed': True,
        'game_sha256': build['game_sha256'], 'content_sha256': container_hashes,
        'scenes': receipts, 'comparison': comparison,
        'limitations': limits})


if __name__ == '__main__':
    main()
