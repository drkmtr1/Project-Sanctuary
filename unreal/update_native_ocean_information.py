"""Add the provisional CUDEM seabed to the existing credits panel."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'):raise RuntimeError('Unexpected project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);ui=unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem)
bp=assets.load_asset('/Game/GeneratedLocal/UI/WBP_Information')
if not bp:raise RuntimeError('Missing information panel')
items=[item.widget for item in ui.get_widgets(bp).widgets if item.widget_name=='Information']
if len(items)!=1:raise RuntimeError('Unexpected information panel')
text=items[0];value=str(text.get_text());old='Islands: NOAA NCEI CUDEM 9428 (local mean sea level).';new='Islands and seabed: NOAA NCEI CUDEM 9428 (local mean sea level).'
if value.count(old)==1:text.set_text(value.replace(old,new))
elif value.count(new)!=1:raise RuntimeError('Unexpected original credit')
if not ui.compile_widget_blueprint(bp) or not assets.save_loaded_asset(bp,False):raise RuntimeError('Cannot save updated information panel')
print('NATIVE_OCEAN_INFORMATION_UPDATED')
