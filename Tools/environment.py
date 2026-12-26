"""Plan the streetscape once for the map, FBX export and collision snapshot."""
from math import ceil, cos, dist, floor, radians, sin
from random import Random
import re

if __package__:
    from .layout import array, check, fields, number
    from .streets import offset, pairs, unit, overlap, rectangle
else:
    from layout import array, check, fields, number
    from streets import offset, pairs, unit, overlap, rectangle


class Space:
    def __init__(self, cfg, size):
        fields(cfg, ('id','type','center','size'), ('rotation',))
        self.id=cfg['id']
        check(isinstance(self.id,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,19}',self.id),'invalid space id')
        self.kind=cfg['type']
        check(self.kind in ('parking','plaza'),'unknown space type')
        self.center=tuple(number(v,-2500,2500) for v in array(cfg['center'],2))
        w,d=array(cfg['size'],2)
        lot=self.kind=='parking'
        self.w=number(w,8 if lot else 4,120)
        self.d=number(d,11 if lot else 4,120)
        angle=radians(number(cfg.get('rotation',0),-360,360))
        self.t=(cos(angle),-sin(angle))
        self.n=(-self.t[1],self.t[0])
        self.poly=[self.at(x,y) for x,y in rectangle(0,0,self.w,self.d)]
        check(all(abs(x)<size[0]/2-1 and abs(y)<size[1]/2-1 for x,y in self.poly),
              self.id+' outside grounds')
        self.rows=([-1,1] if self.d>=16.5 else [-1]) if lot else []
        self.count=floor((self.w-1)/2.6)
        self.pitch=(self.w-1)/self.count

    def at(self,x,y):
        return offset(offset(self.center,self.t,x),self.n,y)

    def contains(self,p,margin=0):
        x,y=p[0]-self.center[0],p[1]-self.center[1]
        return (abs(x*self.t[0]+y*self.t[1])<=self.w/2+margin and
                abs(x*self.n[0]+y*self.n[1])<=self.d/2+margin)


class Obstacles:
    """Index convex exclusions by cell. Query margins also cover curb endpoints."""
    def __init__(self):
        self.cells={}

    @staticmethod
    def cells_in(x,y,u,v):
        for i in range(floor(x/12),floor(u/12)+1):
            for j in range(floor(y/12),floor(v/12)+1):
                yield i,j

    def add(self,poly,owner=None):
        xs,ys=zip(*poly)
        bounds=(min(xs),min(ys),max(xs),max(ys))
        for key in self.cells_in(*bounds):
            self.cells.setdefault(key,[]).append((bounds,owner,poly))

    def blocked(self,p,r,ignore=None):
        x,y=p
        box=rectangle(x,y,2*r,2*r)
        for key in self.cells_in(x-r,y-r,x+r,y+r):
            for (l,b,h,t),owner,poly in self.cells.get(key,()):
                if ignore is not None and ignore==owner: continue
                if l>x+r or h<x-r or b>y+r or t<y-r: continue
                if overlap(box,poly): return True
        return False


def settings(data):
    cfg=data.get('environment',{})
    fields(cfg,(),('lamp_spacing','tree_spacing','curbs'))
    lamps=cfg.get('lamp_spacing',24)
    trees=cfg.get('tree_spacing',12)
    number(lamps,0 if lamps==0 else 10,100)
    number(trees,0 if trees==0 else 6,80)
    curbs=cfg.get('curbs',True)
    check(type(curbs) is bool,'invalid curbs flag')
    return lamps,trees,curbs


def plan(data,yard,footprints):
    yard.spaces=[]
    yard.lamps=[]
    yard.trees=[]
    yard.curbs=[]
    yard.extras=Obstacles()
    check(len(array(data.get('spaces',[])))<=64,'too many spaces')
    for raw in data.get('spaces',[]):
        s=Space(raw,yard.size)
        for other in yard.spaces:
            check(other.id.lower()!=s.id.lower(),'duplicate space id')
            check(not overlap(s.poly,other.poly),s.id+' overlaps '+other.id)
        for name,poly in footprints:
            check(not overlap(s.poly,poly),s.id+' overlaps '+name)
        for water in yard.rivers+yard.lakes:
            check(not any(water.touches(s.poly)),s.id+' overlaps '+water.id)
        yard.spaces.append(s)
        yard.extras.add(s.poly)
    if 'environment' not in data: return
    lamps,trees,curbs=settings(data)
    solid=Obstacles()
    for _,poly in footprints: solid.add(poly)
    for s in yard.spaces: solid.add(s.poly)
    for water in yard.rivers+yard.lakes:
        for q in water.quads: solid.add(q)
    for j,rect in enumerate(yard.paths):
        solid.add(rectangle(*rect),yard.manual[j] if j<len(yard.manual) else None)
    sides={}
    for road in yard.streets:
        for q in road.outer: solid.add(q,road.index)
        sides[road.index]=[(q[0],q[1]) for q in road.outer]+[(q[3],q[2]) for q in road.outer]
    for i,(pts,width) in enumerate(yard.routes):
        if i not in sides:
            a,b=pts
            dx,dy=unit(a,b)
            sides[i]=[(offset(a,(-dy,dx),v),offset(b,(-dy,dx),v)) for v in (-width/2,width/2)]
        if not curbs: continue
        for a,b in sides[i]:
            length=dist(a,b)
            if length<.12: continue
            t=unit(a,b)
            count=ceil(length/1.6)
            step=length/count
            for j in range(count):
                p=offset(a,t,(j+.5)*step)
                if solid.blocked(p,step/2+.11,i): continue
                if any(dist(p,node[:2])<node[2]+.88 for node in yard.junctions): continue
                yard.curbs.append((offset(p,t,.012-step/2),offset(p,t,step/2-.012)))
    rng=Random(530)
    # Put lamps first. Trees must leave the lanterns and entrances clear.
    for kind,spacing in (('lamp',lamps),('tree',trees)):
        if not spacing: continue
        is_lamp=kind=='lamp'
        for i,(pts,width) in enumerate(yard.routes):
            for side in (-1,1):
                advance=spacing*(.25 if side<0 else .75)
                length=sum(dist(a,b) for a,b in pairs(pts))
                for a,b in pairs(pts):
                    dx,dy=unit(a,b)
                    segment=dist(a,b)
                    while advance<segment:
                        p=offset(a,(dx,dy),advance)
                        advance+=spacing
                        if length<6 or dist(p,pts[0])<2 or dist(p,pts[-1])<2: continue
                        normal=(-dy*side,dx*side)
                        q=offset(p,normal,width/2+(.95 if is_lamp else 1.95))
                        margin=.54 if is_lamp else 1.32
                        if any(abs(v)>s/2-2.5 for v,s in zip(q,yard.size)): continue
                        if dist(q,data['spawn'][:2])<2 or solid.blocked(q,margin): continue
                        if yard.extras.blocked(q,2 if is_lamp else 2.7): continue
                        if any(dist(q,node[:2])<node[2]+3 for node in yard.junctions): continue
                        x,y=q
                        if is_lamp:
                            head=offset(q,normal,-1.24)
                            yard.lamps.append((q,head))
                            yard.box(x,y,-.04,.24,.24,4.95,'30434a',1,0,'pole')
                            yard.box(*head,5.12,.25,.25,.04,'fff4d8',0,0,'streetlight')
                        else:
                            h=rng.uniform(5.4,7.6)
                            yard.trees.append((q,h))
                            yard.box(x,y,-.04,.31,.31,h*.61,'634635',1,4,'avenue')
                        yard.extras.add(rectangle(x,y,2.6,2.6))
                    advance-=segment
    check(len(yard.lamps)+len(yard.trees)<=4500 and len(yard.curbs)<=40000,'street furniture budget exceeded')
