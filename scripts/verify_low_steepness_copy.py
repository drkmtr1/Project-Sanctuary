"""Reopen the disposable maps and verify the saved native-water candidate."""
from pathlib import Path
import json,sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
main='--main' in sys.argv
project='unreal/Sanctuary/Sanctuary.uproject' if main else '.local/ProductionCheckE462/Sanctuary.uproject'
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject',project))
state=ROOT/'reports/local/low-steepness-saved-state.json';out={}
for level in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
 execute("""import json,unreal
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional')
waves=a.get_editor_property('water_waves').get_editor_property('gerstner_waves')
open(STATE,'w').write(json.dumps({'material':a.get_water_body_component().get_water_material().get_path_name(),'waves':[{'amplitude':q.get_editor_property('amplitude'),'wavelength':q.get_editor_property('wave_length'),'steepness':q.get_editor_property('steepness')} for q in waves]}))
""".replace('STATE',repr(str(state))))
 row=json.loads(state.read_text());assert '/Water/Materials/WaterSurface/Water_Material_Ocean' in row['material'];assert len(row['waves'])==4;assert all(abs(q['steepness']-.05)<1e-5 for q in row['waves']);out[level]=row;print('VERIFIED',level,flush=True)
(ROOT/('reports/local/low-steepness-main-verification.json' if main else 'reports/local/low-steepness-saved-verification.json')).write_text(json.dumps(out,indent=2))
