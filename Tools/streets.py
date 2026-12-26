"""Shared road ribbons, junctions and simple polygon footprints in campus metres."""
from math import ceil, dist
import re

if __package__:
    from .layout import check, fields, number, array
    from .rivers import cross, edges, pairs, overlap, rectangle
else:
    from layout import check, fields, number, array
    from rivers import cross, edges, pairs, overlap, rectangle

EPS = 1e-7


def offset(a, n, d):
    return a[0]+n[0]*d, a[1]+n[1]*d


def unit(a,b):
    length=dist(a,b)
    check(length>EPS,'coincident vertices')
    return (b[0]-a[0])/length,(b[1]-a[1])/length


def nearest(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return a[0]+dx*t,a[1]+dy*t


def intersection(a,b,c,d):
    side=cross(a,b,c)
    den=side-cross(a,b,d)
    if abs(den)<EPS: return None
    t=side/den
    if not -EPS<=t<=1+EPS or cross(c,d,a)*cross(c,d,b)>EPS: return None
    return (c[0]+t*(d[0]-c[0]),c[1]+t*(d[1]-c[1]))


def points(raw,size,min_count):
    check(min_count<=len(array(raw))<=128,'expected 2/3 to 128 points')
    return [tuple(number(v,5-m/2,m/2-5) for v,m in zip(array(p,2),size)) for p in raw]


def triangulate(poly):
    """Ear clipping. Validate boundary topology before accepting a concave footprint."""
    ids=list(range(len(poly)))
    for i,(a,b) in enumerate(edges(poly)):
        check(dist(a,b)>=.6,'outline edge shorter than 0.6 m')
        for j,(c,d) in enumerate(edges(poly)):
            if j<=i+1 or (i==0 and j==len(poly)-1): continue
            check(intersection(a,b,c,d) is None and
                  min(dist(p,nearest(p,u,v)) for u,v,other in [(a,b,(c,d)),(c,d,(a,b))]
                      for p in other)>.35,'outline self-intersection or narrow gap')
    area=sum(x*v-y*u for (x,y),(u,v) in edges(poly))
    check(abs(area)>12,'outline area too small')
    if area<0: ids.reverse()
    out=[]
    while len(ids)>2:
        for j,i in enumerate(ids):
            h,k=ids[j-1],ids[(j+1)%len(ids)]
            a,b,c=poly[h],poly[i],poly[k]
            turn=cross(a,b,c)
            if abs(turn)<EPS:
                check(dist(a,c)>max(dist(a,b),dist(b,c)),'outline reverses')
                ids.pop(j)
                break
            if turn<0: continue
            if any(all(cross(u,v,poly[q])>=-EPS for u,v in edges((a,b,c)))
                   for q in ids if q not in (h,i,k)): continue
            out.append((a,b,c))
            ids.pop(j)
            break
        else:
            raise ValueError('invalid outline')
    return out,1 if area>0 else -1


class Outline:
    def __init__(self,cfg,size):
        fields(cfg,('id','points'),('floors','floor_height','facade','entrance'))
        self.id=cfg['id']
        check(isinstance(self.id,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,11}',self.id),'invalid outline id')
        self.poly=points(cfg['points'],size,3)
        self.triangles,self.winding=triangulate(self.poly)
        self.floors=cfg.get('floors',3)
        check(type(self.floors) is int and 1<=self.floors<=12,'expected 1 to 12 floors')
        self.height=number(cfg.get('floor_height',3.6),3,5)
        self.facade=cfg.get('facade','Brick')
        check(self.facade in ('Brick','Plaster','Quay'),'unknown facade')
        walls=list(edges(self.poly))
        self.entrance=cfg.get('entrance',max(range(len(walls)),key=lambda i:dist(*walls[i])))
        check(type(self.entrance) is int and 0<=self.entrance<len(walls),'invalid entrance edge')
        a,b=walls[self.entrance]
        check(dist(a,b)>=3.6,f'{self.id}: entrance edge must be at least 3.6 m')
        self.door=tuple((u+v)/2 for u,v in zip(a,b))
        tangent=unit(a,b)
        self.gap=[offset(self.door,tangent,s) for s in (-1.35,1.35)]
        self.walls=walls[:self.entrance]+walls[self.entrance+1:]+[(a,self.gap[0]),(self.gap[1],b)]

    def near(self,p,r):
        return any(overlap(t,rectangle(*p,2*r,2*r)) for t in self.triangles)


def outlines(data,footprints,check_spawn=True):
    result=[]
    ids={p['id'].lower() for p in data['buildings']}
    for raw in data.get('outlines',[]):
        o=Outline(raw,data.get('size',(360,340)))
        check(o.id.lower() not in ids,'duplicate building id '+o.id)
        ids.add(o.id.lower())
        if check_spawn:
            check(not o.near(data['spawn'][:2],.45),o.id+': spawn too close')
        for key,poly in footprints:
            check(not any(overlap(t,poly) for t in o.triangles),f'buildings {o.id} and {key} overlap')
        footprints.extend((o.id,t) for t in o.triangles)
        result.append(o)
    return result


def curve(points):
    """Cubic Catmull-Rom with short tangents on unevenly spaced controls."""
    slopes=[]
    for i,p in enumerate(points):
        a,b=points[max(0,i-1)],points[min(i+1,len(points)-1)]
        n=unit(a,b)
        span=min(l for l in (dist(a,p),dist(p,b)) if l)
        slopes.append((n[0]*span,n[1]*span))
    out=[]
    for i,(a,b) in enumerate(pairs(points)):
        count=max(3,ceil(dist(a,b)/2.5))
        for j in range(count):
            t=j/count
            k=t*t*(3-2*t)
            out.append(tuple(a[v]*(1-k)+b[v]*k+t*(1-t)*(
                slopes[i][v]*(1-t)-slopes[i+1][v]*t) for v in (0,1)))
    return out+[points[-1]]


def road_spec(spec,size):
    if isinstance(spec,list):
        x,y,u,v=array(spec,4)
        spec=dict(points=[[x,y],[u,v]],width=5.6,surface='pavers')
    fields(spec,('points',),('width','curve','surface'))
    controls=points(spec['points'],size,2)
    check(all(dist(a,b)>=.3 for a,b in pairs(controls)),'road segment too short')
    width=number(spec.get('width',6),1.5,20)
    surface=spec.get('surface','asphalt')
    check(surface in ('asphalt','pavers'),'unknown pavement')
    check(type(spec.get('curve',False)) is bool,'invalid curve flag')
    return controls,width,surface


def legacy(spec):
    return isinstance(spec,list) and (spec[0]==spec[2] or spec[1]==spec[3])


class Road:
    def __init__(self,spec,size,index):
        self.index=index
        pts,self.width,self.surface=road_spec(spec,size)
        self.spine=curve(pts) if isinstance(spec,dict) and spec.get('curve') and len(pts)>2 else pts
        self.normals=[]
        self.length=[0.]
        for a,b in pairs(self.spine):
            dx,dy=unit(a,b)
            self.normals.append((-dy,dx))
            self.length.append(self.length[-1]+dist(a,b))
        self.joins=[self.normals[0]]
        for u,v in pairs(self.normals):
            den=1+u[0]*v[0]+u[1]*v[1]
            check(den>.20,f'road {index+1}: bend too sharp')
            self.joins.append(((u[0]+v[0])/den,(u[1]+v[1])/den))
        self.joins.append(self.normals[-1])
        self.outer=self.ribbon(self.width/2)
        self.inner=self.ribbon(self.width/2-min(.48,self.width*.11))
        for q in self.outer:
            check(all(cross(q[j-2],q[j-1],q[j])>EPS for j in range(4)),
                  f'road {index+1}: bend too tight for width')
            check(all(abs(x)<size[0]/2 and abs(y)<size[1]/2 for x,y in q),'road outside campus')
        self.spans=[]

    def ribbon(self,r):
        right=[offset(p,n,-r) for p,n in zip(self.spine,self.joins)]
        left=[offset(p,n,r) for p,n in zip(self.spine,self.joins)]
        return [(a,b,d,c) for (a,b),(c,d) in zip(pairs(right),pairs(left))]

    def crossings(self,rivers,lakes):
        for lake in lakes:
            check(not any(any(lake.touches(q)) for q in self.outer),lake.id+': road enters lake')
        for r in rivers:
            hits=[]
            for i,q in enumerate(self.outer):
                a,b=self.spine[i:i+2]
                dx,dy=unit(a,b)
                chunks=list(r.touches(q))
                if not chunks: continue
                projected=[self.length[i]+(p[0]-a[0])*dx+(p[1]-a[1])*dy for quad in chunks for p in quad]
                lo,hi=max(self.length[i],min(projected)),min(self.length[i+1],max(projected))
                if hits and lo<=hits[-1][1]+.5: hits[-1][1]=max(hi,hits[-1][1])
                else: hits.append([lo,hi])
            for lo,hi in hits:
                check(lo>.38 and hi<self.length[-1]-.38 and hi-lo<r.outer*4.8+self.width,
                      f'{r.id}: road {self.index+1} must cross both banks, move or extend it')
                span=[]
                for i,q in enumerate(self.outer):
                    s,e=self.length[i:i+2]
                    u,v=max(0,(lo-.38-s)/(e-s)),min(1,(hi+.38-s)/(e-s))
                    if u>=v: continue
                    def at(a,b,t):
                        return tuple(x+(y-x)*t for x,y in zip(a,b))
                    span.append((at(q[0],q[1],u),at(q[0],q[1],v),at(q[3],q[2],v),at(q[3],q[2],u)))
                if span:self.spans.append(span)


def junctions(routes):
    """Find X, T and multi-arm nodes. Include intersecting non-neighbour segments."""
    segments=[]
    ends={}
    for i,(pts,width) in enumerate(routes):
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            key=tuple(round(v,6) for v in a)
            direction=tuple(round(v,6) for v in unit(a,b))
            ends.setdefault(key,{})[direction]=width
        for j,(a,b) in enumerate(pairs(pts)):
            segments.append((min(a[0],b[0]),max(a[0],b[0]),i,j,a,b,width))
    active=[]
    # Three separately drawn arms can all terminate at the same point.
    nodes=[(*pt,max(arms.values())/2) for pt,arms in ends.items() if len(arms)>=3]
    for seg in sorted(segments):
        lo,hi,i,j,a,b,w=seg
        active=[v for v in active if v[1]>=lo-EPS]
        for _,_,k,m,c,d,h in active:
            if i==k and abs(m-j)<=1: continue
            p=intersection(a,b,c,d)
            if p is None: continue
            # Two endpoints meeting at a corner are not a crossing.
            if all(min(dist(p,routes[idx][0][n]) for n in [0,-1])<EPS for idx in [i,k]):continue
            if not any(dist(p,z[:2])<.2 for z in nodes):
                nodes.append((*p,max(w,h)/2))
        active.append(seg)
    return nodes


def paving(patches):
    """Union convex ribbons by scan conversion. Asphalt takes priority over paving.
    All boundary crossings split the sweep, so junction faces never overlap."""
    # Adjacent samples share a cross-section. Cancel both half-edges first.
    boundary={}
    for poly,layer in patches:
        for a,b in edges(poly):
            if a[0]==b[0]:continue
            key=(min(a,b),max(a,b),layer)
            boundary[key]=boundary.get(key,0)+(1 if a<b else -1)
    lines=[]
    cuts=set()
    for ((x,y),(u,v),layer),sign in boundary.items():
        if not sign or u-x<EPS:continue
        cuts.update((x,u))
        slope=(v-y)/(u-x)
        lines.append((x,u,slope,y-slope*x,layer,sign))
    active=[]
    for entry in sorted(lines):
        lo,hi,m,c,_,_=entry
        active=[e for e in active if e[1]>lo]
        for _,end,n,b,_,_ in active:
            if abs(n-m)<EPS: continue
            x=(b-c)/(m-n)
            if lo<x<min(hi,end): cuts.add(x)
        active.append(entry)
    ordered=iter(sorted(lines))
    nxt=next(ordered,None)
    active=[]
    runs={}
    for left,right in pairs(sorted(cuts)):
        if right-left<EPS: continue
        mid=(left+right)*.5
        while nxt and nxt[0]<mid:
            active.append(nxt)
            nxt=next(ordered,None)
        active=[e for e in active if e[1]>mid]
        counts=[0]*5
        top=-1
        for _,_,m,c,layer,sign in sorted(active,key=lambda e:e[2]*mid+e[3]):
            counts[layer]+=sign
            next_top=next((i for i in (4,3,2,1,0) if counts[i]>0),-1)
            if top==next_top: continue
            if top>=0:
                spans=runs.setdefault((*bottom,m,c,top),[])
                if spans and left-spans[-1][1]<EPS:
                    spans[-1][1]=right
                else:spans.append([left,right])
            bottom=m,c
            top=next_top
    for (a,b,m,c,layer),spans in runs.items():
        for left,right in spans:
            y,z=a*left+b,a*right+b
            u,v=m*left+c,m*right+c
            if u-y+v-z>EPS:
                poly=[(left,y),(right,z)]
                if v-z>EPS:poly.append((right,v))
                if u-y>EPS:poly.append((left,u))
                yield poly,layer
