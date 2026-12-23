"""Blender 4.5 background modelling, shared FBX export and Cycles look-development."""
import bpy, json, math, random, sys
from mathutils import Vector
from pathlib import Path
from collections import defaultdict

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Tools'))
from generate import DEFAULT, School

import copy
from campus import LAYOUT, prepare, read, foundation, ART
residence = '--residence' in sys.argv
if residence:
    data=read(LAYOUT)
    templates,yard=prepare(data)
    src,art=templates['dorm'],ART
else:
    src,art=School(read(DEFAULT)).build(),root/'Art'
atlas = json.loads((art/'labels.json').read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rng = random.Random(25)
materials, spec = {}, {}
mats = {
    "Brick":("a45034",.76,0,2.4),"Plaster":("e5e0d4",.77,0,2.5),
    "Oak":("c28a56",.45,0,1.22),"Pavers":("c4bfb4",.74,0,3.2),
    "Terrazzo":("d6d2bf",.34,0,2.4),"Grass":("698850",.85,0,3.5),
    "Signs":("16383c",.43,.12,0),"Glass":("7ea5ad",.1,0,0),
    "Metal":("30434a",.32,.54,0),"Brass":("c49954",.28,.67,0),
    "Stone":("d4cdb8",.63,0,2),"Board":("20443c",.7,0,0),
    "Ceiling":("dadad1",.79,0,2.4),"Diffuser":("f4efe2",.48,0,0),
    "Bulb":("fff4d8",.28,0,0),"Door":("915636",.48,0,0),
    "Trim":("3f6966",.52,.12,0),"Bark":("533926",.83,0,0),
    "Hedge":("405d2a",.83,0,0),"Paper":("efead9",.82,0,0),
    "Chalk":("20443c",.74,0,0)
}
for i,col in enumerate(["44642b","628437","79983e","345c32","90a644"]):
    mats["Leaf"+str(i)] = (col,.78,0,0)


def color(s):
    return tuple((int(s[i:i+2],16)/255)**2.2 for i in [0,2,4])+(1.,)


def make_material(key):
    if key in materials:
        return materials[key]
    col, rough, metal, scale = mats[key]
    mat = bpy.data.materials.new('AS_'+key)
    materials[key] = mat
    spec[key] = dict(tint=col,rough=rough,metal=metal,texture=key if scale or key in ('Signs','Chalk') else '')
    mat.diffuse_color = color(col)
    mat.use_nodes = True
    nt = mat.node_tree
    shader = nt.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = color(col)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = rough
    def tex(prefix, y):
        node=nt.nodes.new('ShaderNodeTexImage')
        node.location=(-600,y)
        node.image=bpy.data.images.load(str(art/'Surfaces'/f'{prefix}_{key}.png'),check_existing=True)
        if prefix!='T':
            node.image.colorspace_settings.name='Non-Color'
        return node.outputs[0]
    if scale or key in ('Signs','Chalk'):
        nt.links.new(tex('T',380),shader.inputs['Base Color'])
    if scale:
        nt.links.new(tex('R',70),shader.inputs['Roughness'])
        norm=nt.nodes.new('ShaderNodeNormalMap')
        norm.location=(-250,-180)
        norm.inputs['Strength'].default_value=.6
        nt.links.new(tex('N',-240),norm.inputs['Color'])
        nt.links.new(norm.outputs[0],shader.inputs['Normal'])
    if key=='Bulb':
        shader.inputs['Emission Color'].default_value=color('fff1d6')
        shader.inputs['Emission Strength'].default_value=2.2
    if key=='Glass':
        shader.inputs['Alpha'].default_value=.18
        shader.inputs['Metallic'].default_value=.5
        mat.surface_render_method='DITHERED'
    return mat


class Part:
    def __init__(self):
        self.verts=[]; self.faces=[]; self.keys=[]; self.uv=[]
        self.contact={}
    def polygon(self, indices, mat, coords=None):
        self.faces.append(indices)
        self.keys.append(mat)
        # Even flat-colour triangles need two independent UV directions for UE tangents.
        self.uv.extend(coords or [(0,0),(1,0),(1,1),(0,1)][:len(indices)])
    def box(self,x,y,z,w,d,h,key,sign=None):
        start=len(self.verts)
        pts=[(x+u*w/2,y+v*d/2,z+t*h/2) for t in (-1,1) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.verts.extend(pts)
        for face,axes in [((0,3,2,1),(0,1)),((4,5,6,7),(0,1)),((0,1,5,4),(0,2)),
                          ((2,3,7,6),(0,2)),((1,2,6,5),(1,2)),((3,0,4,7),(1,2))]:
            mat=key
            uv=None
            if w>=2*src.a and d>=2*src.b and axes==(0,1) and key in ('Terrazzo','Stone'):
                # A slab's underside is the ceiling of the storey below it.
                level = round((z+h/2)/src.h)
                if face[0]==0 and z>0:
                    mat='Ceiling'
                    level=src.f+level-1 if src.plans else src.f
                if mat in ('Ceiling','Terrazzo'):
                    rows=2**math.ceil(math.log2(src.f if src.plans else (src.f+1)/2))
                    self.contact[len(self.uv)]=[
                        ((level%2+.5+pts[k][0]/(2*src.a+2))/2,
                         1-(level//2+.5-pts[k][1]/(2*src.b+2))/rows) for k in face]
                uv=[(pts[k][0]/mats[mat][-1],pts[k][1]/mats[mat][-1]) for k in face]
            elif sign and axes==(sign[0]-5,2):
                mat="Signs"
                labels=sign[2] if len(sign)>2 else atlas
                i=labels['names'].index(sign[1])
                nx,ny=labels['cols'],labels['rows']
                uv=[((i%nx+u)/nx,1-(i//nx+1-v)/ny) for u,v in ((0,0),(1,0),(1,1),(0,1))]
            elif key=='Board' and max(w,d)>2 and axes==((0,2) if w>d else (1,2)):
                mat='Chalk'
                uv=[(0,0),(1,0),(1,1),(0,1)]
            elif mats[key][-1]:
                factor=mats[key][-1]
                uv=[(pts[k][axes[0]]/factor,pts[k][axes[1]]/factor) for k in face]
            self.polygon([start+k for k in face],mat,uv)
    def foliage(self,x,y,z,w,d,h):
        # Dense overlapping leaf sprays at a variety of inclinations.
        for i in range(118 if w>1 else 36):
            angle=rng.random()*math.tau
            t=rng.uniform(-1,1)
            r=math.sqrt(1-t*t)*rng.uniform(.17,.51)
            p=Vector((x+w*math.sin(angle)*r,y+d*math.cos(angle)*r,z+h*t*.44))
            key='Leaf'+str(rng.choice((0,3,1) if t<0 else (1,2,4,0)))
            sz=rng.uniform(.11,.21)*w
            u=Vector((math.cos(angle),-math.sin(angle),rng.uniform(-.3,.3)))*sz
            v=Vector((math.sin(angle)*.5,math.cos(angle)*.5,rng.uniform(-.8,.8)))*sz
            base=len(self.verts)
            self.verts.extend([p+u,p+v,p-u,p-v,p+Vector((0,0,.12))])
            for j in range(4):
                self.polygon([base+j,base+(j+1)%4,base+4],key)
    def finish(self,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        keys=list(dict.fromkeys(self.keys))
        for key in keys:
            mesh.materials.append(make_material(key))
        indices={key:i for i,key in enumerate(keys)}
        mesh.polygons.foreach_set('material_index',[indices[k] for k in self.keys])
        layer=mesh.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv',[f for pair in self.uv for f in pair])
        if self.contact:
            second=mesh.uv_layers.new(name='Contact',do_init=True)
            for offset,coords in self.contact.items():
                for i,coord in enumerate(coords):
                    second.data[offset+i].uv=coord
            mesh.uv_layers.active_index=0
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        sc.collection.objects.link(obj)
        if not name.startswith(('Grove','Axis','Operable','SiteGround','Interior','Far','Cover','River','Street','Block')):
            bevel=obj.modifiers.new('Soft edges','BEVEL')
            bevel.width=.006 if name.startswith('Room') else .011
            bevel.segments=2
            bevel.limit_method='ANGLE'
            bevel.harden_normals=True
            bevel.use_clamp_overlap=True
        return obj


parts=defaultdict(Part)
mapping={1:'Pavers',2:'Brick',3:'Terrazzo',4:'Oak',6:'Glass',7:'Bulb',8:'Grass'}
tones={'eee7d7':'Plaster','233e46':'Metal','46706c':'Trim','204b43':'Board',
       'c6bda9':'Stone','c99052':'Oak'}
if residence:
    for col,name in [('6e91ae','Denim'),('71948c','Sage'),('d6c6ab','Ivory')]:
        tones[col]=name
        mats[name]=(col,.86,0,0)
    tones.update(efead9='Paper',faf5e7='Paper')
for x,y,z,w,d,h,col,k,m,tag in src.items:
    level=max(1,min(src.f,1+int(z/src.h)))
    group='Building'+str(level)
    key=mapping.get(m,tones.get(col,'Stone'))
    if k in (2,3):
        group='Operable'
        key='Door' if k==2 else 'Glass'
    elif k==4:
        parts['Grove'+('E' if x>0 else 'W')+('S' if y<0 else 'N')].foliage(x,y,z,w,d,h)
        continue
    elif col=='634635':
        key='Bark'
        group='Garden'
    elif col=='507740':
        key='Hedge'
        group='Garden'
        for j in range(int(w*4)):
            for offset in (-.29,.22):
                parts['GroveHedge'].foliage(x-w/2+.2+j*.25,y+offset,z+.21,.76,.7,.28)
    elif (z<-.02 and key!='Terrazzo') or abs(y)>src.b+3.2:
        group='Garden'
    elif level in src.plans and abs(x)<=src.a and abs(y)<=src.b:
        for room in src.plans[level].rooms:
            a,b,u,v=room.rect
            if a < x < u and b < y < v and w<=u-a and d<=v-b:
                group=f"Room_{room.id}"
                break
    elif level not in src.plans and abs(y)>src.c and abs(x)>src.l and abs(x)<src.a and abs(y)<src.b-.3 and w<=src.w:
        i=int((abs(x)-src.l)/src.w)
        group=f"Room{level}_{'L' if x<0 else 'R'}{i}_{'A' if y<0 else 'B'}"
    elif abs(x)>src.a:
        group='StairLeft' if x<0 else 'StairRight'
    if (residence and group.startswith('Room') and k in (0,1) and m!=7
            and w<src.w-.1 and h<2.5 and src.c+.3<abs(y)<src.b-.22):
        group='Interior'+str(level)
    part=parts[group]
    if key=='Bulb' and w>1:
        # Recessed twin diffusers with a powder-coated rim and a slim central divider.
        part.box(x,y,z+.021,w+.058,d+.06,.068,'Diffuser')
        for s in (-1,1):
            part.box(x,y+s*d*.238,z-.023,w-.052,d*.42,.026,'Bulb')
            part.box(x,y+s*(d/2+.011),z-.018,w+.06,.021,.04,'Metal')
    elif key=='Bulb':
        part.box(x,y,z,w,d,h,'Diffuser')
        for s in (-1,1):
            for t in (-1,1):
                part.box(x+s*(w/2-.008),y+t*(d/2-.008),z,.029,.029,h,'Metal')
    elif k in (5,6):
        part.box(x,y,z,w,d,h,'Metal',(k,tag))
    elif col=='233e46' and m==0 and .03<w<.05 and d in (.36,.29):
        # Replace block legs with tubular steel legs and a foot rail.
        for offset in (-1,1):
            part.box(x,y+offset*(d/2-.024),z,.028,.028,h,'Metal')
        part.box(x,y,z-h/2+.06,.031,d,.03,'Metal')
    else:
        part.box(x,y,z,w,d,h,key)
        if col=='daa769':
            part.box(x,y,z-.105,w-.11,d-.07,.12,'Trim')
            if rng.random()<.16:
                part.box(x-.08,y,z+.042,.226,.29,.014,'Paper')
                part.box(x-.08,y,z+.052,.226,.29,.006,rng.choice(['Board','Trim','Stone']))
                part.box(x+.083,y+.025,z+.039,.009,.16,.008,'Metal')
        if k==2:
            part.box(x-.40,y,z-.07,.045,.17,.25,'Brass')
        if key=='Board' and w>d:
            side=1 if y>0 else -1
            if level in src.plans:
                side=1 if any(r.side=='south' and abs(r.line[1]+.2-y)<.01 and
                              r.rect[0]<x<r.rect[2] for r in src.plans[level].rooms) else -1
            part.box(x,y,z+h/2+.21,1.16,.11,.12,'Paper')
            part.box(x-.48,y+side*.074,z+h/2+.21,.082,.046,.05,'Metal')
            for px in (x-w/6,x+w/6):
                part.box(px,y+side*.033,z,.014,.012,h,'Metal')
            for j in range(3):
                part.box(x+.44+j*.13,y+side*.09,z-h/2-.016,.085,.018,.016,'Paper')
        if k==1 and col=='aa583d' and h==.97:
            part.box(x,y+math.copysign(.19,y),z-.34,w,.095,.044,'Stone')
        if col=='46706c' and h==.86:
            part.box(x,y,z-.39,w,.06,.09,'Metal')

for num,x,y,z,_,_ in src.rooms:
    level=round(z/src.h)+1
    if level in src.plans:
        continue
    part=parts[f'Building{level}']
    for s in (-1,1):
        part.box(x+s*(src.w/2-.10),y,z+.062,.045,src.d-.17,.125,'Metal')
    if residence: continue
    part.box(x, y, z+src.h-.38,.055,2.55,.056,'Metal')
    part.box(x, y, z+src.h-.5,.36,.26,.15,'Paper')
    part.box(x, y-math.copysign(.135,y), z+src.h-.5,.108,.047,.081,'Metal')

# Roof edging and facade downpipes. Keep doorways and stair openings clear.
for side in (-1,1):
    for x in (-src.a+.23,src.a-.23):
        parts['Roof'].box(x,side*(src.b+.50),src.h*src.f/2,.096,.105,src.h*src.f,'Metal')
    parts['Roof'].box(side*(src.l-.34),-src.b-.42,src.h*src.f/2+1.64,.055,.16,src.h*src.f-3.32,'Brass')

if residence:
    mats['DistantPane']=('405761',.34,.16,0)
    # Share facade dimensions (including the entrance sign) with the detailed
    # levels. Only the window infill needs to blend to reveal the interior.
    for kind,block in templates.items():
        shell=parts['Far'+kind.title()]
        covers=parts['Cover'+kind.title()]
        a,b,l,w,h=block.a,block.b,block.l,block.w,block.h
        top=h*block.f
        names=sorted({item[-1] for item in block.items if item[7] in (5,6)})
        label_info=dict(names=names,cols=4,rows=math.ceil(len(names)/4))
        for x,y,z,dx,dy,dz,col,k,m,tag in block.items:
            if k==3:
                # An unshadowed screen just outside each glass panel.
                covers.box(x,y+math.copysign(.045,y),z,dx+.014,.012,dz+.016,'DistantPane')
                continue
            if not (abs(y)>=b-.01 and abs(y)<=b+3.1 and abs(x)<a+.5 or z>=top-.02):
                continue
            if col=='507740' or (z<.35 and abs(y)>b+2 and dx>5):
                continue
            key=mapping.get(m,tones.get(col,'Stone'))
            shell.box(x,y,z,dx,dy,dz,key,(k,tag,label_info) if k==5 else None)
            if k==1 and col=='aa583d' and dz==.97:
                shell.box(x,y+math.copysign(.19,y),z-.34,dx,.095,.044,'Stone')
        for s in (-1,1):
            shell.box(s*(a+2.1),.5,top/2,4.4,7.42,top,'Brick')
            shell.box(s*a,0,top/2,.18,2*b,top,'Plaster')
            shell.box(s*l,0,top/2,.18,2*b,top,'Plaster')
            shell.box(s*(l-.34),-b-.42,top/2+1.64,.055,.16,top-3.32,'Brass')
            for side in (-1,1):
                shell.box(s*(a-.23),side*(b+.50),top/2,.096,.105,top,'Metal')
                if kind=='teaching':
                    shell.box(s*(a/2+2),side*(b+2.7),.16,a-6,1.24,.34,'Stone')
                    shell.box(s*(a/2+2),side*(b+2.7),.59,a-6.3,.96,.54,'Hedge')
        shell.box(0,0,h-.1,2*l,2*b,.2,'Plaster')
        shell.box(0,0,-.1,2*a,2*b,.2,'Plaster')
        print(kind,'far triangles',2*(len(shell.faces)+len(covers.faces)))
    from river_mesh import emit
    emit(parts,yard.rivers,mats,yard.lakes,yard.size)
    from street_mesh import emit as emit_streets
    emit_streets(parts,yard,mats)
    for x,y,z,w,d,h,col,k,m,tag in yard.items:
        if (yard.streets or yard.spaces) and m==1: continue
        if tag in ('pole','streetlight','avenue'): continue
        if m==8 or tag=='guard': continue
        if tag=='bridge':
            parts['RiverBridge'+str(int(y//40)+5)].box(x,y,z,w,d,h,mapping.get(m,tones.get(col,'Stone')))
            continue
        if k==4:
            parts[f'GroveSite{int((x+yard.size[0]/2)//60)}_{int((y+yard.size[1]/2)//57)}'].foliage(x,y,z,w,d,h)
        else:
            key='Bark' if col=='634635' else mapping.get(m,tones.get(col,'Stone'))
            parts['SiteGround'].box(x,y,z,w,d,h,key)
    for i,p in enumerate(data['buildings']):
        base=copy.copy(templates[p['type']])
        base.items=[]
        foundation(base,p['position'][2])
        for x,y,z,w,d,h,*_ in base.items:
            parts[f'Base{i}'].box(x,y,z,w,d,h,'Stone')
    school=templates['teaching']
    for s in (-1,1):
        for t in (-1,1):
            parts['Planters'].box(s*(school.a/2+2),t*(school.b+2.7),.49,school.a-6.3,.96,.35,'Hedge')

# Locator boxes are never drawn. They calibrate importer axes, scale and origin.
for name,xyz in [('AxisOrigin',(0,0,0)),('AxisEast',(4,0,0)),('AxisNorth',(0,4,0)),('AxisTop',(0,0,4))]:
    parts[name].box(*xyz,.1,.1,.1,'Metal')
for name,part in parts.items():
    ob=part.finish(name)
    if name.startswith('Axis'):
        ob.hide_render=True
    ob.select_set(name!='Operable')

sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1.0
(art/'palette.json').write_text(json.dumps(spec,indent=2),encoding='utf-8')
if '--skip-fbx' not in sys.argv:
    bpy.ops.export_scene.fbx(filepath=str(art/'Campus.fbx'),use_selection=True,object_types={'MESH'},
        axis_forward='-Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        use_mesh_modifiers=True,mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False,
        path_mode='STRIP',use_custom_props=False)
    print('FBX OK',len(parts)-1,'meshes')

world=bpy.data.worlds.new("Late summer")
sc.world=world
world.use_nodes=True
nt=world.node_tree
sky=nt.nodes.new("ShaderNodeTexSky")
sky.sky_type='NISHITA'
sky.sun_elevation=math.radians(32)
sky.sun_rotation=math.radians(216)
sky.sun_disc=False
sky.altitude=100
sky.air_density=1.3
nt.links.new(sky.outputs[0],nt.nodes['Background'].inputs[0])
nt.nodes['Background'].inputs[1].default_value=.23
sun=bpy.data.lights.new('Sun','SUN')
sun.energy=4.7
sun.color=(1,.845,.69)
sun.angle=math.radians(2.7)
light=bpy.data.objects.new('Sun',sun)
sc.collection.objects.link(light)
light.rotation_euler=Vector((.66,.79,-.78)).to_track_quat('-Z','Y').to_euler()
for number,x,y,z,_,_ in src.rooms:
    light=bpy.data.lights.new('Ceiling','AREA')
    light.energy=240
    light.shape='RECTANGLE'
    light.size=4.3
    light.size_y=3.4
    light.color=(1,.95,.86)
    ob=bpy.data.objects.new('Ceiling '+str(number),light)
    sc.collection.objects.link(ob)
    ob.location=(x,y,z+src.h-.41)

def cam(name,at,look,lens):
    ob=bpy.data.objects.new(name,bpy.data.cameras.new(name))
    sc.collection.objects.link(ob)
    ob.location=at
    ob.rotation_euler=(Vector(look)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    ob.data.lens=lens
    ob.data.clip_end=400
    return ob

ext=cam("Arrival",(-.86,-src.b-32,2.16),(0,0,src.h*src.f*.44),23)
room=cam("Classroom",(-src.l-.55,-src.b+.53,1.65),(-src.l-src.w*.58,-src.c,1.33),21)
sc.camera=ext
sc.render.engine='CYCLES'
sc.cycles.samples=12
sc.cycles.use_denoising=True
sc.cycles.max_bounces=5
sc.cycles.transparent_max_bounces=8
sc.render.resolution_x=1440
sc.render.resolution_y=810
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.42
prefs=bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type='OPTIX'
    prefs.get_devices()
    for device in prefs.devices:
        device.use=device.type=='OPTIX'
    if any(d.use for d in prefs.devices):
        sc.cycles.device='GPU'
except (TypeError,RuntimeError):
    pass
bpy.context.preferences.filepaths.save_version=0
for ob in sc.objects:
    ob.select_set(False)
    if ob.name.startswith('Axis'): ob.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(art/('Residence.blend' if residence else 'Teaching01.blend')),relative_remap=True,compress=True)
if '--render-campus' in sys.argv:
    for key,camera in [('Blender_Exterior',ext),('Blender_Room',room)]:
        sc.camera=camera
        sc.render.filepath=str(root/'Preview'/f'{key}.png')
        bpy.ops.render.render(write_still=True)
print('CAMPUS READY')
