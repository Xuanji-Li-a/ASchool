"""Bake non-overlapping paving, bridge decks and polygonal building facades into static parts."""
from math import ceil, dist, floor
from streets import offset, unit, edges, pairs, nearest, rectangle, paving
from river_mesh import face


def flat(part,poly,z,key,scale=3):
    face(part,[(x,y,z) for x,y in poly],key,[(x/scale,y/scale) for x,y in poly])


def beam(part,a,b,v,z,length,width,height,key,at=None):
    # Work in an edge-local frame so brick courses and window mullions follow every wall.
    u=dist(a,b)/2 if at is None else at
    dx,dy=unit(a,b)
    start=len(part.verts)
    part.box(u,v,z,length,width,height,key)
    for i in range(start,len(part.verts)):
        x,y,h=part.verts[i]
        part.verts[i]=(a[0]+x*dx-y*dy,a[1]+x*dy+y*dx,h)


def facade(parts,o,index):
    shell=parts[f'BlockShell{index}']
    detail=parts[f'BlockTrim{index}']
    h=o.height
    roof=o.floors*h
    for tri in o.triangles:
        flat(shell,tri,.012,'Pavers',2.8)
        flat(shell,tri[::-1],h-.14,'Plaster',2.5)
        flat(shell,tri,roof,'Stone',2)
    for i,(a,b) in enumerate(edges(o.poly)):
        if o.winding<0:a,b=b,a
        length=dist(a,b)
        def box(x,y,z,w,d,t,key,part=shell):
            beam(part,a,b,y,z,w,d,t,key,x)
        def strip(z,t,depth,material,front=0):
            box(length*.5,front,z,length,depth,t,material)
        strip(roof+.14,.30,.28,'Plaster')
        strip(roof+.31,.06,.36,'Metal')
        for level in range(o.floors):
            base=level*h
            door=level==0 and i==o.entrance
            if level:strip(base,.16,.31,'Stone')
            intervals=[(0,length)]
            if door:
                intervals=[(0,length/2-1.35),(length/2+1.35,length)]
                box(length/2,0,base+(h+2.65)/2,2.7,.2,h-2.65,o.facade)
                box(length/2,-.83,2.74,3.55,1.98,.16,'Metal')
                box(length/2,-.85,2.83,3.62,2,.06,'Stone')
                for s in [-1,1]:
                    box(length/2+s*1.35,0,1.325,.11,.28,2.65,'Metal')
                    box(length/2+s*.94,-.88,2.64,.42,.24,.035,'Bulb',detail)
                box(length/2,-.69,.006,3.22,1.15,.056,'Stone')
            for start,end in intervals:
                span=end-start
                n=max(1,round(span/3.75))
                pitch=span/n
                for j in range(n):
                    x=start+(j+.5)*pitch
                    if pitch<1.9:
                        box(x,0,base+h/2,pitch,.2,h,o.facade)
                        continue
                    win=min(pitch-.65,pitch*.71)
                    sill=.88
                    lintel=h-.56
                    for sign in (-1,1):
                        box(x+sign*(pitch+win)/4,0,base+h/2,(pitch-win)/2,.2,h,o.facade)
                    box(x,0,base+sill/2,win,.2,sill,o.facade)
                    box(x,0,base+(lintel+h)/2,win,.2,h-lintel,o.facade)
                    cz=base+(sill+lintel)/2
                    box(x,.018,cz,win,.022,lintel-sill,'Pane' if level else 'Glass')
                    box(x,-.03,base+sill,win+.11,.32,.085,'Stone')
                    for sign in (-1,0,1):
                        box(x+sign*(win-.058)/2,-.026,cz,.058,.09,lintel-sill,'Metal',detail)
                    box(x,-.032,base+lintel-.42,win,.091,.055,'Metal',detail)
                if not level: box(start+span/2,0,.115,span,.24,.29,'Stone')


def roads(parts,yard):
    patches=[(rectangle(*rect),1) for rect in yard.paths]
    patches.extend((s.poly,3 if s.kind=='parking' else 4) for s in yard.spaces)
    for road in yard.streets:
        patches.extend((poly,0) for poly in road.outer)
        patches.extend((poly,2 if road.surface=='asphalt' else 1) for poly in road.inner)
    for poly,layer in paving(patches):
        # Very small slivers are below FBX/UE vertex tolerance.
        x,y=poly[0]
        tile=f'{floor((x+800)/96)}x{floor((y+800)/96)}'
        flat(parts['StreetDeck'+tile],poly,-.005,('Stone','Pavers','Asphalt','Asphalt','Pavers')[layer],(2,3.2,5,5,3.2)[layer])
    for road in yard.streets:
        if road.surface!='asphalt' or road.width<4:continue
        # Space paint by arc length. Leave the conflict area at each junction clear.
        for i,(a,b) in enumerate(pairs(road.spine)):
            begin,end=road.length[i:i+2]
            t=unit(a,b)
            n=(-t[1],t[0])
            middle=offset(a,t,(end-begin)*.5)
            group=f'StreetPaint{int((middle[0]+800)//96)}x{int((middle[1]+800)//96)}'
            for j in range(floor(begin/5),ceil(end/5)):
                lo,hi=max(begin,j*5+1),min(end,j*5+3.3)
                if hi-lo<.04:continue
                p=offset(a,t,(lo+hi)*.5-begin)
                if any(s.contains(p,1.3) for s in yard.spaces):continue
                if any(dist(p,node[:2])<node[2]*1.7+3.2 for node in yard.junctions):continue
                flat(parts[group],[offset(offset(p,t,u*(hi-lo)/2),n,v*.065) for u,v in
                           ((-1,-1),(1,-1),(1,1),(-1,1))],.002,'Paint')
        # Crosswalks on sufficiently long approaches.
        for x,y,r in yard.junctions:
            p=(x,y)
            for i,(a,b) in enumerate(pairs(road.spine)):
                if dist(p,nearest(p,a,b))>.015:continue
                length=road.length[i]+dist(a,p)
                for sign in (-1,1):
                    at=length+sign*(r*1.45+1.6)
                    if not 1.3<at<road.length[-1]-1.3:continue
                    j=next(k for k,e in enumerate(road.length[1:]) if e>=at)
                    u,v=road.spine[j:j+2]
                    t=unit(u,v)
                    c=offset(u,t,at-road.length[j])
                    if any(s.contains(c,road.width/2+1) for s in yard.spaces):continue
                    if any(dist(c,node[:2])<node[2]+1.1 for node in yard.junctions):continue
                    part=parts[f'StreetPaint{int((c[0]+800)//96)}x{int((c[1]+800)//96)}']
                    for stripe in range(-int((road.width-1.7)/1.4),int((road.width-1.7)/1.4)+1):
                        flat(part,[offset(offset(c,t,du),(-t[1],t[0]),stripe*.7+dv)
                              for du,dv in ((-1,-.18),(1,-.18),(1,.18),(-1,.18))],.004,'Paint')
                break
    for i,q in enumerate(yard.decks):
        part=parts[f'StreetBridge{i//32}']
        flat(part,q[::-1],-.37,'Stone')
        for a,b in ((q[0],q[1]),(q[3],q[2])):
            length=dist(a,b)
            for z,d,h,key in ((-.18,.19,.4,'Stone'),(.96,.13,.085,'Oak'),(.48,.05,.046,'Metal'),(.72,.05,.046,'Metal')):
                beam(part,a,b,0,z,length,d,h,key)
            count=ceil(length/1.6)
            for j in range(count):
                beam(part,a,b,0,.48,.07,.085,.96,'Metal',length*(j+.5)/count)
        for a,b in pairs(list(q)+[q[0]]):
            face(part,[(*a,-.37),(*b,-.37),(*b,-.009),(*a,-.009)],'Stone')


def emit(parts,yard,mats):
    mats.update(Asphalt=('484c4e',.86,0,5),Paint=('e5debf',.63,0,0),Pane=('3d5962',.22,.36,0))
    if yard.streets or yard.spaces:roads(parts,yard)
    from environment_mesh import emit as furniture
    furniture(parts,yard)
    for i,o in enumerate(yard.outlines):
        facade(parts,o,i)
