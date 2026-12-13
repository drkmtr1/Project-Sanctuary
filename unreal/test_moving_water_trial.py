"""Import a disposable tessellated ocean and add a small artistic WPO wave."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'): raise RuntimeError('Use disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); lib=unreal.MaterialEditingLibrary
meshpath='/Game/GeneratedLocal/Water/SM_MovingWater_Trial'; matpath='/Game/GeneratedLocal/Materials/M_MovingWater_Trial'
if assets.does_asset_exist(meshpath) or assets.does_asset_exist(matpath): raise RuntimeError('Trial assets already exist')
task=unreal.AssetImportTask(); task.filename=str(root/'data/derived/water_transition_experiment/moving_water_trial/moving_water.fbx'); task.destination_path='/Game/GeneratedLocal/Water'; task.destination_name='SM_MovingWater_Trial'; task.automated=True; task.save=False
options=unreal.FbxImportUI(); options.import_materials=False; options.import_textures=False; options.static_mesh_import_data.auto_generate_collision=False; task.options=options
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]); mesh=assets.load_asset(meshpath)
if not mesh: raise RuntimeError('Trial mesh import failed')
editor=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
settings=editor.get_lod_build_settings(mesh,0); settings.set_editor_property('use_full_precision_u_vs',True); editor.set_lod_build_settings(mesh,0,settings)
m=assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Provisional',matpath)
if not m: raise RuntimeError('Trial material duplication failed')
def node(cls,x,y):return lib.create_material_expression(m,cls,x,y)
def link(a,o,b,i):
    if not lib.connect_material_expressions(a,o,b,i):raise RuntimeError('Moving water graph connection failed')
def scalar(cls,x,y,value):
    n=node(cls,x,y); n.set_editor_property('const_b',value); return n
def smoothstep(source,low,high,x,y):
    sub=scalar(unreal.MaterialExpressionSubtract,x,y,low); link(source,'',sub,'A')
    div=scalar(unreal.MaterialExpressionDivide,x+150,y,high-low); link(sub,'',div,'A')
    t=node(unreal.MaterialExpressionSaturate,x+300,y); link(div,'',t,'')
    square=node(unreal.MaterialExpressionMultiply,x+450,y); link(t,'',square,'A'); link(t,'',square,'B')
    twot=scalar(unreal.MaterialExpressionMultiply,x+450,y+100,2.); link(t,'',twot,'A')
    three=node(unreal.MaterialExpressionConstant,x+450,y+200); three.set_editor_property('r',3.)
    sub2=node(unreal.MaterialExpressionSubtract,x+600,y+100); link(three,'',sub2,'A'); link(twot,'',sub2,'B')
    out=node(unreal.MaterialExpressionMultiply,x+750,y); link(square,'',out,'A'); link(sub2,'',out,'B'); return out
world=node(unreal.MaterialExpressionWorldPosition,-2400,10000)
axes=[]
for i,ch in enumerate(('r','g')):
    n=node(unreal.MaterialExpressionComponentMask,-2200,10000+i*1200)
    for c in ('r','g','b','a'): n.set_editor_property(c,c==ch)
    link(world,'',n,''); axes.append(n)
xf=smoothstep(axes[0],12300,13100,-2000,10000); xe=smoothstep(axes[0],15800,16600,-2000,10300)
yf=smoothstep(axes[1],-8000,-7500,-2000,11200); ye=smoothstep(axes[1],-2500,-2000,-2000,11500)
one=node(unreal.MaterialExpressionConstant,-1000,12000); one.set_editor_property('r',1.)
def invert(v,x,y):
    n=node(unreal.MaterialExpressionSubtract,x,y);link(one,'',n,'A');link(v,'',n,'B');return n
def mul(a,b,x,y):
    n=node(unreal.MaterialExpressionMultiply,x,y);link(a,'',n,'A');link(b,'',n,'B');return n
envelope=mul(mul(xf,invert(xe,-800,10300),-600,10000),mul(yf,invert(ye,-800,11500),-600,11200),-400,10600)
clock=node(unreal.MaterialExpressionTime,-1200,12500)
speed=scalar(unreal.MaterialExpressionMultiply,-1000,12500,.12);link(clock,'',speed,'A')
spatial=scalar(unreal.MaterialExpressionMultiply,-1000,12650,1/1200);link(axes[1],'',spatial,'A')
phase=node(unreal.MaterialExpressionAdd,-800,12500);link(speed,'',phase,'A');link(spatial,'',phase,'B')
wave=node(unreal.MaterialExpressionSine,-600,12500);link(phase,'',wave,'')
amplitude=scalar(unreal.MaterialExpressionMultiply,-400,12500,4.);link(wave,'',amplitude,'A')
height=mul(amplitude,envelope,-200,11800)
up=node(unreal.MaterialExpressionConstant3Vector,-200,12000);up.set_editor_property('constant',unreal.LinearColor(0,0,1,1))
offset=mul(up,height,0,11900)
if not lib.connect_material_property(offset,'',unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):raise RuntimeError('Cannot connect world-position offset')
errors=lib.recompile_material(m)
if errors:raise RuntimeError(str(errors))
print('MOVING_WATER_TRIAL_READY; mesh and shader are disposable')
