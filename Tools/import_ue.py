"""Runs inside UE 5.6 via -ExecutePythonScript. Owns /Game/ASchool/Generated only."""
import json
import math
import os
import shutil
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
ART = ROOT/'Art'
DST = '/Game/ASchool/Generated'
LEVEL = DST+'/Teaching01'
LIB = ue.EditorAssetLibrary
MAT = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
TAG = 'ASchoolGenerated'


def ensure(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def import_file(path, folder, options=None):
    task=ue.AssetImportTask()
    task.filename=str(path)
    task.destination_path=DST+'/'+folder
    task.automated=True
    task.replace_existing=True
    task.replace_existing_settings=True
    task.save=True
    if options:
        task.options=options
    TOOLS.import_asset_tasks([task])
    results = list(task.get_objects())
    ensure(results, 'No assets created for '+str(path))
    return results


def textures(only=None):
    out={}
    for f in sorted((ART/'Surfaces').glob('*.png')):
        if only is not None and f.stem not in only:
            continue
        obj=import_file(f,'Textures')[0]
        if f.stem.startswith("N_"):
            obj.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_NORMALMAP)
            obj.set_editor_property("flip_green_channel",True)
        elif f.stem.startswith("R_"):
            obj.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
        obj.set_editor_property("srgb",f.stem.startswith('T_'))
        LIB.save_loaded_asset(obj,False)
        out[f.stem]=obj
    return out


def make_material(key,desc,images):
    name='M_'+key
    directory=DST+'/Materials'
    path=directory+'/'+name
    asset=LIB.load_asset(path) if LIB.does_asset_exist(path) else TOOLS.create_asset(
        name,directory,ue.Material,ue.MaterialFactoryNew())
    ensure(asset, 'Material creation failed: '+name)
    MAT.delete_all_material_expressions(asset)
    if key=='Glass':
        asset.set_editor_property("blend_mode",ue.BlendMode.BLEND_TRANSLUCENT)
        asset.set_editor_property("translucency_lighting_mode",ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    if key.startswith('Leaf') or key in ('Rush','Sedge','Reed'):
        asset.set_editor_property("two_sided",True)
    def node(typ,y,**values):
        expr=MAT.create_material_expression(asset,typ,-510,y)
        for k,v in values.items():
            expr.set_editor_property(k,v)
        return expr
    def plug(expr,prop,output=''):
        target = getattr(ue.MaterialProperty,'MP_'+prop)
        if not MAT.connect_material_property(expr,output,target):
            ensure(output=='RGB' and MAT.connect_material_property(expr,'',target),name+' '+prop)
    def scalar(v,prop,y):
        plug(node(ue.MaterialExpressionConstant,y,r=float(v)),prop)
    def sample(label,y,sampler):
        return node(ue.MaterialExpressionTextureSample,y,texture=images[label],sampler_type=getattr(
            ue.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
    def wire(src,channel,dst,pin):
        ensure(MAT.connect_material_expressions(src,channel,dst,pin),name+' connection '+pin)
    col=desc['tint']
    rgb=[(int(col[i:i+2],16)/255)**2.2 for i in [0,2,4]]
    tex=desc['texture']
    if key in ('River','Lake'):
        lake=key=='Lake'
        # Two independently moving tangent-space waves. Retain the opaque
        # reflection path and avoid an extra scene capture per channel.
        def wave(y,scale,speed,drift):
            uv=node(ue.MaterialExpressionTextureCoordinate,y,u_tiling=scale,v_tiling=scale)
            pan=node(ue.MaterialExpressionPanner,y+60,speed_x=speed,speed_y=drift)
            wire(uv,'',pan,'Coordinate')
            bump=sample('N_River',y+130,'NORMAL')
            wire(pan,'',bump,'UVs')
            return bump
        def mix(a,b,alpha,y):
            lerp=node(ue.MaterialExpressionLinearInterpolate,y)
            wire(a,'',lerp,'A')
            wire(b,'',lerp,'B')
            wire(alpha,'',lerp,'Alpha')
            return lerp
        def tint(rgb,y):
            return node(ue.MaterialExpressionConstant3Vector,y,constant=ue.LinearColor(*rgb,1))
        normal=node(ue.MaterialExpressionNormalize,720)
        blend=node(ue.MaterialExpressionLinearInterpolate,650,const_alpha=.42)
        wire(wave(140,.8 if lake else 1.,-.017 if lake else -.056,.009),'RGB',blend,'A')
        wire(wave(380,1.64 if lake else 1.85,.011 if lake else -.031,-.016),'RGB',blend,'B')
        wire(blend,'',normal,'')
        plug(normal,'NORMAL')
        data=node(ue.MaterialExpressionTextureCoordinate,-890,coordinate_index=1)
        depth=node(ue.MaterialExpressionComponentMask,-810,r=True,g=False,b=False,a=False)
        wire(data,'',depth,'')
        shallows=(.106,.225,.142) if lake else (.097,.219,.157)
        deep=(.008,.048,.057) if lake else (.008,.051,.064)
        plug(mix(tint(shallows,-725),tint(deep,-610),depth,-490),'BASE_COLOR')
        fresnel=node(ue.MaterialExpressionFresnel,-375,exponent=3.2,base_reflect_fraction=.025)
        plug(mix(tint((.002,.012,.013),-240),tint((.145,.238,.325),-120),fresnel,-60),'EMISSIVE_COLOR')
        scalar(.64,'SPECULAR',830)
    elif key in ('Terrazzo','Ceiling'):
        uv=node(ue.MaterialExpressionTextureCoordinate,580,coordinate_index=1)
        mask=sample('R_Contact',730,'MASKS')
        wire(uv,'',mask,'UVs')
        base=sample('T_'+tex,-320,'COLOR')
        mix=node(ue.MaterialExpressionMultiply,-110)
        wire(base,'RGB',mix,'A')
        wire(mask,'R',mix,'B')
        if key=='Terrazzo':
            plug(mix,'BASE_COLOR')
        else:
            plug(base,'BASE_COLOR','RGB')
            bounce=node(ue.MaterialExpressionMultiply,910)
            wire(mix,'',bounce,'A')
            wire(node(ue.MaterialExpressionConstant3Vector,1070,constant=ue.LinearColor(.58,.54,.47,1)),'',bounce,'B')
            plug(bounce,'EMISSIVE_COLOR')
    elif tex:
        plug(sample('T_'+tex,-320,'COLOR'),'BASE_COLOR','RGB')
    else:
        plug(node(ue.MaterialExpressionConstant3Vector,-320,constant=ue.LinearColor(*rgb,1)),'BASE_COLOR')
    if 'R_'+tex in images:
        plug(sample('R_'+tex,0,'MASKS'),'ROUGHNESS','R')
        plug(sample('N_'+tex,310,'NORMAL'),'NORMAL','RGB')
    else:
        scalar(desc['rough'],'ROUGHNESS',0)
    scalar(desc['metal'],'METALLIC',-95)
    if key=='DistantPane':
        asset.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
        asset.set_editor_property('dither_opacity_mask',True)
        opacity=node(ue.MaterialExpressionScalarParameter,380,parameter_name='Coverage',default_value=1.0)
        plug(opacity,'OPACITY_MASK')
    if key=='Glass':
        scalar(.24,'OPACITY',165)
        scalar(.52,'SPECULAR',235)
    if key=='Bulb':
        plug(node(ue.MaterialExpressionConstant3Vector,190,constant=ue.LinearColor(2.15,2.09,1.93,1)),'EMISSIVE_COLOR')
    MAT.recompile_material(asset)
    LIB.save_loaded_asset(asset,False)
    return asset


def static_meshes(import_tangents=False):
    # Legacy FBX mode preserves separate object names, vertex transforms and material slots.
    ue.SystemLibrary.execute_console_command(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world(),
                                             "Interchange.FeatureFlags.Import.FBX 0")
    f=ue.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,import_mesh=True,
                    mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH,
                    import_as_skeletal=False,import_animations=False,import_textures=False,
                    import_materials=False).items():
        f.set_editor_property(k,v)
    data=f.get_editor_property('static_mesh_import_data')
    for k,v in dict(combine_meshes=False,generate_lightmap_u_vs=False,auto_generate_collision=False,
                    transform_vertex_to_absolute=True,convert_scene=True,convert_scene_unit=True,
                    normal_import_method=(ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
                                          if import_tangents else ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)).items():
        data.set_editor_property(k,v)
    return [obj for obj in import_file(ART/'Campus.fbx','Meshes',f) if isinstance(obj,ue.StaticMesh)]


def calibrate(meshes):
    # Meter/centimeter conversion and orientation measured using four exported locators.
    def loc(suffix):
        m=next(m for m in meshes if m.get_name().endswith("Axis"+suffix))
        p=m.get_bounds().origin
        return p.x,p.y,p.z
    zero=loc("Origin")
    ensure(max(map(abs,zero))<.02,"The origin locator moved")
    ex,ey,ez=loc("East"),loc("North"),loc("Top")
    size=math.hypot(ex[0],ex[1])
    ensure(size>.001 and abs(ez[2]-size)<.001*size,'Unexpected FBX scale or up axis')
    det=ex[0]*ey[1]-ex[1]*ey[0]
    ensure(abs(abs(det)-size**2)<.001*size**2,'Non-orthogonal FBX axes')
    sy=1 if det<0 else -1
    yaw=90-math.degrees(math.atan2(sy*ex[1],ex[0]))
    scale=400/size
    return ue.Rotator(roll=0,pitch=0,yaw=yaw),ue.Vector(scale,sy*scale,scale)


def main():
    LIB.make_directory(DST)
    if LIB.does_asset_exist(LEVEL):
        ensure(LEVELS.load_level(LEVEL),'Could not load generated level')
    else:
        ensure(LEVELS.new_level(LEVEL),'Could not create generated level')
    palette=json.loads((ART/'palette.json').read_text(encoding='utf-8'))
    # Explicit recovery after the FBX import completed but level assembly was interrupted.
    expected=os.getenv('ASCHOOL_RESUME_MESH_COUNT')
    if expected:
        def existing(folder, name):
            path=DST+'/'+folder+'/'+name
            obj=LIB.load_asset(path)
            ensure(obj, 'Missing import asset '+path)
            return obj
        textures_by_name={f.stem:existing('Textures', f.stem) for f in (ART/'Surfaces').glob('*.png')}
        paints={k:existing('Materials','M_'+k) for k in palette}
        # Earlier floor plans can leave unreferenced room assets in the working copy.
        stamp=(ART/'Campus.fbx').stat().st_mtime
        files=sorted(f for f in (ROOT/'Content/ASchool/Generated/Meshes').glob('Campus_*.uasset')
                     if f.stat().st_mtime >= stamp)
        ensure(len(files)==int(expected),
               'Incomplete or stale meshes. Run a full Import.')
        meshes=[existing('Meshes', f.stem) for f in files]
    else:
        textures_by_name=textures()
        paints={k:make_material(k,v,textures_by_name) for k,v in palette.items()}
        meshes=static_meshes()
    rotation,scale=calibrate(meshes)
    pending=[]
    for mesh in meshes:
        if any(mesh.get_name().endswith('Axis'+a) for a in ('Origin','East','North','Top')):
            continue
        slots=mesh.get_editor_property('static_materials')
        surfaces=[]
        for slot in slots:
            label=str(slot.get_editor_property('material_slot_name')).split('AS_')[-1]
            ensure(label in paints, 'Unrecognized FBX material slot '+label+' on '+mesh.get_name())
            surfaces.append(paints[label])
        pending.append((mesh,surfaces))
    ensure(len(pending)>5,'Missing campus sections')
    for actor in ACTORS.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            ACTORS.destroy_actor(actor)
    for mesh,surfaces in pending:
        actor=ACTORS.spawn_actor_from_object(mesh,ue.Vector(0,0,0),rotation)
        ensure(actor,'Failed to place '+mesh.get_name())
        actor.set_actor_scale3d(scale)
        actor.set_editor_property('tags',[ue.Name(TAG)])
        actor.set_actor_label(mesh.get_name())
        comp=actor.get_component_by_class(ue.StaticMeshComponent)
        # Bind on the component to avoid rebuilding the mesh distance field for each slot.
        for index,surface in enumerate(surfaces):
            comp.set_material(index,surface)
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    # The runtime supplies operable doors, glazing, daylight and local lighting.
    # Editor previews use the same lighting actor. It is saved with the map.
    light_class=ue.load_class(None,"/Script/ASchool.SchoolDaylight")
    ensure(light_class,'ASchool C++ module unavailable')
    rig=ACTORS.spawn_actor_from_class(light_class,ue.Vector(0,0,0))
    rig.set_editor_property('tags',[ue.Name(TAG)])
    rig.set_actor_label('ASchool Daylight')
    ACTORS.spawn_actor_from_class(ue.PlayerStart,ue.Vector(-3500,0,110)).set_editor_property('tags',[ue.Name(TAG)])
    ensure(LEVELS.save_current_level(),'Could not save level')
    LIB.save_directory(DST,only_if_is_dirty=True,recursive=True)
    # Play.bat can regenerate the native scene later. Keep UE's collision paired
    # with the last successfully imported static geometry, even after JSON edits.
    live=ROOT/'Content'/'Generated'/'teaching_01.scene'
    snapshot=live.with_name('teaching_01_ue.scene')
    temp=snapshot.with_suffix('.partial')
    shutil.copyfile(live,temp)
    temp.replace(snapshot)
    result=dict(level=LEVEL,static_meshes=len(pending),materials=len(paints),textures=len(textures_by_name))
    (ROOT/'Saved'/'ASchoolImport.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    ue.log('ASchool import complete: '+str(result))


if __name__=='__main__':
    main()
