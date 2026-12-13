"""Apply a restrained, fine carbonate-sand approximation to a UE material.

The input is either the final park terrain graph (terrain=True) or the simple
sand graph used on the provisional seabed (terrain=False). Source texture is
Poly Haven Sand 03 CC0; settings are artistic and not measured grain size.
"""
import unreal


def refine_fine_sand(material, terrain):
    lib=unreal.MaterialEditingLibrary
    def collect(root):
        stack=[root];found={}
        while stack:
            n=stack.pop()
            if not n or n.get_name() in found:continue
            found[n.get_name()]=n
            stack.extend(x for x in lib.get_inputs_for_material_expression(material,n) if x)
        return found
    base=lib.get_material_property_input_node(material,unreal.MaterialProperty.MP_BASE_COLOR)
    normal=lib.get_material_property_input_node(material,unreal.MaterialProperty.MP_NORMAL)
    if terrain:
        nodes=collect(base);nodes.update(collect(normal))
        color_blend=nodes['MaterialExpressionLinearInterpolate_0'];normal_blend=nodes['MaterialExpressionLinearInterpolate_1']
        color=lib.get_inputs_for_material_expression(material,color_blend)[0]
        norm=lib.get_inputs_for_material_expression(material,normal_blend)[0]
    else:color=base;norm=normal
    if 'sand_03_diff' not in color.get_editor_property('texture').get_name() or 'sand_03_nor' not in norm.get_editor_property('texture').get_name():
        raise RuntimeError('Unexpected sand inputs')
    uv=lib.get_inputs_for_material_expression(material,color)[0]
    if abs(uv.get_editor_property('const_b')-.005)>.00001:raise RuntimeError('Unexpected sand repeat')
    uv.set_editor_property('const_b',.008)
    def node(t,x,y):return lib.create_material_expression(material,t,x,y)
    def link(x,o,y,i):
        if not lib.connect_material_expressions(x,o,y,i):raise RuntimeError('Cannot connect '+i)
    white=node(unreal.MaterialExpressionConstant3Vector,-2000,-1100);white.set_editor_property('constant',unreal.LinearColor(.72,.69,.62,1))
    mix=node(unreal.MaterialExpressionLinearInterpolate,-1750,-1100);mix.set_editor_property('const_alpha',.28);link(color,'RGB',mix,'A');link(white,'',mix,'B')
    flat=node(unreal.MaterialExpressionConstant3Vector,-2000,-850);flat.set_editor_property('constant',unreal.LinearColor(0,0,1,1))
    soft=node(unreal.MaterialExpressionLinearInterpolate,-1750,-850);soft.set_editor_property('const_alpha',.4);link(flat,'',soft,'A');link(norm,'RGB',soft,'B')
    if terrain:link(mix,'',color_blend,'A');link(soft,'',normal_blend,'A')
    else:
        if not lib.connect_material_property(mix,'',unreal.MaterialProperty.MP_BASE_COLOR):raise RuntimeError('Base color connection failed')
        if not lib.connect_material_property(soft,'',unreal.MaterialProperty.MP_NORMAL):raise RuntimeError('Normal connection failed')
    errors=lib.recompile_material(material)
    if errors:raise RuntimeError('Fine sand material failed: '+str(errors))
    return material
