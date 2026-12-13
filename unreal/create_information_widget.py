"""Create the in-game controls and attribution panel using UE's UMG editor API."""
import unreal


def create_information_widget():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    ui = unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem)
    path = '/Game/GeneratedLocal/UI/WBP_Information'
    if assets.does_asset_exist(path):
        raise RuntimeError('Refusing to overwrite ' + path)
    bp = ui.create_widget_blueprint('/Game/GeneratedLocal/UI', 'WBP_Information', unreal.UserWidget)
    if not bp:
        raise RuntimeError('Could not create the information widget')
    root = ui.create_and_add_widget(bp, unreal.Border, 'Backdrop').widget
    root.set_brush_color(unreal.LinearColor(0.015, 0.025, 0.035, 0.92))
    root.set_padding(unreal.Margin(64, 48, 64, 48))
    root.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    root.set_vertical_alignment(unreal.VerticalAlignment.V_ALIGN_TOP)
    text = ui.create_and_add_widget(bp, unreal.TextBlock, 'Information', root).widget
    text.set_text(
        'PROJECT SANCTUARY\n\n'
        'WASD  Move     Mouse  Look     Shift  Sprint toggle\n'
        'R  Reset     Escape  Pause     Q  Quit     I  Close this panel\n'
        'Arrow keys  Look (keyboard fallback)\n'
        'L  Lanikai viewpoint (approximate)\n\n'
        'This is a local prototype. Terrain, water and vegetation are approximate.\n\n'
        'SOURCES\n'
        'Terrain: NOAA / USGS Hawaii lidar 10335 (NAVD88 GEOID12B).\n'
        'Islands and seabed: NOAA NCEI CUDEM 9428 (local mean sea level).\n'
        'Sand, grass, trees, table and foam: Poly Haven / ambientCG, CC0.\n'
        'Palms: Nature Palm Kit, Free Game 3D Assets, CC0.\n'
        'Park guide: NOAA C-CAP 2021; OpenStreetMap contributors, ODbL.\n'
        'OpenStreetMap data: openstreetmap.org/copyright\n'
        'Surf: Sea waves.wav by Ganesh Mohan T, CC BY-SA 4.0; shortened and crossfaded.\n'
        'Source: commons.wikimedia.org/wiki/File:Sea_waves.wav\n'
        'Engine and template: Unreal Engine, Epic Games.\n\n'
        'See CREDITS.md beside the executable for details and links.'
    )
    text.set_auto_wrap_text(True)
    text.set_font_size(16)
    if not ui.compile_widget_blueprint(bp):
        raise RuntimeError('Information widget failed to compile')
    if not assets.save_loaded_asset(bp, False):
        raise RuntimeError('Could not save information widget')
    return bp


if __name__ == '__main__':
    print('INFORMATION_WIDGET_CREATED', create_information_widget().get_path_name())
