"""Duplicate the saved CentralShore water shader for a no-save foam timing experiment."""

from pathlib import Path
import re

import unreal


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT/'.local/FallRecoveryTrialV2Daylight50FineSandEV020CentralShore'
if globals().get('SAVED_VARIED_SWASH_CLONE',False):
    PROJECT = PROJECT.with_name(PROJECT.name+'Varied')
ORIGINAL = '/Game/GeneratedLocal/M01ShoreTransitionQA'
DESTINATION = '/Game/GeneratedLocal/M01VariedSwashQA'
TAG = globals().get('RUN_TAG','trial')
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
LIB = unreal.MaterialEditingLibrary

# Surface cues only. Both pulses travel shoreward in the inherited guide.
# The phase perturbations have bounded rates below each carrier's rate.
CRESTS = '''
float t = lerp(TestClock, LiveClock, LiveWeight);
float2 metres = Position.xy * 0.01;
float s = dot(metres, float2(0.127, 0.072));
float k = dot(metres, float2(-0.068, 0.116));

float p = frac(t / 6.17 + 0.18 * sin(s + t * 0.31)
    + 0.075 * sin(k - t * 0.35));
float q = frac(t / 8.73 + 0.15 * sin(k + t * 0.24 + 1.9)
    + 0.07 * sin(s - t * 0.31) + 0.35);

float offshore = Gate.g * 10.0;
float distA = abs(offshore - lerp(4.9, 0.37, p) + 0.63 * (TextureGrain - 0.5));
float distB = abs(offshore - lerp(3.55, 0.35, q) + 0.62 * (GrainB - 0.5));
float lifeA = smoothstep(0.07, 0.25, p) * (1.0 - smoothstep(0.70, 0.94, p));
float lifeB = smoothstep(0.10, 0.32, q) * (1.0 - smoothstep(0.65, 0.92, q));
float strength = 0.65 + 0.075 * sin(k * 0.5 - t * 0.41);
float a = strength * lifeA * (1.0 - smoothstep(0.18, 0.86, distA))
    * smoothstep(0.25, 0.68, TextureGrain);
float b = 0.45 * lifeB * (1.0 - smoothstep(0.14, 0.79, distB))
    * smoothstep(0.27, 0.71, GrainB);
return Gate.r * min(0.74, a + b - a * b);
'''

DRIFT_A = '''
float t = lerp(TestClock, LiveClock, LiveWeight);
return (Position.xy + t * float2(17.5, 8.5)) / 380.0;
'''

DRIFT_B = '''
float t = lerp(TestClock, LiveClock, LiveWeight);
float2 p = Position.xy + t * float2(-6.0, 14.0);
return float2(0.8 * p.x - 0.6 * p.y, 0.6 * p.x + 0.8 * p.y) / 477.0 + float2(0.37, 0.18);
'''


def upstream(material):
    visited = {}
    attribute = LIB.get_material_property_input_node(material,unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    pending = [attribute]
    while pending:
        node = pending.pop()
        if not node or node.get_name() in visited:
            continue
        visited[node.get_name()] = node
        pending.extend(LIB.get_inputs_for_material_expression(material,node))
    return list(visited.values())


def duplicate(name):
    path = f'{DESTINATION}/{name}_{TAG}'
    if ASSETS.does_asset_exist(path):
        raise RuntimeError(f'Refusing to replace {path}')
    asset = ASSETS.duplicate_asset(f'{ORIGINAL}/{name}_CentralShore',path)
    assert asset, path
    return asset


def link(source, target, input_name, channel=''):
    if not LIB.connect_material_expressions(source,channel,target,input_name):
        raise RuntimeError(f'Failed to link {source.get_name()} to {input_name}')


def uv(material, code, nodes, y):
    value = LIB.create_material_expression(material,unreal.MaterialExpressionCustom,-1060,y)
    value.set_editor_property('code',code)
    value.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    value.set_editor_property('description','Foam texture drift in world space')
    for index,(name,source) in enumerate(nodes,1):
        assert LIB.add_custom_input(value,name)==index
        link(source,value,name)
    return value


def build():
    if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=PROJECT.resolve() or not re.fullmatch(r'[A-Za-z0-9_]+',TAG):
        raise RuntimeError('Expected the exact isolated CentralShore project and a simple run label')
    if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('Create the test graph outside play')
    base = duplicate('M_ShoreWash')
    parent = duplicate('MI_ShoreWashParent')
    ocean = duplicate('MI_ShoreWash')
    parent.set_editor_property('parent',base)
    ocean.set_editor_property('parent',parent)
    crest, = [node for node in upstream(base)
        if isinstance(node,unreal.MaterialExpressionCustom) and 'seconds / 5.8' in node.get_editor_property('code')]
    inputs = LIB.get_inputs_for_material_expression(base,crest)
    grain, = [node for node in inputs if isinstance(node,unreal.MaterialExpressionTextureSample)
        and node.get_editor_property('texture').get_name()=='T_AmbientCGFoam_Provisional']
    position, = [node for node in inputs if isinstance(node,unreal.MaterialExpressionWorldPosition)]
    clock, = [node for node in inputs if isinstance(node,unreal.MaterialExpressionTime)]
    static, = [node for node in inputs if isinstance(node,unreal.MaterialExpressionScalarParameter)
        and str(node.get_editor_property('parameter_name'))=='M01SwashClock']
    live, = [node for node in inputs if isinstance(node,unreal.MaterialExpressionScalarParameter)
        and str(node.get_editor_property('parameter_name'))=='M01SwashLive']
    sources = (('Position',position),('LiveClock',clock),('TestClock',static),('LiveWeight',live))
    link(uv(base,DRIFT_A,sources,4225),grain,'Coordinates')
    secondary = LIB.create_material_expression(base,unreal.MaterialExpressionTextureSample,-850,4600)
    secondary.set_editor_property('texture',grain.get_editor_property('texture'))
    secondary.set_editor_property('sampler_type',grain.get_editor_property('sampler_type'))
    link(uv(base,DRIFT_B,sources,4650),secondary,'Coordinates')
    assert LIB.add_custom_input(crest,'GrainB')==7
    link(secondary,crest,'GrainB','R')
    crest.set_editor_property('code',CRESTS)
    crest.set_editor_property('description','Two dephased, fading shoreline crests')
    assert not LIB.recompile_material(base)
    unreal._m01_varied_swash = ocean


build()
