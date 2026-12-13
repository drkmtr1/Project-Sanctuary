"""Create and save the reviewed, approximate shoreline foam material.

Run after the original ocean actor exists. The guide is a visual aid with mixed
source datums; it is not a shoreline survey or water classification.
"""
from pathlib import Path
import unreal

def create_artistic_foam(root):
    root=Path(root); project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
    if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'): raise RuntimeError('Unexpected project')
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    water=[a for a in actors.get_all_level_actors() if a.get_actor_label()=='Ocean plane - datum and material approximation']
    if len(water)!=1 or not water[0].static_mesh_component.get_material(0): raise RuntimeError('Expected one ocean material')
    base_path=water[0].static_mesh_component.get_material(0).get_path_name().split('.',1)[0]
    if base_path not in ('/Game/GeneratedLocal/Materials/M_Water_WavePreview','/Game/GeneratedLocal/Materials/M_Water_Subtle'):
        raise RuntimeError('Unexpected water material '+base_path)
    paths=['/Game/GeneratedLocal/Materials/M_ArtisticFoam_Provisional','/Game/GeneratedLocal/NOAA/T_ArtisticFoam_GuideInitial','/Game/GeneratedLocal/NOAA/T_FoamNoise_Provisional','/Game/GeneratedLocal/NOAA/T_AmbientCGFoam_Provisional','/Game/GeneratedLocal/NOAA/T_ArtisticFoam_GuideExtended']
    if any(assets.does_asset_exist(path) for path in paths): raise RuntimeError('Refusing to overwrite foam assets')
    for relative in ('data/derived/noaa_cudem_9428/artistic_foam_mask.png','data/derived/noaa_cudem_9428/artistic_foam_mask.json','data/derived/noaa_cudem_9428/foam_noise_experiment.png','data/raw/ambientcg_foam001/Foam001_1K-JPG_Opacity.jpg','data/derived/noaa_cudem_9428/artistic_foam_extended.png','data/derived/noaa_cudem_9428/artistic_foam_extended.json'):
        if not (root/relative).is_file(): raise RuntimeError('Missing foam input '+relative)
    replacements={'M_ArtisticFoam_Experiment':'M_ArtisticFoam_Provisional','T_ArtisticFoam_Experiment':'T_ArtisticFoam_GuideInitial','T_FoamNoise_Experiment':'T_FoamNoise_Provisional','T_AmbientCGFoam_Experiment':'T_AmbientCGFoam_Provisional','T_ArtisticFoam_Extended':'T_ArtisticFoam_GuideExtended'}
    for name in ('test_artistic_foam.py','test_foam_breakup.py','test_foam_finer.py','test_foam_texture.py','test_foam_tune.py','test_foam_wave_bands.py','test_extended_foam_guide.py'):
        path=root/'unreal'/name; source=path.read_text(encoding='utf-8')
        guard="if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):"
        if guard not in source: raise RuntimeError('Unexpected trial guard in '+name)
        source=source.replace(guard,'if False:')
        source=source.replace('/Game/GeneratedLocal/Materials/M_Water_WavePreview',base_path)
        for old,new in replacements.items(): source=source.replace(old,new)
        exec(compile(source,str(path),'exec'),{'__file__':str(path)})
    for path in paths:
        asset=assets.load_asset(path)
        if not asset or not assets.save_loaded_asset(asset,False): raise RuntimeError('Could not save '+path)
    material=assets.load_asset(paths[0])
    print('ARTISTIC_FOAM_PROVISIONAL_SAVED')
    return material
