"""Try animated, shore-parallel breakup in the disposable foam material."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
material=assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment')
if not material: raise RuntimeError('Missing foam trial')
nodes=lib.get_material_expressions(material)
def find(cls,pos):
    value=next((n for n in nodes if isinstance(n,cls) and lib.get_material_expression_node_position(n)==pos),None)
    if not value: raise RuntimeError('Missing foam node '+str(pos))
    return value
def node(cls,x,y): return lib.create_material_expression(material,cls,x,y)
def link(a,out,b,name):
    if not lib.connect_material_expressions(a,out,b,name): raise RuntimeError('Foam wave connection failed')
guide=find(unreal.MaterialExpressionTextureSample,(-800,900))
texture_mask=find(unreal.MaterialExpressionSaturate,(-200,1600))
mix=find(unreal.MaterialExpressionMultiply,(-200,1000))
distance=node(unreal.MaterialExpressionMultiply,-1200,2400); distance.set_editor_property('const_b',2.0); link(guide,'R',distance,'A')
clock=node(unreal.MaterialExpressionTime,-1200,2600)
speed=node(unreal.MaterialExpressionMultiply,-1000,2600); speed.set_editor_property('const_b',-.12); link(clock,'',speed,'A')
phase=node(unreal.MaterialExpressionAdd,-800,2400); link(distance,'',phase,'A'); link(speed,'',phase,'B')
wave=node(unreal.MaterialExpressionSine,-600,2400); link(phase,'',wave,'')
contrast=node(unreal.MaterialExpressionMultiply,-400,2400); contrast.set_editor_property('const_b',1.5); link(wave,'',contrast,'A')
lift=node(unreal.MaterialExpressionAdd,-200,2400); lift.set_editor_property('const_b',.25); link(contrast,'',lift,'A')
clamp=node(unreal.MaterialExpressionSaturate,0,2400); link(lift,'',clamp,'')
product=node(unreal.MaterialExpressionMultiply,200,2200); link(texture_mask,'',product,'A'); link(clamp,'',product,'B')
link(product,'',mix,'B')
errors=lib.recompile_material(material)
if errors: raise RuntimeError(str(errors))
print('FOAM_WAVE_BANDS_READY; unsaved')
