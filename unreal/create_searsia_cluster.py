"""Create CC0 illustrative shrubs and place a small approximate park cluster."""
from pathlib import Path
import unreal

FOLDER='/Game/ThirdPartyLocal/PolyHaven/Searsia'
PLACEMENTS=((-230,20,.68,20),(-300,120,.62,110),(-145,200,.75,190),(-240,220,.60,270))

def create_assets(root):
    root=Path(root); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools=unreal.AssetToolsHelpers.get_asset_tools(); lib=unreal.MaterialEditingLibrary
    if assets.does_directory_exist(FOLDER): raise RuntimeError('Refusing to replace shrub assets')
    textures={}
    for kind,ext in (('diff','jpg'),('alpha','png')):
        task=unreal.AssetImportTask(); task.filename=str(root/f'data/raw/polyhaven_searsia_lucida/textures/searsia_lucida_{kind}_1k.{ext}'); task.destination_path=FOLDER; task.destination_name='T_'+kind; task.automated=True; task.save=True; tools.import_asset_tasks([task]); textures[kind]=assets.load_asset(FOLDER+'/T_'+kind)
        if not textures[kind]: raise RuntimeError('Texture import failed')
        if kind=='alpha': textures[kind].set_editor_property('srgb',False); assets.save_loaded_asset(textures[kind],False)
    materials={}
    for part in ('wood','leaves'):
        mat=tools.create_asset('M_'+part,FOLDER,unreal.Material,unreal.MaterialFactoryNew())
        if part=='leaves': mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED); mat.set_editor_property('two_sided',True); mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        sample=lib.create_material_expression(mat,unreal.MaterialExpressionTextureSample,-400,0); sample.set_editor_property('texture',textures['diff'])
        if not lib.connect_material_property(sample,'RGB',unreal.MaterialProperty.MP_BASE_COLOR): raise RuntimeError('Base color failed')
        if part=='leaves':
            if not lib.connect_material_property(sample,'RGB',unreal.MaterialProperty.MP_SUBSURFACE_COLOR): raise RuntimeError('Subsurface connection failed')
            alpha=lib.create_material_expression(mat,unreal.MaterialExpressionTextureSample,-400,250); alpha.set_editor_property('texture',textures['alpha']); alpha.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            if not lib.connect_material_property(alpha,'R',unreal.MaterialProperty.MP_OPACITY_MASK): raise RuntimeError('Alpha failed')
        errors=lib.recompile_material(mat)
        if errors: raise RuntimeError(str(errors))
        if not assets.save_loaded_asset(mat,False): raise RuntimeError('Material save failed')
        materials[part]=mat
    for suffix in ('a','b'):
        task=unreal.AssetImportTask(); task.filename=str(root/f'data/derived/polyhaven_searsia_lucida/searsia_{suffix}.fbx'); task.destination_path=FOLDER; task.destination_name='SM_'+suffix; task.automated=True; task.save=True
        opt=unreal.FbxImportUI(); opt.import_materials=False; opt.import_textures=False; opt.static_mesh_import_data.auto_generate_collision=False; task.options=opt; tools.import_asset_tasks([task]); mesh=assets.load_asset(FOLDER+'/SM_'+suffix)
        if not mesh: raise RuntimeError('Mesh import failed')
        for i,slot in enumerate(mesh.get_editor_property('static_materials')):
            name=str(slot.get_editor_property('imported_material_slot_name')).lower(); mesh.set_material(i,materials['leaves' if 'leaves' in name else 'wood'])
        if not assets.save_loaded_asset(mesh,False): raise RuntimeError('Mesh save failed')

def place_cluster():
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    aa=sub.get_all_level_actors()
    if any(a.get_actor_label().startswith('Illustrative park shrub ') for a in aa): raise RuntimeError('Shrubs already exist')
    terrain=[a for a in aa if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    trees=[a for a in aa if a.get_actor_label()=='Additional coastal tree 1']
    if len(terrain)!=12 or len(trees)!=1: raise RuntimeError('Unexpected park scene')
    meshes=[assets.load_asset(FOLDER+'/SM_'+suffix) for suffix in ('a','b')]
    if not all(meshes): raise RuntimeError('Missing shrub meshes')
    w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); p=trees[0].get_actor_location()
    for n,(dx,dy,s,yaw) in enumerate(PLACEMENTS):
        x,y=p.x+dx,p.y+dy
        hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in aa if a not in terrain],unreal.DrawDebugTrace.NONE,True)
        if not hit or hit.to_dict()['location'].z<=81: raise RuntimeError('Missing dry ground')
        z=hit.to_dict()['location'].z; a=sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=yaw,roll=0)); a.set_actor_label('Illustrative park shrub '+str(n+1)); a.static_mesh_component.set_static_mesh(meshes[n%2]); a.static_mesh_component.set_collision_profile_name('NoCollision'); a.set_actor_scale3d(unreal.Vector(s,s,s))
        c,e=a.get_actor_bounds(False); q=a.get_actor_location(); q.z+=z-(c.z-e.z)-5; a.set_actor_location(q,False,True)
    print('ILLUSTRATIVE_SHRUB_CLUSTER_PLACED')
