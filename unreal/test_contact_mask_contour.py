"""Constrain the unsaved contact-mask trial to a supported contour corridor."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'): raise RuntimeError('Use disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); lib=unreal.MaterialEditingLibrary
texpath='/Game/GeneratedLocal/NOAA/T_ContactMask_ContourTrial'
matpath='/Game/GeneratedLocal/Materials/M_ContactMask_ContourTrial'
if assets.does_asset_exist(texpath) or assets.does_asset_exist(matpath): raise RuntimeError('Trial assets already exist')
task=unreal.AssetImportTask(); task.filename=str(root/'data/derived/water_transition_experiment/contact_mask_contour_trial/contact_mask.png'); task.destination_path='/Game/GeneratedLocal/NOAA'; task.destination_name='T_ContactMask_ContourTrial'; task.automated=True; task.save=False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture=assets.load_asset(texpath)
if not texture: raise RuntimeError('Failed to import guarded contact mask')
texture.set_editor_property('srgb',False); texture.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP); texture.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
material=assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_ContactMask_Trial',matpath)
if not material: raise RuntimeError('Missing previous contact trial')
samples=[n for n in lib.get_material_expressions(material) if isinstance(n,unreal.MaterialExpressionTextureSample) and n.get_editor_property('texture') and n.get_editor_property('texture').get_path_name().startswith('/Game/GeneratedLocal/NOAA/T_ContactMask_Trial.')]
if len(samples)!=1: raise RuntimeError('Unexpected contact sampler count')
samples[0].set_editor_property('texture',texture)
errors=lib.recompile_material(material)
if errors: raise RuntimeError(str(errors))
print('CONTOUR_CONTACT_TRIAL_READY; unsaved')
