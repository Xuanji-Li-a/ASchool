"""Compile the saved Jiading survey, in map metres, without changing the source."""
from pathlib import Path
import collections
import hashlib
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT/'Data/Jiading/campus.json'
OUT = ROOT/'Build/Jiading'
sys.path.insert(0, str(ROOT/'Build/WhiteDeps'))
import shapely as sh
from shapely.affinity import rotate, translate
from shapely.ops import nearest_points
if __package__:
    from . import massing, network
else:
    import massing, network

PALETTE = dict(Clay='EEEDE8', Roof='D6D8D7', Plinth='B6BBB9', Meadow='9FB89B',
               Drive='69747C', Walk='D7CCB9', Trail='C4AD8A', Deck='AEA79C',
               Bank='878F83', Pond='428CA7')


def polygons(g):
    if not g.is_empty:
        if g.geom_type == 'Polygon':
            yield g
        elif hasattr(g, 'geoms'):
            for child in g.geoms:
                yield from polygons(child)


def rings(poly):
    yield poly.exterior
    yield from poly.interiors


def area(r):
    return sh.Polygon(r[0],r[1:])


def footprint(b):
    return translate(rotate(area(b['rings']), -b['rotation'], origin=(0,0)), *b['position'][:2])


def strip(r,water=None):
    line=sh.LineString(r['points'])
    if r['kind']=='bridge':
        # Survey endpoints sometimes stop a few metres short of the bank.
        # Extend only the rendered/collidable deck, along its end tangent.
        p=list(line.coords)
        for i,j in [(0,1),(-1,-2)]:
            a,b=line.coords[i],line.coords[j]
            def extend(length):
                return tuple(x+length*(x-y)/math.dist(a,b) for x,y in zip(a,b))
            reach=0
            while water is not None and water.intersects(sh.Point(extend(reach)).buffer(.45)) and reach<12:
                reach+=.25
            p[i]=extend(reach+.5)
        line=sh.LineString(p)
    return line.buffer(r['width']/2,quad_segs=3,cap_style='flat' if r['kind']=='bridge' else 'round')


class Geometry:
    def __init__(self):
        self.parts=collections.defaultdict(list)

    def face(self, label, color, vertices):
        x,y,_=vertices[0]
        key=f'{label}_{math.floor((x+1000)/400)}_{math.floor((y+1200)/400)}'
        self.parts[key].append((color,vertices))

    def flat(self, g, z, color, label='Ground', down=False):
        for poly in polygons(g):
            for tri in sh.constrained_delaunay_triangles(poly).geoms:
                a,b,c=list(tri.exterior.coords)[:3]
                if sh.is_ccw(tri.exterior)==down:
                    b,c=c,b
                self.face(label,color,[(x,y,z) for x,y in (a,b,c)])

    def sides(self, g, bottom, top, color, label, inward=False):
        if top<=bottom: return
        for poly in polygons(sh.orient_polygons(g, exterior_cw=inward)):
            for ring in rings(poly):
                for a,b in zip(ring.coords,list(ring.coords)[1:]):
                    self.face(label,color,[(*a,bottom),(*b,bottom),(*b,top),(*a,top)])


def minimaps(parts):
    """Rasterize the exported tops once. X runs right and +Y points up."""
    import cv2
    import numpy as np
    colors = dict(Meadow='28483F', Pond='237EA4', Trail='76877B', Walk='9BADA1',
                  Drive='DCE2D9', Deck='FFE0A1', Roof='8798AB')
    faces=collections.defaultdict(list)
    for group in parts.values():
        for key,vertices in group:
            if key in colors and len(vertices)==3:
                faces[key].append(vertices)
    image=np.empty((2400,2000,3),np.uint8)
    image[:]=tuple(bytes.fromhex(colors['Meadow'])[::-1])
    for key,color in colors.items():
        if key=='Meadow' or not faces[key]: continue
        # Subpixel positions use the same XY bounds as the collision file.
        xy=np.asarray(faces[key])[:,:,:2]*[1,-1]+[1000,1200]
        triangles=np.rint((xy-.5)*16).astype(np.int32)
        ink=tuple(bytes.fromhex(color)[::-1])
        for triangle in triangles:
            cv2.fillConvexPoly(image,triangle,ink,shift=4)
    # A filtered overview avoids shimmering on the narrow walking paths.
    overview=cv2.resize(image,(400,480),interpolation=cv2.INTER_AREA)
    return {'jiading-map.png':cv2.imencode('.png',image)[1].tobytes(),
            'jiading-overview.png':cv2.imencode('.png',overview)[1].tobytes()}


def compile_map(d):
    assert d['size']==[2000,2400]
    roads,waters,buildings=d['surveyRoads'],d['waterAreas'],d['masses']
    massing.validate(buildings)
    network.validate(roads,waters)
    geo=Geometry()
    solids=[]
    for m in buildings:
        poly=footprint(m)
        z=m['position'][2]
        top=z+m['height']
        if top<=0: continue
        if z<1.8: solids.append(poly)
        base=min(z,-.05) if z<.6 else z
        trim=min(.46,top) if base<0 else base
        geo.sides(poly,base,trim,'Plinth','Block')
        geo.sides(poly,trim,top,'Clay','Block')
        geo.flat(poly,top,'Roof','Block')
        if base>0: geo.flat(poly,base,'Clay','Block',True)
    ground=sh.box(-1000,-1200,1000,1200)
    water=sh.union_all([area(w['rings']) for w in waters])
    for w in waters:
        g=area(w['rings'])
        if w['level']>=0: raise ValueError('Water must be below ground for the whitebox')
        geo.flat(g,w['level'],'Pond','Water')
        geo.sides(g,w['level']-.05,0,'Bank','Water',True)
    # Coplanar classes form a partition. There are no overlapping decal planes.
    land=ground.difference(water)
    decks=sh.Polygon()
    for kind,color in [('bridge','Deck'),('drive','Drive'),('walk','Walk'),('trail','Trail')]:
        mask=sh.union_all([strip(r,water) for r in roads if r['kind']==kind],grid_size=.01)
        if kind=='bridge':
            decks=mask.intersection(ground)
            geo.flat(decks,0,color,'Bridge')
            geo.sides(decks,-.48,0,'Deck','Bridge')
        else:
            geo.flat(land.intersection(mask),0,color)
        land=land.difference(mask)
    geo.flat(land,0,'Meadow')
    blocked=sh.union_all([water.difference(decks),*solids])
    clear=ground.difference(blocked)
    safe=clear.buffer(-.65)
    def start(x,y,yaw):
        p=sh.Point(x,y)
        if not safe.covers(p): p=nearest_points(p,safe)[1]
        return (p.x,p.y,yaw)
    starts=[start(*d['spawn']),start(-181,-29,-103),start(-220,-188,-55),start(123,-489,-60)]
    walls=[]
    for poly in polygons(clear):
        for ring in rings(poly):
            for a,b in zip(ring.coords,list(ring.coords)[1:]):
                if math.dist(a,b)>.001: walls.append((*a,*b))
    assert len(walls)>=4
    collision='JIADING1 '+str(len(starts))+'\n'+''.join(' '.join(f'{v:.5f}' for v in row)+'\n' for row in [*starts,*walls])
    return geo.parts,collision,starts


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    raw=PROJECT.read_bytes()
    d=json.loads(raw)
    parts,collision,starts=compile_map(d)
    for filename,png in minimaps(parts).items():
        (OUT/filename).write_bytes(png)
    info=dict(revision=hashlib.sha256(raw).hexdigest(),starts=starts,meshes=len(parts),
              triangles=sum(len(v)-2 for faces in parts.values() for _,v in faces),
              buildings=len(d['masses']),roads=len(d['surveyRoads']),water=len(d['waterAreas']))
    (OUT/'mesh.json').write_text(json.dumps(parts,separators=(',',':')),encoding='utf8')
    (OUT/'jiading.scene').write_text(collision,encoding='ascii')
    (OUT/'info.json').write_text(json.dumps(info),encoding='ascii')
    (OUT/'colors.json').write_text(json.dumps(PALETTE),encoding='ascii')
    print(info)
