"""Save low-steepness native water in a disposable copy or backed-up main."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
copy=(root/'.local/ProductionCheckE462').resolve();main=(root/'unreal/Sanctuary').resolve()
if project not in (copy,main):raise RuntimeError('Unexpected project')
if project==main:
 backup=root/'.local/backups/low-steepness-main-before'
 if not all((backup/(name+'.umap')).is_file() for name in ('L_BeachPreview','L_BeachMorning')):raise RuntimeError('Main-map backup required')
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for level in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Map load failed')
 found=[a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional']
 if len(found)!=1:raise RuntimeError('Unexpected ocean count')
 a=found[0];old=a.get_editor_property('water_waves').get_editor_property('gerstner_waves')
 w=unreal.GerstnerWaterWaves(outer=a);g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w)
 for key,val in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.),('small_wave_steepness',0.05),('large_wave_steepness',0.05)]:g.set_editor_property(key,val)
 w.set_editor_property('gerstner_wave_generator',g)
 new=w.get_editor_property('gerstner_waves')
 if len(old)!=4 or len(new)!=4:raise RuntimeError('Unexpected wave count')
 for x,y in zip(old,new):
  for key in ('amplitude','wave_length'):
   if abs(x.get_editor_property(key)-y.get_editor_property(key))>1e-4:raise RuntimeError('Unexpected source '+key)
  if (x.get_editor_property('direction')-y.get_editor_property('direction')).length()>1e-4:raise RuntimeError('Unexpected source wave direction')
 a.set_water_waves(w);body=a.get_water_body_component();stock=unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean')
 if not stock:raise RuntimeError('Stock water missing')
 body.set_water_material(stock);body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
 if not levels.save_current_level():raise RuntimeError('Map save failed')
 print('LOW_STEEPNESS_COPY_SAVED',level)
