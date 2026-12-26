"""UE commandlet. Only replaces tagged actors in the independent Y19 level."""
import collections
import hashlib
import json
import math
import sys
import unreal as ue

sys.path.insert(0,ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())+'/Tools')
import import_ue as imp
from SurfaceLibrary import import_surfaces
from import_ue import ROOT, ACTORS, LEVELS, LIB, ensure

out=ROOT/'Build/Y19'
data=json.loads((out/'plan.json').read_bytes())
revision=hashlib.sha256((ROOT/'Data/Buildings/Jiading/Y19.json').read_bytes()+
                        (ROOT/'Data/Jiading/campus.json').read_bytes()).hexdigest()
ensure(data['revision']==revision,'Input changed during generation. Rebuild Y19.')
imp.DST='/Game/ASchool/Buildings/Y19'
level=imp.DST+'/Y19'
tag='ASchoolDormY19'
LIB.make_directory(imp.DST)
if LIB.does_asset_exist(level):
    ensure(LEVELS.load_level(level),'Cannot load Y19')
else:
    ensure(LEVELS.new_level(level),'Cannot create Y19')

for actor in ACTORS.get_all_level_actors():
    if actor.actor_has_tag(tag):
        ensure(ACTORS.destroy_actor(actor),'Could not replace '+actor.get_name())

colors=dict(Wall='EEE9DE',Shell='EBE4D6',Tint='A9BFBC',Accent='247979',Stone='C0BEAE',
            Floor='C2C8C7',Lawn='90A980',Rail='81949A',Tread='CFC7B6',Panel='FFF7E2',
            Glass='91A7C5',Frost='5A748D',Fan='E0DDDA',Metal='36474B',Tile='B2CFCC',Porcelain='F3F1E6',
            BathDoor='438684',Wood='BE8956',Trim='758481',Mirror='88ABBA',
            Iron='36515A',Oak='AB754B',Maple='E2BA84',Linen='FCF5E4',Strip='FFF2CD',
            Denim='517B99',Sage='83A594',Rust='C48566',Pad='315A58',ClayBook='AE5944')
if data.get('vent_height'):
    colors['Vent']='FFFFFF'


def vent_pattern(height):
    # Integrate the repeating rectangular profile over the pixel footprint.
    # At <= 2.3 pixels per pitch use the mean coverage, independent of phase.
    def tint(slot):
        color=data['surfaces'][slot]['color']
        return ','.join(f'{(int(color[i:i+2],16)/255)**2.2:.7f}' for i in (0,2,4))
    return f"""
        float pitch={height:.7f}/7.0;
        float duty=.024/pitch;
        float phase=(1-P.y)*7-.44;
        float footprint=max(fwidth(phase),.001);
        float detail=1-smoothstep(.18,.44,footprint);
        float3 eye=Parameters.CameraVector;
        float slope=eye.z/max(.15,abs(dot(eye,Parameters.TangentToWorld[2])));
        // View-dependent reveal of the blade's top or underside.
        float reveal=clamp(slope*.071/pitch,duty-1,1-duty);
        float2 width=float2(duty,duty+abs(reveal));
        float2 lo=phase+float2(0,max(0,-reveal))-footprint*.5;
        float2 hi=lo+footprint;
        float2 area=(floor(hi)-floor(lo))*width+min(frac(hi),width)-min(frac(lo),width);
        float2 cover=lerp(width,saturate(area/footprint),detail);
        float3 blade=float3({tint('Cladding')})*.88;
        float edge=min(min(P.x,1-P.x),min(P.y,1-P.y));
        float cavity=lerp(.10,.38,smoothstep(.0,.13,edge));
        float3 back=float3({tint('Metal')})*cavity;
        float underside=lerp(.19,.69,smoothstep(-.06,.06,slope));
        // Keep dark gaps visible in the average after tone mapping.
        float lit=cover.x+(cover.y-cover.x)*underside;
        float3 linearMix=lerp(back,blade,lit);
        float3 perceived=lerp(sqrt(back),sqrt(blade),lit);
        return lerp(perceived*perceived,linearMix,.32+.68*detail);"""


def pattern(name,mat,paint):
    if name not in ('Tile','Wood','Oak','Maple','Floor','Fan','Frost','Vent'):
        return None
    # Analytic material detail. Filter out subpixel lines on distant floors.
    node=mat.create_material_expression(paint,ue.MaterialExpressionCustom,-890,40)
    param=ue.CustomInput()
    param.set_editor_property('input_name','P')
    node.set_editor_property('inputs',[param])
    if name=='Vent':
        source=ue.MaterialExpressionTextureCoordinate
        code=vent_pattern(data['vent_height'])
    elif name=='Fan':
        source=ue.MaterialExpressionTextureCoordinate
        code="""float2 q=P-.5;
        float r=length(q);
        float aa=max(fwidth(r),.002);
        float spoke=cos(32*atan2(q.y,q.x+.00001));
        float lines=smoothstep(.58,.91,spoke)*saturate(1-aa*25);
        float grille=.125+.42*lines+.08*cos(119*r)*saturate(1-aa*33);
        float disc=smoothstep(.085-aa,.085+aa,r)*(1-smoothstep(.46-aa,.46+aa,r));
        return lerp(.86,grille,disc).xxx;"""
    elif name=='Frost':
        source=ue.MaterialExpressionCameraVectorWS
        code="""float sky=saturate(.38-P.z*.68);
        float rim=pow(saturate(1-abs(dot(P,Parameters.TangentToWorld[2]))),3);
        return lerp(float3(.38,.43,.53),float3(.99,1.06,1.15),sky)+rim*.32;"""
    elif name in ('Wood','Oak','Maple'):
        source=ue.MaterialExpressionTextureCoordinate
        code="""float a=P.x*150+sin(7*P.y+sin(P.x*30))*1.9;
        float g=sin(a+sin(a*1.31))*.048+sin(a*3.42)*.025+sin(a*.21)*.06;
        return (1+g*saturate(1-fwidth(P.x)*50)).xxx;"""
    else:
        source=ue.MaterialExpressionWorldPosition
        size=30 if name=='Tile' else 60
        code=f"""float3 d=P-float3({origin.x},{origin.y},{origin.z});
        float3 q=float3(d.x*{c}+d.y*{s},d.y*{c}-d.x*{s},d.z)/{size}.0;
        float3 fw=fwidth(q);
        float3 dist=abs(frac(q+.5)-.5);
        float3 seam=(1-smoothstep(.003,.006+fw*.7,dist))*step(.00001,fw)*saturate(1-fw*8);
        float v=1-max(max(seam.x,seam.y),seam.z)*.31;
        return v.xxx;"""
    node.set_editor_property('code',code)
    coords=mat.create_material_expression(paint,source,-1200,40)
    ensure(mat.connect_material_expressions(coords,'',node,'P'),'Pattern input')
    return node


def material(name):
    directory=imp.DST+'/Materials'
    path=directory+'/M_'+name
    paint=LIB.load_asset(path) if LIB.does_asset_exist(path) else imp.TOOLS.create_asset(
        'M_'+name,directory,ue.Material,ue.MaterialFactoryNew())
    paint.set_editor_property('used_with_instanced_static_meshes',True)
    mat=ue.MaterialEditingLibrary
    mat.delete_all_material_expressions(paint)
    detail=pattern(name,mat,paint)
    rgb=[(int(colors[name][i:i+2],16)/255)**2.2 for i in (0,2,4)]
    # Low-cost ambient fill for the enclosed whitebox, shared by all six floors.
    fill={'Floor':.115,'Lawn':.035,'Tread':.19,'Panel':2.3,'Strip':1.6,'Frost':.22,'Vent':.042}.get(name,.155)
    for y0,power,prop in [(-200,1.,ue.MaterialProperty.MP_BASE_COLOR),
                          (80,fill,ue.MaterialProperty.MP_EMISSIVE_COLOR)]:
        node=mat.create_material_expression(paint,ue.MaterialExpressionConstant3Vector,-340,y0)
        node.set_editor_property('constant',ue.LinearColor(*(v*power for v in rgb),1))
        if detail:
            mix=mat.create_material_expression(paint,ue.MaterialExpressionMultiply,-150,y0)
            ensure(mat.connect_material_expressions(node,'',mix,'A'),'Material color')
            ensure(mat.connect_material_expressions(detail,'',mix,'B'),'Material grain')
            node=mix
        ensure(mat.connect_material_property(node,'',prop),'Missing material input')
    def scalar(value,prop,y):
        node=mat.create_material_expression(paint,ue.MaterialExpressionConstant,-340,y)
        node.set_editor_property('r',value)
        ensure(mat.connect_material_property(node,'',prop),'Missing scalar material input')
    if name=='Glass':
        paint.set_editor_property('blend_mode',ue.BlendMode.BLEND_TRANSLUCENT)
        paint.set_editor_property('translucency_lighting_mode',ue.TranslucencyLightingMode.TLM_SURFACE)
        scalar(.28,ue.MaterialProperty.MP_OPACITY,320)
    scalar({'Metal':.32,'Glass':.12,'Frost':.21,'Vent':.56,'Tile':.45,'Porcelain':.29,'Mirror':.1,
            'Wood':.54,'Maple':.5,'Oak':.54,'Iron':.43}.get(name,.82),ue.MaterialProperty.MP_ROUGHNESS,-40)
    if name in ('Metal','Mirror','Iron'):
        scalar(.35 if name=='Iron' else .62,ue.MaterialProperty.MP_METALLIC,260)
    if name=='Vent':
        scalar(.14,ue.MaterialProperty.MP_SPECULAR,260)
    mat.recompile_material(paint)
    ensure(LIB.save_loaded_asset(paint,False),'Cannot persist '+name)
    return paint
cube=LIB.load_asset('/Engine/BasicShapes/Cube')
batch_class=ue.load_class(None,'/Script/ASchool.DormBatch')
ensure(cube and batch_class,'Build ASchoolEditor before importing')
ref=data['reference']
x,y,z=ref['center']
origin=ue.Vector(y*100,x*100,z*100)
yaw=-ref['axis']
rotation=ue.Rotator(roll=0,pitch=0,yaw=yaw)
c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))

def world(u,v,h):
    return ((y+c*v-s*u)*100,(x+s*v+c*u)*100,(z+h)*100)

def spawn(cls,name,pos=origin,rot=rotation):
    actor=ACTORS.spawn_actor_from_class(cls,pos,rot)
    ensure(actor,'Could not create '+name)
    actor.set_actor_label('Y19_'+name)
    actor.set_editor_property('tags',[ue.Name(tag)])
    return actor

def transform(bounds):
    a,b,p,q,lo,hi=bounds
    return ue.Transform(location=ue.Vector((p+q)*50,(a+b)*50,(lo+hi)*50),
                        scale=ue.Vector(q-p,b-a,hi-lo))

groups=collections.defaultdict(list)
for mat,*bounds in data['boxes']:
    mode='Static'
    if mat in ('Louvre','Bracket','Baluster','Hanger','Fan'):
        mode='FineExterior'
    elif mat in ('Pipe','Unit','Fascia','Soffit'):
        mode='Exterior'
    groups[mode,mat].append((transform(bounds),0,0))
for index,control in enumerate(data['controls'],1):
    groups['Target',control['kind']].append((transform(control['target']),index,0))
    for mat,*bounds in control['parts']:
        groups['Slide',mat].append((transform(bounds),index,control['travel']*100))
beds=data.get('furniture')
if beds:
    unit=beds['module']
    for u,v,z0,du,dv,palette in beds['instances']:
        def place(a,b,d,e,lo,hi):
            return transform([*sorted((u+du*d,u+du*e)),*sorted((v+dv*a,v+dv*b)),z0+lo,z0+hi])
        # One collision volume per bed, independent of visible detail.
        proxy=place(0,unit['length'],0,unit['width'],0,unit['height'])
        groups['Blocker','Metal'].append((proxy,0,0))
        for name,fine,*bounds in unit['parts']:
            if name=='Duvet':
                name=('Denim','Sage','Rust')[palette]
            groups['Detail' if fine else 'Furniture',name].append((place(*bounds),0,0))
paints=import_surfaces.build(data.get('surfaces',{}),imp.DST+'/Materials',origin,c,s)
paints.update({key:material(key) for key in colors if key not in paints})
shapes={'PorcelainRound':('Cylinder','Porcelain'),'ChromeRound':('Cylinder','Trim'),
        'Pipe':('Cylinder','Cladding'),'Bracket':('Cube','Metal'),'Baluster':('Cube','Metal'),
        'Unit':('Cube','Shell'),'Louvre':('Cube','Cladding'),
        'Vent':('Cube','Vent' if data.get('vent_height') else 'Metal'),
        'Soffit':('Cube','Shell'),'Hanger':('Cube','Metal'),
        'PorcelainBowl':('Sphere','Porcelain'),'Pillow':('Sphere','Linen')}
for (mode,name),rows in groups.items():
    actor=spawn(batch_class,mode+'_'+name)
    comp=actor.get_component_by_class(ue.InstancedStaticMeshComponent)
    transforms,ids,travel=map(list,zip(*rows))
    if mode in ('Slide','Target'):
        actor.set_editor_property('controls',ids)
    if mode=='Slide':
        actor.set_editor_property('travel',travel)
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
    if mode=='Target':
        actor.set_editor_property('kind',name)
    if mode=='Static' and name=='Panel':
        actor.set_editor_property('kind','Ceiling')
    if mode in ('Target','Blocker'):
        comp.set_visibility(False)
    shape,paint=shapes.get(name,('Cube',name))
    comp.set_static_mesh(cube if shape=='Cube' else LIB.load_asset('/Engine/BasicShapes/'+shape))
    comp.set_material(0,paints['Metal' if mode=='Target' else paint])
    comp.set_cast_shadow(mode not in ('Target','Blocker','Detail','FineExterior') and name not in ('Lawn','Panel','Glass','Strip'))
    if name in ('Panel','Strip') or mode in ('Furniture','Detail','FineExterior','Exterior'):
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    if mode=='FineExterior':
        comp.set_cull_distances(0,8500 if name in ('Baluster','Fan') else 3300)
    if mode in ('Furniture','Detail'):
        comp.set_cull_distances(0,1600 if mode=='Detail' else 4500)
    comp.add_instances(transforms, False, False, False)
    ensure(comp.get_instance_count()==len(transforms),name+' incomplete instances')
    actor.modify()

for i,(u,v,h,size,label) in enumerate(data['signs']):
    sign=spawn(ue.TextRenderActor,'Sign_'+str(i),ue.Vector(*world(u,v,h)),
               ue.Rotator(roll=0,pitch=0,yaw=yaw+180))
    text=sign.get_component_by_class(ue.TextRenderComponent)
    text.set_text(label)
    text.set_world_size(size*100)
    text.set_horizontal_alignment(ue.HorizTextAligment.EHTA_CENTER)
    text.set_vertical_alignment(ue.VerticalTextAligment.EVRTA_TEXT_CENTER)
    text.set_cast_shadow(False)

day=spawn(ue.load_class(None,'/Script/ASchool.SchoolDaylight'),'Daylight',ue.Vector(),ue.Rotator())
if 'Screen' in paints:
    # Match the courtyard's cooler daylight without changing the campus lighting class.
    sun=day.get_component_by_class(ue.DirectionalLightComponent)
    sun.set_light_color(ue.LinearColor(.87,.93,1.,1))
    sun.set_intensity(5.3)
    sky=day.get_component_by_class(ue.SkyLightComponent)
    sky.set_light_color(ue.LinearColor(.88,.93,1.,1))
    day.modify()
start=world(*data['spawn'])
spawn(ue.PlayerStart,'Start',ue.Vector(start[0],start[1],start[2]+96))
settings=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world().get_world_settings()
settings.set_editor_property('default_game_mode',ue.load_class(None,'/Script/ASchool.DormMode'))
ensure(LEVELS.save_current_level(),'Could not save Y19')
(out/'route.txt').write_text(''.join('%.4f %.4f %.4f %.5f %s\n'%(*world(u,v,h),yaw+angle,label)
                                     for u,v,h,angle,label in data['route']),encoding='ascii')
report=dict(level=level,revision=revision,batches=len(groups),instances=sum(map(len,groups.values())),
            surfaces=len(data.get('surfaces',{})),
            beds=len(beds['instances']) if beds else 0,
            controls=len(data['controls']),interactions=sum(r[4].startswith(('Open','Close')) for r in data['route']),
            route=len(data['route']),rooms=sum(r['kind']=='room' for r in data['rooms']))
(ROOT/'Saved/Y19.json').write_text(json.dumps(report),encoding='utf8')
ue.log('Y19 generated '+str(report))
