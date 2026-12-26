"""Campus layout and reusable dormitory model. All distances in metres."""
import hashlib
import copy
import io
import json
import math
import random
import re
import sys
from pathlib import Path

if __package__:
    from . import streets, environment
    from .generate import School, ROOT, DEFAULT, FRAME, TRIM, WOOD, STONE, WALL, LIGHT
    from .rivers import compile_channels, compile_lakes
    from .layout import check, fields, number, array
else:
    import streets
    import environment
    from generate import School, ROOT, DEFAULT, FRAME, TRIM, WOOD, STONE, WALL, LIGHT
    from rivers import compile_channels, compile_lakes
    from layout import check, fields, number, array

LAYOUT = ROOT/'Data/campus.json'
DORM = ROOT/'Data/dorm_01.json'
ART = ROOT/'Art/Residence'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


class Building(School):
    def grounds(self):
        # The teaching mesh retains the low planter rims from the single-building scene.
        for s in (-1,1):
            for t in (-1,1):
                self.box(s*(self.a/2+2),t*(self.b+2.7),-.02,self.a-6,1.24,.34,STONE)


class Dorm(Building):
    def grounds(self):
        pass

    def __init__(self, cfg):
        fields(cfg, ('name','floors','floor_height','rooms_per_wing','room_width',
                     'room_depth','corridor_width','lobby_width'))
        super().__init__(dict(cfg,desk_rows=1,desk_columns=1))

    def facade(self,x,s,z):
        start=len(self.items)
        super().facade(x,s,z)
        # Rendered mineral stucco, contrasting window bands and projecting fins.
        for i in range(start,len(self.items)):
            b=self.items[i]
            if b[8]==2:
                self.items[i]=(*b[:6],WALL,b[7],0,b[9])
        self.box(x,s*(self.b+.19),z+.26,self.w-.62,.1,.48,TRIM,0)
        for t in (-1,1):
            self.box(x+t*(self.w/2-.46),s*(self.b+.26),z,.17,.63,self.h,STONE,0)
        self.box(x,s*(self.b+.39),z+self.h-.65,self.w-.7,.86,.09,STONE,0)

    def furniture(self,x,middle,s,w,z,*args,**kwargs):
        # Two bunks, four study places and four lockers. The door aisle stays clear.
        def put(dx,v,base,width,depth,height,color,solid=0,mat=0):
            self.box(x+dx,middle+s*v,z+base,width,depth,height,color,solid,mat)
        for j in range(4):
            dx=(j-1.5)*.74+.46
            put(dx,.47,0,.72,.68,2.03,WOOD,1,4)
            put(dx,.825,.07,.685,.035,1.91,'d6c6ab')
            put(dx+.24,.86,.96,.025,.05,.22,FRAME)
            for n in range(3):
                put(dx,.848,1.74+n*.047,.29,.014,.015,FRAME)
        for t in (-1,1):
            bed=t*(w/2-.73)
            for u in (-1,1):
                for v in (1.84,3.97):
                    put(bed+u*.5,v,0,.06,.06,2.06,FRAME)
            for i in (0,1):
                base=.3+i*1.31
                put(bed,2.9,base,1.06,2.14,.095,WOOD,1,4)
                put(bed,2.9,base+.1,1,2.06,.115,'efead9')
                put(bed,3.21,base+.215,.99,1.41,.088,'6e91ae' if i==0 else '71948c')
                put(bed,2.18,base+.215,.71,.39,.106,'faf5e7')
                put(bed,3.70,base+.304,.99,.16,.018,'efead9')
                put(bed,2.9,base-.09,1.01,2.1,.09,FRAME)
            for v in (1.87,2.31):
                put(bed-t*.54,v,0,.042,.042,2,FRAME)
            for n in range(6):
                put(bed-t*.54,2.09,.18+n*.275,.046,.45,.031,FRAME)
            for h in (1.86,2.02):
                put(bed-t*.5,3.13,h,.042,1.64,.043,FRAME)
            for j in (0,1):
                dx=t*(1.03+j*1.16)
                v=self.d-.68
                put(dx,v,.73,1.15,.72,.065,WOOD,1,4)
                for edge in (-.51,.51):
                    put(dx+edge,v,0,.054,.62,.73,FRAME)
                put(dx,v-.69,.43,.42,.42,.055,WOOD,1,4)
                put(dx,v-.88,.47,.42,.05,.41,TRIM)
                for off in (-.17,.17):
                    put(dx+off,v-.69,0,.035,.34,.43,FRAME)
                for n in range(4):
                    put(dx-.39+n*.054,v+.21,.796,.048,.19,.22+.025*(n%3),[TRIM,STONE,FRAME,WOOD][n])
                put(dx+.09,v,.8,.36,.245,.016,'efead9')
            # Curtains either side of each window bank.
            for n in range(7):
                put(t*(w/2-.92-.083*n),self.d-.29-.035*(n%2),.76,.092,.085,self.h-1.39,'6e91ae')


def axes(angle):
    c,s = math.cos(math.radians(angle)),math.sin(math.radians(angle))
    return (c,-s),(s,c)


def project(p,x,y):
    (c,ns),(s,_)=axes(p['rotation'])
    return p['position'][0]+c*x+s*y,p['position'][1]+ns*x+c*y


def height_scale(p,model):
    # Keep a single mesh set per template. The podium is never scaled.
    nominal=model.f*model.h
    requested=p.get('height',nominal)
    number(requested,round(model.f*3.3,3),round(model.f*4.2,3))
    ratio=requested/nominal
    check(.90<=ratio<=1.10 and requested/model.f/(2*model.steps)<=.215,
          f"{p['id']}: height would distort furniture or make stairs too steep")
    return round(ratio,8)


def validate(data,templates,survey=False):
    fields(data,('spawn','buildings'),('streaming','paths','rivers','lakes','size','outlines','environment','spaces'))
    w,h=(number(v,100,5000)/2 for v in array(data.get('size',[360,340]),2))
    stream=data.get('streaming',dict(load=48,unload=60))
    fields(stream,('load','unload'))
    number(stream['load'],12,100)
    number(stream['unload'],stream['load']+5,130)
    check(len(array(data.get('paths',[])))<=512,'too many roads')
    for road in data.get('paths',[]):
        streets.road_spec(road,(w*2,h*2))
    spawn=array(data['spawn'],3)
    for val,limit in zip(spawn,(w-6,h-6,360)):
        number(val,-limit,limit)
    places=array(data['buildings'])
    if not survey:
        check(1<=len(places)+len(array(data.get('outlines',[])))<=64,'expected 1–64 buildings')
    occupied=[]
    ids=set()
    for p in places:
        fields(p,('id','type','position','rotation'),('height',))
        key=p['id']
        check(isinstance(key,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,11}',key)
              and key.lower() not in ids, f'invalid or duplicate building {key}')
        ids.add(key.lower())
        check(p['type'] in ('teaching','dorm'),f'{key}: unknown building type')
        model=templates[p['type']]
        height_scale(p,model)
        x,y,z=array(p['position'],3)
        number(x,5-w,w-5); number(y,5-h,h-5); number(z,0,3)
        number(p['rotation'],-360,360)
        # Include landings, stairs and portico. SAT works at arbitrary yaw.
        a,b=model.a+4.5,model.b+max(3.5,1+math.ceil(z/.18)*.36)
        corners=[project(p,i*a,j*b) for i in (-1,1) for j in (-1,1)]
        check(all(abs(u)<w-6 and abs(v)<h-6 for u,v in corners), f'{key}: outside grounds')
        def interval(points,axis):
            values=[u*axis[0]+v*axis[1] for u,v in points]
            return min(values),max(values)
        def separate(other,directions):
            for axis in directions:
                l,r=interval(corners,axis)
                m,n=interval(other,axis)
                if l>n+.8 or m>r+.8:
                    return True
            return False
        directions=axes(p['rotation'])
        if not survey:
            check(separate([spawn[:2]],directions),f'{key}: spawn too close')
        for name,other,dirs in occupied:
            check(separate(other,directions+dirs),f'buildings {key} and {name} overlap')
        occupied.append((key,corners,directions))


def foundation(model,z):
    """Local coordinates. The podium and entrance treads follow building rotation."""
    if z<=0:
        return
    B=model.box
    # Finish the plinth below the slab so their top surfaces never coincide.
    if z>.2:
        B(0,0,-z,model.a*2,model.b*2,z-.2,STONE)
    for s in (-1,1):
        if z>.2:
            B(s*(model.a+2.1),.5,-z,4.2,7.2,z-.2,STONE)
        B(0,s*(model.b+.44),-z,model.l*2-.84,.88,z,STONE)
        count=math.ceil(z/.18)
        for i in range(1,count):
            B(0,s*(model.b+.88+(i-.5)*.36),-z,model.l*2-.84,.36,z*(count-i)/count,STONE)


def bridge(yard,axis,along,across,span,breadth):
    def beam(u,v,z,w,d,h,col,solid=0,mat=0):
        x,y=along+u,across+v
        args=(x,y,z,w,d,h) if not axis else (y,x,z,d,w,h)
        yard.box(*args,col,solid,mat,'bridge')
    # The existing continuous paved road is the wearing surface.
    beam(0,0,-.37,span,breadth,.31,STONE)
    for side in (-1,1):
        v=side*(breadth/2-.11)
        beam(0,v,-.29,span,.34,.43,STONE,1)
        beam(0,v,.82,span,.11,.1,WOOD,0,4)
        for z in (.31,.53,.73):
            beam(0,v,z,span,.04,.035,FRAME)
        n=math.ceil(span/1.55)
        for j in range(n+1):
            u=span*(j/n-.5)
            beam(u,v,.14,.075,.075,.7,FRAME)
            if j in (0,n):
                beam(u,v,-.15,.4,.4,1.13,STONE)
                beam(u,v,.98,.46,.46,.085,FRAME)
        beam(side*(span/2-.4),0,-1.5,.52,breadth,1.13,STONE)
        # Hidden waist-high rail collider. The mesh consists of separate bars.
        beam(0,v,.14,span,.13,.77,FRAME,1,0)
        yard.items[-1]=(*yard.items[-1][:-1],'guard')


def landscape(data,templates,survey=False):
    yard=Building(read(DEFAULT))
    B=yard.box
    yard.size=data.get('size',[360,340])
    width,height=yard.size
    B(0,0,-.33,width,height,.30,'799555',1,8)
    sx,sy,_=data['spawn']
    paths=[]
    def path(x,y,w,d):
        paths.append((x,y,w,d))
    trunks=[]
    yard.streets=[]
    yard.routes=[]
    yard.manual=[]
    for i,spec in enumerate(data.get('paths',[])):
        if not streets.legacy(spec):
            road=streets.Road(spec,yard.size,i)
            yard.streets.append(road)
            yard.routes.append((road.spine,road.width))
            continue
        a,b,c,d=spec
        yard.manual.append(i)
        yard.routes.append(([(a,b),(c,d)],5.6))
        path((a+c)/2,(b+d)/2,abs(c-a)+5.6,abs(d-b)+5.6)
        if a==c:
            trunks.append((a,min(b,d),max(b,d)))
    for p in ([] if survey else data['buildings']):
        m=templates[p['type']]
        x,y=project(p,0,-m.b)
        u,v=project(p,0,-m.b-4.8)
        path((x+u)/2,(y+v)/2,abs(u-x)+5.4,abs(v-y)+5.4)
        if yard.streets and not trunks:
            target=min((streets.nearest((u,v),a,b) for route,_ in yard.routes
                        for a,b in streets.pairs(route)),key=lambda p:math.dist(p,(u,v)))
            if math.dist(target,(u,v))>.4:
                yard.streets.append(streets.Road(dict(points=[[u,v],list(target)],width=3,
                    surface='pavers'),yard.size,len(yard.routes)+len(yard.streets)))
            continue
        tx,lo,hi=min(trunks or [(sx,sy,sy)],key=lambda r:
                     abs(u-r[0])+max(0,r[1]-v,v-r[2]))
        ty=min(hi,max(lo,v))
        path((tx+u)/2,v,abs(tx-u)+4.8,4.8)
        if ty!=v:
            path(tx,(ty+v)/2,5.6,abs(ty-v)+5.6)
    footprints=[]
    for p in data['buildings']:
        m=templates[p['type']]
        a,b=m.a+4.5,m.b+max(3.5,1+math.ceil(p['position'][2]/.18)*.36)
        footprints.append((p['id'],[project(p,i*a,j*b) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]))
    yard.outlines=streets.outlines(data,footprints,check_spawn=not survey)
    yard.paths=paths
    yard.rivers=compile_channels(data,footprints,paths,check_spawn=not survey)
    yard.lakes=compile_lakes(data,yard.rivers,footprints,paths,check_spawn=not survey)
    yard.decks=[]
    yard.walls=[wall for o in yard.outlines for wall in o.walls]
    yard.junctions=streets.junctions(yard.routes)
    for road in yard.streets:
        road.crossings(yard.rivers,yard.lakes)
        for span in road.spans:
            yard.decks.extend(span)
            for a,b,c,d in span:
                yard.walls.extend(((a,b),(c,d)))
    if survey:
        # Validate footprints without synthesizing furniture or filling the site.
        environment.plan({'spaces':data.get('spaces',[])},yard,footprints)
        return yard
    for river in yard.rivers:
        for crossing in river.bridges:
            bridge(yard,*crossing)
    # Union the paved rectangles into disjoint strips to avoid coplanar flicker.
    edges=sorted({round(x+t*w/2,4) for x,y,w,d in paths for t in (-1,1)})
    for left,right in zip(edges,edges[1:]):
        spans=sorted((y-d/2,y+d/2) for x,y,w,d in paths if abs((left+right)/2-x)<w/2)
        merged=[]
        for bottom,top in spans:
            if merged and bottom<=merged[-1][1]:
                merged[-1][1]=max(top,merged[-1][1])
            else:
                merged.append([bottom,top])
        for bottom,top in merged:
            B((left+right)/2,(bottom+top)/2,-.058,right-left,top-bottom,.052,STONE,1,1)
    environment.plan(data,yard,footprints)
    street_edges=[(a,b,road.width*.5) for road in yard.streets for a,b in streets.pairs(road.spine)]
    def clear(x,y,margin):
        if yard.extras.blocked((x,y),margin): return False
        if any(o.near((x,y),margin) for o in yard.outlines): return False
        if any(min(a[0],b[0])-r-margin<x<max(a[0],b[0])+r+margin and
               min(a[1],b[1])-r-margin<y<max(a[1],b[1])+r+margin and
               math.dist((x,y),streets.nearest((x,y),a,b))<r+margin for a,b,r in street_edges): return False
        if any(r.near(x,y,margin) for r in yard.rivers+yard.lakes): return False
        if any(abs(x-u)<w/2+margin and abs(y-v)<d/2+margin for u,v,w,d in paths):
            return False
        for p in data['buildings']:
            m=templates[p['type']]
            dx,dy=x-p['position'][0],y-p['position'][1]
            (c,ns),(s,_)=axes(p['rotation'])
            if abs(c*dx+ns*dy)<m.a+4.5+margin and abs(s*dx+c*dy)<m.b+7+margin:
                return False
        return True
    rng=random.Random(320)
    for _ in range(460):
        x,y=rng.uniform(12-width/2,width/2-12),rng.uniform(9-height/2,height/2-9)
        if not clear(x,y,4): continue
        h=rng.uniform(4.6,8.5)
        B(x,y,-.04,.33,.33,h*.72,'634635',1,4)
        for i in range(5):
            r=h*rng.uniform(.36,.57)
            B(x+rng.uniform(-1,1),y+rng.uniform(-1,1),h*(.39+i*.073),
              r,r,r,rng.choice(['628845','86a951','447349']),4,5)
    if 'environment' in data: return yard
    for t in (-1,1):
        for n in range(-15,24):
            x,y=(trunks[0][0] if trunks else sx)+t*3.75,sy+n*8
            if ('size' in data and abs(y)>height/2-1) or not clear(x,y,.43): continue
            B(x,y,-.03,.12,.12,3.21,FRAME)
            B(x,y,3.18,.32,.32,.58,LIGHT,0,7)
            B(x,y,3.76,.47,.47,.09,FRAME,0)
    return yard


def prepare(data,survey=False):
    templates={'teaching':Building(read(DEFAULT)),'dorm':Dorm(read(DORM))}
    if not survey:
        for model in templates.values():
            model.build()
    validate(data,templates,survey)
    return templates,landscape(data,templates,survey)


def compile_scene(data,templates,yard):
    out=io.StringIO()
    stream=data.get('streaming',dict(load=48,unload=60))
    advanced=yard.streets or yard.outlines or yard.spaces or 'environment' in data
    print('CAMPUS5' if advanced else 'CAMPUS4' if yard.rivers or yard.lakes else 'CAMPUS3',len(data['buildings']),*data['spawn'],stream['load'],stream['unload'],len(yard.rivers),file=out)
    for r in yard.rivers:
        print(r.id,r.width,r.depth,r.water,r.margin,r.bank,len(r.sections),len(r.bridges),file=out)
        for s in r.sections:
            print(*(round(v,7) for v in (s.x,s.y,s.nx,s.ny,s.width,s.depth)),file=out)
        for bridge_info in r.bridges:
            print(*bridge_info,file=out)
    if advanced or yard.rivers or yard.lakes:
        print(len(yard.lakes),file=out)
        for lake in yard.lakes:
            print(lake.id,*lake.center,lake.depth,lake.water,len(lake.rim),file=out)
            for x,y in lake.rim:
                print(round(x,6),round(y,6),file=out)
    if advanced:
        fingerprint=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
        print(fingerprint,len(yard.walls),len(yard.decks),file=out)
        for item in yard.walls+yard.decks:
            print(*(round(v,6) for pt in item for v in pt),file=out)
    yard.serialize(out)
    for p in data['buildings']:
        m=copy.copy(templates[p['type']])
        ratio=height_scale(p,m)
        m.h*=ratio
        m.rooms=[(n,x,y,z*ratio,u,v) for n,x,y,z,u,v in m.rooms]
        m.items=[(x,y,z*ratio,w,d,h*ratio,*tail) for x,y,z,w,d,h,*tail in m.items
                 if tail[1] in (1,2,3) or (tail[2]==7 and w>=1)]
        foundation(m,p['position'][2])
        print(p['id'],p['type'],*p['position'],p['rotation'],ratio,file=out)
        m.serialize(out)
    return out.getvalue()


if __name__=='__main__':
    data=read(LAYOUT)
    templates,yard=prepare(data)
    # Never pair a modified teaching plan with last import's mesh geometry.
    snapshot=ROOT/'Content/Generated/teaching_01_ue.scene'
    live=io.StringIO()
    School(read(DEFAULT)).build().serialize(live)
    check(snapshot.read_text(encoding='utf-8')==live.getvalue(),'Teaching layout changed: run Art and Import first')
    scene=compile_scene(data,templates,yard)
    if '--check' in sys.argv:
        check(snapshot.with_name('campus_ue.scene').read_text(encoding='utf-8')==scene,
              'Campus configuration changed. Run UE5.bat Campus before packaging.')
    else:
        ART.mkdir(exist_ok=True,parents=True)
        (ART/'campus.scene').write_text(scene,encoding='utf-8')
    print('Rivers:',[(r.id,len(r.sections),len(r.bridges)) for r in yard.rivers])
    print('Campus:',[(p['id'],len(templates[p['type']].rooms)) for p in data['buildings']])
