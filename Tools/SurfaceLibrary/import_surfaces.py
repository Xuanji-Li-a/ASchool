"""Shared metric PBR master, packed maps and building-specific material instances."""
import hashlib
from pathlib import Path
import unreal as ue
from import_ue import LIB, MAT, TOOLS, ensure
from . import FINISHES, SOURCE

SHARED='/Game/ASchool/Shared/Surfaces'
STAMP='ASchoolSourceHash'
# Use the same oriented projection for coordinates and world-space normal relief.
BASIS="""
float3 n=normalize(Parameters.TangentToWorld[2]);
float3 xAxis=float3(Axis.xy,0);
float3 yAxis=float3(-Axis.y,Axis.x,0);
bool horizontal=abs(n.z)>.707;
float3 uDir=horizontal || abs(dot(n,xAxis))>.707 ? yAxis : xAxis;
float3 vDir=horizontal ? xAxis : float3(0,0,-1);
"""


def texture(file):
    path=SHARED+'/'+file.stem
    digest=hashlib.sha256(b'Shared/Surfaces/v1\0'+file.read_bytes()).hexdigest()
    if LIB.does_asset_exist(path):
        cached=LIB.load_asset(path)
        if LIB.get_metadata_tag(cached,STAMP)==digest:
            return cached
    task=ue.AssetImportTask()
    # The native PNG factory keeps source references relative to the project.
    task.factory=ue.TextureFactory()
    task.filename=str(file)
    task.destination_path=SHARED
    task.automated=True
    task.replace_existing=True
    task.save=False
    TOOLS.import_asset_tasks([task])
    ensure(task.get_objects(),'Failed to import '+str(file))
    tex=LIB.load_asset(path)
    ensure(tex,'Texture import failed: '+path)
    tex.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property('srgb',False)
    tex.set_editor_property('compression_no_alpha',False)
    LIB.set_metadata_tag(tex,STAMP,digest)
    ensure(LIB.save_loaded_asset(tex,False),'Saving '+path)
    return tex


def asset(directory,name,cls,factory):
    path=directory+'/'+name
    obj=LIB.load_asset(path) if LIB.does_asset_exist(path) else TOOLS.create_asset(name,directory,cls,factory())
    ensure(obj,'Could not create '+path)
    return obj


def master(default):
    m=asset(SHARED,'M_AS_Surface',ue.Material,ue.MaterialFactoryNew)
    digest=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if LIB.get_metadata_tag(m,STAMP)==digest:
        return m
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('tangent_space_normal',False)
    MAT.delete_all_material_expressions(m)

    def expr(cls,x,y,**props):
        node=MAT.create_material_expression(m,cls,x,y)
        for key,value in props.items():
            # Do not compile half-wired custom nodes during Python property changes.
            node.set_editor_property(key,value,ue.PropertyAccessChangeNotifyMode.NEVER)
        return node
    outputs=[]
    def plug(node,prop):
        outputs.append((node,prop))
    def wire(src,name,dst,pin):
        ensure(MAT.connect_material_expressions(src,name,dst,pin),'Connection failed: '+pin)
    def custom(x,y,dim,code,**sources):
        pins=[]
        for key in sources:
            p=ue.CustomInput()
            p.set_editor_property('input_name',key)
            pins.append(p)
        node=expr(ue.MaterialExpressionCustom,x,y,inputs=pins,code=code,
                  output_type=getattr(ue.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
        for key,source in sources.items():
            src,pin=source if isinstance(source,tuple) else (source,'')
            wire(src,pin,node,key)
        return node
    def scalar(name,value,x,y):
        return expr(ue.MaterialExpressionScalarParameter,x,y,parameter_name=name,default_value=value)
    def vector(name,value,x,y):
        return expr(ue.MaterialExpressionVectorParameter,x,y,parameter_name=name,
                    default_value=ue.LinearColor(*value,1))
    axis=vector('BuildingAxis',(1,0,0),-1650,-210)
    pos=expr(ue.MaterialExpressionWorldPosition,-1650,-490)
    uv=custom(-1230,-320,2,BASIS+"""
        float3 delta=(PositionWS.xyz-Anchor.xyz)*.01;
        return float2(dot(delta,uDir),dot(delta,vDir))/max(.01,Period);""",
        Axis=axis,PositionWS=pos,Anchor=vector('AnchorCm',(0,0,0),-1650,10),
        Period=scalar('RepeatMetres',2.4,-1650,210))
    tex=expr(ue.MaterialExpressionTextureSampleParameter2D,-941,-370,texture=default,
             parameter_name='PackedSurface',sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv,'',tex,'UVs')
    color=custom(-460,-550,3,'return Tint.rgb*clamp(Albedo*1.48,.2,1.45);',
                 Tint=vector('BaseTint',(.65,.61,.55),-930,-626),Albedo=(tex,'R'))
    plug(color,'BASE_COLOR')
    plug(custom(-210,-370,3,'return C*Ambient;',C=color,Ambient=scalar('Fill',.06,-510,-300)),'EMISSIVE_COLOR')
    plug(scalar('Metallic',0,-385,50),'METALLIC')
    plug(custom(-370,-104,1,'return clamp(Level+(Grain-.5)*.42,.04,1.);',
                Level=scalar('Roughness',.75,-933,30),Grain=(tex,'B')),'ROUGHNESS')
    plug(custom(-380,270,3,BASIS+"""
        float2 xy=(float2(Horiz,Vert)-.5)*2*Strength;
        return normalize(n+xy.x*uDir+xy.y*vDir);""",
                Axis=axis,Horiz=(tex,'A'),Vert=(tex,'G'),Strength=scalar('Relief',.6,-920,230)),'NORMAL')
    # Property edits trigger live compilation, so connect only the finished graph.
    for node,prop in outputs:
        ensure(MAT.connect_material_property(node,'',getattr(ue.MaterialProperty,'MP_'+prop)),prop)
    MAT.recompile_material(m)
    LIB.set_metadata_tag(m,STAMP,digest)
    ensure(LIB.save_loaded_asset(m,False),'Saving shared master')
    return m


def sync():
    LIB.make_directory(SHARED)
    maps={k:texture(SOURCE/f'T_AS_{k}.png') for k in FINISHES}
    return master(maps['Render']),maps


def build(specs,directory,origin,c,s):
    if not specs:
        return {}
    parent,maps=sync()
    result={}
    for name,spec in specs.items():
        inst=asset(directory,'MI_'+name,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew)
        MAT.set_material_instance_parent(inst,parent)
        def param(kind,key,value):
            setter=getattr(MAT,'set_material_instance_'+kind+'_parameter_value')
            # UE 5.6 returns false even after a successful edit. Verify the stored value.
            setter(inst,key,value)
            saved=getattr(MAT,'get_material_instance_'+kind+'_parameter_value')(inst,key)
            if kind=='scalar':
                ok=abs(saved-value)<.0001
            elif kind=='vector':
                ok=all(abs(getattr(saved,k)-getattr(value,k))<.0001 for k in 'rgba')
            else:
                ok=saved==value
            ensure(ok,name+' parameter '+key)
        param('texture','PackedSurface',maps[spec['finish']])
        rgb=[(int(spec['color'][i:i+2],16)/255)**2.2 for i in (0,2,4)]
        param('vector','BaseTint',ue.LinearColor(*rgb,1))
        param('vector','BuildingAxis',ue.LinearColor(c,s,0,1))
        param('vector','AnchorCm',ue.LinearColor(origin.x,origin.y,origin.z,1))
        for key,field in [('RepeatMetres','repeat'),('Metallic','metallic'),
                          ('Roughness','roughness'),('Relief','relief')]:
            param('scalar',key,float(spec[field]))
        param('scalar','Fill',{'Oak':.135,'Maple':.145,'Floor':.105,'Tile':.13,'Metal':.09}.get(name,.042))
        MAT.update_material_instance(inst)
        ensure(LIB.save_loaded_asset(inst,False),'Saving instance '+name)
        result[name]=inst
    return result
