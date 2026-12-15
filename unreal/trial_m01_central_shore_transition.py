"""Build temporary damp sand and Single Layer Water foam graphs in FineSandEV020."""

from pathlib import Path
import unreal


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / '.local/FallRecoveryTrialV2Daylight50FineSandEV020'
if globals().get('SAVED_SHORELINE_CLONE', False):
    PROJECT = PROJECT.with_name(PROJECT.name + 'CentralShore')
if Path(unreal.SystemLibrary.get_project_directory()).resolve() != PROJECT.resolve():
    raise RuntimeError('Only the isolated FineSandEV020 copy can host these temporary materials')
if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
    raise RuntimeError('Create these cloned asset graphs outside play')

ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
LIB = unreal.MaterialEditingLibrary
DESTINATION = '/Game/GeneratedLocal/M01ShoreTransitionQA'
TAG = globals().get('RUN_TAG','surf')
GUIDS = {
    'BaseColor': (0x69B8D336, 0x16ED4D49, 0x9AA49729, 0x2F050F7A),
    'Roughness': (0xD1DD967C, 0x4CAD47D3, 0x9E6346FB, 0x08ECF210),
    'Opacity': (0xB8F50FBA, 0x2A754EC1, 0x9EF672CF, 0xEB27BF51),
}
FOAM = '''
float seconds = lerp(TestClock, LiveClock, LiveWeight);
float along = 0.07 * sin(dot(Position.xy, float2(0.0011, 0.00076)));
along += 0.035 * sin(dot(Position.xy, float2(0.0023, -0.0011)));
float pulse = frac(seconds / 5.8 + along);
float front = lerp(4.6, 0.45, pulse);
float distance = abs(Gate.g * 10.0 - front + 0.65 * (TextureGrain - 0.5));
float crestWidth = 1.0 - smoothstep(0.18, 0.89, distance);
float life = smoothstep(0.06, 0.23, pulse) * (1.0 - smoothstep(0.65, 0.97, pulse));
float breakup = smoothstep(0.25, 0.68, TextureGrain);
return saturate(0.74 * Gate.r * crestWidth * life * breakup);
'''


def node(material, expression, x, y, **properties):
    expression_type = getattr(unreal, 'MaterialExpression' + expression)
    expression = LIB.create_material_expression(material, expression_type, x, y)
    if not expression:
        raise RuntimeError(f'Cannot add {expression_type}')
    for name, value in properties.items():
        expression.set_editor_property(name, value)
    return expression


def connect(source, target, channel='', input_name=''):
    if not LIB.connect_material_expressions(source, channel, target, input_name):
        raise RuntimeError(f'Material link failed: {channel} to {input_name}')


def duplicate(path, name):
    destination = f'{DESTINATION}/{name}_{TAG}'
    if ASSETS.does_asset_exist(destination):
        raise RuntimeError(f'Refusing to replace {destination}')
    material = ASSETS.duplicate_asset(path, destination)
    if not material:
        raise RuntimeError(f'Cannot duplicate {path}')
    return material


def import_guide():
    name = f'T_CentralShore_{TAG}'
    path = f'{DESTINATION}/{name}'
    if ASSETS.does_asset_exist(path):
        raise RuntimeError(f'Refusing to replace {path}')
    task = unreal.AssetImportTask()
    task.filename = str(ROOT/'data/derived/m01_finesand_central_shore_transition/central_shore.png')
    task.destination_path = DESTINATION
    task.destination_name = name
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = ASSETS.load_asset(path)
    if not texture:
        raise RuntimeError('The transient central shore guide could not be imported')
    texture.set_editor_property('srgb', False)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
    texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
    return texture


def world_guide(material, texture, x, y):
    position = node(material, 'WorldPosition', x, y)
    coords = node(material, 'Custom', x+200, y, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                  code='return (Position.xy + float2(12800.0, 25600.0)) / 51200.0;')
    assert LIB.add_custom_input(coords, 'Position') == 1
    connect(position, coords, input_name='Position')
    sample = node(material, 'TextureSample', x+420, y, texture=texture,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    connect(coords, sample, input_name='Coordinates')
    return position, sample


def collect(material, root):
    seen, remaining = {}, [root]
    while remaining:
        expression = remaining.pop()
        if expression and expression.get_name() not in seen:
            seen[expression.get_name()] = expression
            remaining.extend(LIB.get_inputs_for_material_expression(material, expression))
    return seen


def damp_sand(name, guide):
    material = duplicate(f'/Game/GeneratedLocal/Materials/{name}', name)
    slot = unreal.MaterialProperty.MP_BASE_COLOR
    base = LIB.get_material_property_input_node(material, slot)
    if name == 'M_ParkLawn':
        terrain_blend = collect(material, base)['MaterialExpressionLinearInterpolate_0']
        raw = LIB.get_inputs_for_material_expression(material, terrain_blend)[0]
        output_channel = ''
    else:
        terrain_blend = None
        raw = base
        output_channel = LIB.get_material_property_input_node_output_name(material, slot)
    _, mask = world_guide(material, guide, -1200, 5800)
    attenuation = node(material, 'LinearInterpolate', -410, 5800, const_a=1., const_b=.80)
    connect(mask, attenuation, 'B', 'Alpha')
    dampened = node(material, 'Multiply', -140, 5800)
    connect(raw, dampened, output_channel, 'A')
    connect(attenuation, dampened, input_name='B')
    if terrain_blend:
        connect(dampened, terrain_blend, input_name='A')
    elif not LIB.connect_material_property(dampened, '', slot):
        raise RuntimeError('Could not attach the damp sand color')
    errors = LIB.recompile_material(material)
    assert not errors, errors
    return material


def material_guid(values):
    guid = unreal.Guid()
    for name, value in zip(('a','b','c','d'), values):
        guid.set_editor_property(name, value if value < 2**31 else value - 2**32)
    return guid


def foam_ocean(guide):
    base = duplicate('/Water/Materials/WaterSurface/Water_Material', 'M_ShoreWash')
    common = duplicate('/Water/Materials/WaterSurface/Water_Material_Inst', 'MI_ShoreWashParent')
    ocean = duplicate('/Water/Materials/WaterSurface/Water_Material_Ocean', 'MI_ShoreWash')
    common.set_editor_property('parent', base)
    ocean.set_editor_property('parent', common)
    prop = unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES
    old = LIB.get_material_property_input_node(base, prop)
    position, sample = world_guide(base, guide, -1900, 4200)
    grain = ASSETS.load_asset('/Game/GeneratedLocal/NOAA/T_AmbientCGFoam_Provisional')
    assert grain, 'Expected the previously acquired CC0 ambientCG foam texture'
    xy = node(base, 'ComponentMask', -1350, 4680, r=True, g=True)
    connect(position, xy)
    scale = node(base, 'Divide', -1100, 4680, const_b=380.)
    connect(xy, scale, input_name='A')
    noise = node(base, 'TextureSample', -860, 4680, texture=grain,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    connect(scale, noise, input_name='Coordinates')
    clock = node(base, 'Time', -860, 5030)
    fixed = node(base, 'ScalarParameter', -860, 5180, parameter_name='M01SwashClock', default_value=0.)
    live = node(base, 'ScalarParameter', -860, 5340, parameter_name='M01SwashLive', default_value=1.)
    crest = node(base, 'Custom', -520, 4400, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1, code=FOAM)
    connections = (('Gate',sample,'RGB'), ('TextureGrain',noise,'R'), ('Position',position,''),
                   ('LiveClock',clock,''), ('TestClock',fixed,''), ('LiveWeight',live,''))
    for index,(name,source,channel) in enumerate(connections,1):
        assert LIB.add_custom_input(crest, name) == index
        connect(source, crest, channel, name)
    previous = node(base, 'BreakMaterialAttributes', -180, 4100)
    connect(old, previous, input_name='Attr')
    reflectance = node(base, 'Constant3Vector', -240, 4510, constant=unreal.LinearColor(.73,.79,.77,1.))
    color = node(base, 'LinearInterpolate', 130, 4260)
    roughness = node(base, 'LinearInterpolate', 130, 4460, const_b=.58)
    opacity = node(base, 'LinearInterpolate', 130, 4690, const_b=1.)
    connect(reflectance, color, input_name='B')
    for key, mix in (('BaseColor',color), ('Roughness',roughness), ('Opacity',opacity)):
        connect(previous, mix, key, 'A')
        connect(crest, mix, input_name='Alpha')
    composite = node(base, 'SetMaterialAttributes', 450, 4260, attribute_set_types=[material_guid(bits) for bits in GUIDS.values()])
    names = LIB.get_material_expression_input_names(composite)
    inputs = {name.replace(' ', ''): name for name in names[1:]}
    assert set(inputs) == set(GUIDS), names
    connect(old, composite, input_name=names[0])
    for key, mix in (('BaseColor',color), ('Roughness',roughness), ('Opacity',opacity)):
        connect(mix, composite, input_name=inputs[key])
    assert LIB.connect_material_property(composite, '', prop)
    errors = LIB.recompile_material(base)
    assert not errors, errors
    return ocean


guide = import_guide()
unreal._m01_shore_transition = dict(guide=guide, ocean=foam_ocean(guide),
    terrain={name:damp_sand(name,guide) for name in ('M_ParkLawn','M_Sand03_Approx')})
