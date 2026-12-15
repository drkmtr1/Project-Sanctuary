"""Read the isolated ocean material chain and parameter values with Unreal Python."""

import json
from pathlib import Path

import unreal


project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
if project.name != 'FallRecoveryTrialM01OceanOptics':
    raise RuntimeError(f'Expected the isolated ocean optics project, got {project}')
report = project.parent.parent / 'reports/local/m01-ocean-optics/materials.json'
editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not editor.load_level('/Game/GeneratedLocal/Maps/L_BeachPreview'):
    raise RuntimeError('The saved daylight map did not load')
ocean, = [actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.WaterBodyOcean)]
zone, = [actor for actor in actors.get_all_level_actors() if isinstance(actor, unreal.WaterZone)]
ocean_mat = ocean.get_water_body_component().get_water_material()
far_mat = zone.get_editor_property('water_mesh').get_editor_property('far_distance_material')
lib = unreal.MaterialEditingLibrary


def inspect(material):
    chain = [material.get_path_name()]
    base = material
    while isinstance(base, unreal.MaterialInstance):
        base = base.get_editor_property('parent')
        chain.append(base.get_path_name())
    values = {}
    if isinstance(material, unreal.MaterialInstanceConstant):
        values['scalar'] = {str(name): lib.get_material_instance_scalar_parameter_value(material, name)
                            for name in lib.get_scalar_parameter_names(material)}
        values['vector'] = {}
        for name in lib.get_vector_parameter_names(material):
            value = lib.get_material_instance_vector_parameter_value(material, name)
            values['vector'][str(name)] = [value.r, value.g, value.b, value.a]
    outputs = [expression for expression in lib.get_material_expressions(base)
               if isinstance(expression, unreal.MaterialExpressionSingleLayerWaterMaterialOutput)]
    optical_inputs = []
    for output in outputs:
        for source in lib.get_inputs_for_material_expression(base, output):
            if source:
                optical_inputs.append({'name': source.get_name(), 'type': source.get_class().get_name()})
        return {'chain': chain, 'parameters': values, 'optical_inputs': optical_inputs,
                'single_layer_inputs': list(lib.get_material_expression_input_names(output))}
    return {'chain': chain, 'parameters': values, 'optical_inputs': optical_inputs}


with report.open('x', encoding='utf-8') as stream:
    json.dump({'ocean': inspect(ocean_mat), 'far_ocean': inspect(far_mat)}, stream, indent=2)
unreal.log(f'Inspected saved ocean material chain at {report}')
