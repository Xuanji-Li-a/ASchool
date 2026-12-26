"""Shared metre-space river geometry for the compiler, Blender and UE importer."""
from dataclasses import dataclass
from math import ceil, hypot, sin, cos, pi, radians
import re

if __package__:
    from .layout import check, fields, number, array
else:
    from layout import check, fields, number, array


def pairs(seq):
    return zip(seq,seq[1:])


def edges(poly):
    return zip(poly,poly[1:]+poly[:1])


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def rectangle(x,y,w,d):
    return [(x+u*w/2,y+v*d/2) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]


def overlap(a,b):
    """Separating axes of two convex polygons. Winding can differ."""
    for poly in (a,b):
        for u,v in edges(poly):
            aa=[cross(u,v,p) for p in a]
            bb=[cross(u,v,p) for p in b]
            if max(aa)<min(bb)-1e-6 or max(bb)<min(aa)-1e-6:
                return False
    return True


@dataclass(frozen=True)
class Section:
    x: float
    y: float
    nx: float
    ny: float
    length: float
    width: float
    depth: float

    def at(self,d):
        return self.x+d*self.nx,self.y+d*self.ny


def smooth(points,profiles):
    # Cubic Hermite with arc-length tangent weights. Positive distance along
    # the normal is always the left bank when looking downstream.
    tangents=[]
    for i in range(len(points)):
        a,b=points[max(0,i-1)],points[min(len(points)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        size=hypot(dx,dy)
        check(size>1e-4,'river reversal')
        tangents.append((dx/size,dy/size))
    spine=[]
    dimensions=[]
    for i,(a,b) in enumerate(pairs(points)):
        size=hypot(b[0]-a[0],b[1]-a[1])
        check(size>=2,'river control points must be 2 m apart')
        count=ceil(size/1.3)
        for k in range(count):
            t=k/count
            s=t*t*(3-2*t)
            # Smoothstep has zero slope at both ends and never overshoots the controls.
            dimensions.append(tuple(u+(v-u)*s for u,v in zip(profiles[i],profiles[i+1])))
            spine.append(tuple(a[j]*(1-s)+b[j]*s+size*t*(1-t)*(
                (1-t)*tangents[i][j]-t*tangents[i+1][j]) for j in (0,1)))
    spine.append(points[-1])
    dimensions.append(profiles[-1])
    check(len(spine)<=6000,'river too long')
    length=0.
    for i,(x,y) in enumerate(spine):
        a,b=spine[max(0,i-1)],spine[min(i+1,len(spine)-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        size=hypot(dx,dy)
        check(size>1e-5,'degenerate river')
        if i: length+=hypot(x-a[0],y-a[1])
        yield Section(x,y,-dy/size,dx/size,length,*dimensions[i])


class Channel:
    def __init__(self,cfg,size=(360,340)):
        fields(cfg,('id','points','width','depth'),('water_level','bank','bank_width'))
        self.id=cfg['id']
        check(isinstance(self.id,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,19}',self.id),'invalid river id')
        self.width=number(cfg['width'],2,45)
        self.depth=number(cfg['depth'],.3,12)
        self.water=number(cfg.get('water_level',-.7),-3,-.25)
        self.bank=cfg.get('bank','natural')
        check(self.bank in ('natural','stone'),'unknown bank')
        self.margin=number(cfg.get('bank_width',1.5),.4,6)
        points=array(cfg['points'])
        check(2<=len(points)<=80,'need 2 to 80 river points')
        coords,profiles=[],[]
        for p in points:
            check(2<=len(array(p))<=4,'use [x,y] or [x,y,width,depth]')
            coords.append(tuple(number(v,-m/2-70,m/2+70) for v,m in zip(p[:2],size)))
            width=self.width if len(p)<3 or p[2] is None else number(p[2],2,45)
            depth=self.depth if len(p)<4 or p[3] is None else number(p[3],.3,12)
            profiles.append((width,depth))
        self.sections=list(smooth(coords,profiles))
        self.outer=max(s.width for s in self.sections)*.5+self.margin
        right=[s.at(-s.width*.5-self.margin) for s in self.sections]
        left=[s.at(s.width*.5+self.margin) for s in self.sections]
        self.quads=[(a,b,d,c) for (a,b),(c,d) in zip(pairs(right),pairs(left))]
        self.rim=right+left[::-1]
        self.index_bounds(size)

    def index_bounds(self,size):
        self.bounds=[(min(x for x,y in q),min(y for x,y in q),max(x for x,y in q),max(y for x,y in q)) for q in self.quads]
        check(any(self.touches(rectangle(0,0,*size))),f'{self.id}: outside campus')
        self.bridges=[]

    def touches(self,poly):
        u,v=min(x for x,y in poly),min(y for x,y in poly)
        r,t=max(x for x,y in poly),max(y for x,y in poly)
        for q,(x,y,a,b) in zip(self.quads,self.bounds):
            if a>=u and b>=v and x<=r and y<=t and overlap(q,poly):
                yield q

    def near(self,x,y,r):
        return any(self.touches(rectangle(x,y,2*r,2*r)))

    def crossings(self,roads):
        # Intersect original road rectangles, before the paving union splits
        # them. For every span the complete bank must fit under the deck.
        for x,y,w,d in roads:
            chunks=list(self.touches(rectangle(x,y,w,d)))
            if not chunks: continue
            axis=0 if w>d else 1
            along,across,span,breadth=(x,y,w,d) if axis==0 else (y,x,d,w)
            lo=min(p[axis] for q in chunks for p in q)-.46
            hi=max(p[axis] for q in chunks for p in q)+.46
            check(along-span/2<=lo and hi<=along+span/2 and hi-lo<self.outer*3.8+3,
                  f'{self.id}: road at {x:.1f},{y:.1f} must cross both banks, move or extend it')
            self.bridges.append((axis,(lo+hi)/2,across,hi-lo,breadth))


class Lake(Channel):
    """Closed radial shoreline. The same rim cuts turf and blocks walking."""
    def __init__(self,cfg,size=(360,340)):
        fields(cfg,('id','center','radii','depth'),('rotation','irregularity','water_level','bank_width'))
        self.id=cfg['id']
        check(isinstance(self.id,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,19}',self.id),'invalid lake id')
        self.center=tuple(number(v,-m/2,m/2) for v,m in zip(array(cfg['center'],2),size))
        rx,ry=(number(v,4,75) for v in array(cfg['radii'],2))
        angle=radians(number(cfg.get('rotation',0),-360,360))
        rough=number(cfg.get('irregularity',.12),0,.25)
        self.depth=number(cfg['depth'],.3,20)
        self.water=number(cfg.get('water_level',-.55),-3,-.25)
        self.margin=number(cfg.get('bank_width',2),.4,6)
        self.bank='natural'
        count=max(64,ceil(2*pi*max(rx,ry)/1.25))
        self.sections=[]
        self.rim=[]
        length=0.
        for i in range(count):
            t=2*pi*i/count
            scale=1+rough*(.62*sin(3*t+.4)+.31*cos(5*t+.8)+.14*sin(9*t)+.07*cos(15*t))
            x,y=rx*cos(t)*scale,ry*sin(t)*scale
            radius=hypot(x,y)
            nx=(x*cos(angle)-y*sin(angle))/radius
            ny=(x*sin(angle)+y*cos(angle))/radius
            p=Section(*self.center,nx,ny,length,2*radius,self.depth)
            if i:
                a=self.sections[-1]
                length+=hypot(*(u-v for u,v in zip(p.at(radius),a.at(a.width/2))))
                p=Section(*self.center,nx,ny,length,2*radius,self.depth)
            self.sections.append(p)
            self.rim.append(p.at(radius+self.margin))
        check(all(abs(x)<size[0]/2-1 and abs(y)<size[1]/2-1 for x,y in self.rim),f'{self.id}: lake outside grounds')
        self.quads=[(self.center,a,b) for a,b in edges(self.rim)]
        self.index_bounds(size)


def compile_lakes(data,rivers,footprints,roads,check_spawn=True):
    lakes=[Lake(cfg,data.get("size",(360,340))) for cfg in array(data.get('lakes',[]))]
    check(len(lakes)<=4,'too many lakes')
    bodies=list(rivers)
    for lake in lakes:
        if check_spawn:
            check(not lake.near(*data['spawn'][:2],.45),f'{lake.id}: spawn overlaps lake')
        for key,poly in footprints:
            check(not any(lake.touches(poly)),f'{lake.id}: lake overlaps {key}')
        for road in roads:
            check(not any(lake.touches(rectangle(*road))),f'{lake.id}: road enters lake')
        for other in bodies:
            check(lake.id.lower()!=other.id.lower(),'duplicate water id')
            check(not any(any(other.touches(q)) for q in lake.quads),f'{lake.id} overlaps {other.id}')
        bodies.append(lake)
    return lakes


def compile_channels(data,footprints,roads,check_spawn=True):
    rivers=[Channel(cfg,data.get("size",(360,340))) for cfg in array(data.get('rivers',[]))]
    check(len({r.id.lower() for r in rivers})==len(rivers)<=8,'duplicate or too many rivers')
    sx,sy,_=data['spawn']
    occupied={}
    for r in rivers:
        if check_spawn:
            check(not r.near(sx,sy,.45),f'{r.id}: spawn overlaps river')
        for key,poly in footprints:
            check(not any(r.touches(poly)),f'{r.id}: river overlaps {key}')
        for i,(q,bounds) in enumerate(zip(r.quads,r.bounds)):
            check(all(cross(q[k-2],q[k-1],q[k])>1e-5 for k in range(4)),
                  f'{r.id}: bend too tight, spread out control points')
            x,y,a,b=bounds
            for col in range(int(x//10),int(a//10)+1):
                for row in range(int(y//10),int(b//10)+1):
                    cell=occupied.setdefault((col,row),[])
                    for name,j,other in cell:
                        if name==r.id and i==j+1: continue
                        check(not overlap(q,other),f'{r.id} overlaps {name}')
                    cell.append((r.id,i,q))
        r.crossings(roads)
    return rivers


def ground_strips(rivers,size=(360,340)):
    """Cut river outlines out of the flat ground by a horizontal scan sweep."""
    lines=[]
    w,h=size[0]/2,size[1]/2
    cuts={-h,h}
    for r in rivers:
        for (x,y),(u,v) in edges(r.rim):
            if -h<y<h: cuts.add(y)
            if abs(y-v)<1e-8: continue
            if x!=u:
                for side in (-w,w):
                    if min(x,u)<side<max(x,u):
                        z=y+(v-y)*(side-x)/(u-x)
                        if -h<z<h: cuts.add(z)
            lines.append((min(y,v),max(y,v),x,y,(u-x)/(v-y)))
    for low,high in pairs(sorted(cuts)):
        if high-low<1e-6: continue
        mid=(low+high)/2
        intersections=[]
        for a,b,x,y,slope in lines:
            if a<mid<b:
                intersections.append((x+(mid-y)*slope,x+(low-y)*slope,x+(high-y)*slope))
        intersections.sort()
        check(len(intersections)%2==0,'invalid ground outline')
        sections=[(-w,)*3]+intersections+[(w,)*3]
        for (_,x,u),(_,a,b) in zip(sections[::2],sections[1::2]):
            x,u,a,b=(min(w,max(-w,i)) for i in (x,u,a,b))
            poly=[(x,low),(a,low),(b,high),(u,high)]
            if a-x<1e-5: poly.pop(1)
            if b-u<1e-5: poly.pop()
            if len(poly)>=3: yield poly
