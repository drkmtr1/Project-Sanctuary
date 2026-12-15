"""Clone the exact current Northwest Shore maps and content for an ocean optics trial."""

import shutil

import check_m01_packaged_northwest_shoreline as northwest


ROOT = northwest.ROOT
SOURCE = northwest.TARGET
TARGET = ROOT / '.local/FallRecoveryTrialM01OceanOptics'
REPORT = ROOT / 'reports/local/m01-ocean-optics'


def stage():
    northwest.identity()
    shipping = northwest.west.read_json(ROOT / 'reports/local/m01-northwest-shipping/release/build.json')
    maps = northwest.west.hashes(SOURCE)
    if maps != shipping['source_and_staged_maps']:
        raise RuntimeError('The staged Development maps must match the saved Shipping sources')
    if TARGET.exists() or (REPORT / 'clone.json').exists():
        raise FileExistsError('The isolated ocean optics project already exists')
    original = northwest.stage.central.files(SOURCE)
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Build', 'Config', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder, ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    if northwest.stage.central.files(TARGET) != original:
        raise RuntimeError('A copied map, asset, or config differs from the verified source')
    REPORT.mkdir(parents=True, exist_ok=True)
    northwest.west.write_json(REPORT / 'clone.json', {'source': str(SOURCE), 'target': str(TARGET), 'maps': maps,
                                                    'content_and_config': original})


if __name__ == '__main__':
    stage()
