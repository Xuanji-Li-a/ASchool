"""Generate static river strips in the same coordinates as the walk controller."""
from math import cos, sin, pi, hypot
from random import Random
if __package__:
    from .rivers import ground_strips, pairs, edges
else:
    from rivers import ground_strips, pairs, edges


def face(part,verts,key,uv=None):
    start=len(part.verts)
    part.verts.extend(verts)
    part.polygon(list(range(start,start+len(verts))),key,uv)


def rock(part,x,y,z,r,rng):
    col=rng.choice(('Shale','Gravel','WetRock'))
    angle=rng.uniform(0,pi)
    rim=[]
    for k in range(6):
        t=angle+k*pi/3
        radius=r*rng.uniform(.76,1.2)
        rim.append((radius*cos(t),radius*sin(t)*.8))
    rings=[[(x+dx*f,y+dy*f,z+r*(v+rng.uniform(-.12,.12))) for dx,dy in rim]
           for f,v in ((.7,-.66),(1,0),(.63,.49))]
    for i in range(6):
        for a,b in pairs(rings):
            verts=[a[i-1],a[i],b[i],b[i-1]]
            u=x+i*r*.65
            face(part,verts,col,[(u-r*.65,y),(u,y),(u,y+r*.5),(u-r*.65,y+r*.5)])
        verts=[rings[2][i-1],rings[2][i],(x,y,z+r*.59)]
        face(part,verts,col,[(u,v) for u,v,_ in verts])


def reeds(part,x,y,z,rng):
    for j in range(22):
        t=rng.uniform(0,2*pi)
        h=rng.uniform(.25,.84)
        dx,dy=cos(t),sin(t)
        a,b=x+.085*dx,y+.085*dy
        u,v=dy*.023,-dx*.023
        sway=h*rng.uniform(.2,.62)
        stem=(a+dx*sway,b+dy*sway,z+h)
        verts=[(a+u,b+v,z),(a-u,b-v,z),stem]
        key=rng.choice(('Rush','Sedge','Sedge','Reed'))
        face(part,verts,key)


def bank_profile(r,p=None,side=1):
    # The shore starts at width / 2, even on a bend or at a lake inlet.
    w=(p or r).width/2
    depth=(p or r).depth
    z,m=r.water,r.margin
    if r.bank=='natural':
        a=p.length if p else 0
        wet=.22+.08*sin(.41*a+side)+.036*sin(1.3*a)
        top=.63+.115*sin(.28*a+2*side)
        side=[(w,z,'WetRock'),(w+wet*m,z+.78*wet*(-.03-z),'WetRock'),
              (w+top*m,z+top*(-.03-z),'Gravel'),(w+m,-.03,'Grass')]
    else:
        side=[(w,z,'WetRock'),(w+.03,z+.13,'WetRock'),(w+.05,-.095,'Quay'),
              (w-.04,-.095,'Stone'),(w-.04,.04,'Stone'),(w+.75*m,.04,'Stone'),
              (w+m,-.03,'Stone')]
    return [(0,z-depth,None),(.54*w,z-depth,'Gravel'),(.87*w,z-.36*depth,'Gravel')]+side


def bank_strip(part,r,a,b,side,mats,lake=False):
    # Independent distances keep masonry courses level across changes of depth.
    left,right=bank_profile(r,a,side),bank_profile(r,b,side)
    da=db=0
    for j,(((u,z,_),(v,h,key)),((w,k,_),(t,l,_))) in enumerate(zip(pairs(left),pairs(right))):
        if j==3: da=db=0
        na,nb=da+hypot(v-u,h-z),db+hypot(t-w,l-k)
        strip=[(a,u,z,da),(b,w,k,db),(b,t,l,nb),(a,v,h,na)]
        if lake and j==0: strip.pop(0)
        if side<0 or lake: strip.reverse()
        factor=mats[key][3] or 2
        verts=[(*p.at(side*d),level) for p,d,level,_ in strip]
        if key=='Grass':
            uv=[(x/3.5,y/3.5) for x,y,_ in verts]
        else:
            end=b.length if not lake or b.length else a.length+hypot(
                *(x-y for x,y in zip(a.at(a.width/2),b.at(b.width/2))))
            uv=[((a.length if p is a else end)/factor,q/factor) for p,_,_,q in strip]
        face(part,verts,key,uv)
        da,db=na,nb


def lily(part,x,y,z,rng):
    # Slightly cupped, notched leaves in small patches of still water.
    radius=rng.uniform(.075,.185)
    start=rng.uniform(0,2*pi)
    last=None
    for j in range(10):
        t=start+j*.645
        point=(x+radius*cos(t),y+.88*radius*sin(t),z+radius*.05)
        if last: face(part,[(x,y,z),last,point],'Pad')
        last=point


def vegetation(part,r,a,side,rng,lake):
    w=a.width/2
    phase=a.length*.45+side*1.7
    cover=.52+.30*sin(phase)+.18*sin(.31*phase)
    # Plant tufts in groups, leaving quiet open areas between them.
    for j in range(rng.randrange(1,4) if cover<.72 else 1):
        d=rng.uniform(-.075,.64)
        x,y=a.at(side*(w+d*r.margin))
        shift=rng.uniform(-.41,.41)
        size=rng.uniform(.09,.29) if rng.random()<.92 else .42
        rock(part,x+shift*a.ny,y-shift*a.nx,
             r.water+max(0,d)*(-.03-r.water)-.14*size,size,rng)
    if cover>.37:
        for j in range(1+int(cover*3)):
            d=rng.uniform(.016,.68)
            x,y=a.at(side*(w+d*r.margin))
            shift=rng.uniform(-.46,.46)
            reeds(part,x+shift*a.ny,y-shift*a.nx,r.water+d*(-.03-r.water)-.125,rng)
    if lake and cover>.78 and rng.random()<.66:
        x,y=a.at(w-rng.uniform(.92,1.64))
        for j in range(rng.randrange(4,10)):
            lily(part,x+rng.uniform(-.52,.52),y+rng.uniform(-.52,.52),r.water+.013+j*.0018,rng)


def water(part,r,a,b,lake):
    bands=[0,.54,.76,.87,.95,.985,1]
    if not lake: bands=[-v for v in reversed(bands[1:])]+bands
    for u,v in pairs(bands):
        strip=[(a,u),(b,u),(b,v),(a,v)]
        if lake:
            if u==0: strip.pop(0)
            strip.reverse()
        verts=[]
        uv=[]
        tint=[]
        for p,t in strip:
            d=t*p.width/2
            x,y=p.at(d)
            verts.append((x,y,r.water))
            # Planar lake UVs avoid pinching the ripples at the centre.
            uv.append(((x+y*.37)/5,(y-x*.37)/5) if lake else (p.length/5,d/5))
            local_depth=p.depth*min(1,(1-abs(t))/.40)
            tint.append((1-1/(1+local_depth*1.54),d/8))
        part.contact[len(part.uv)]=tint
        face(part,verts,'Lake' if lake else 'River',uv)


def emit(parts,rivers,mats,lakes=(),size=(360,340)):
    mats.update(River=('34727a',.14,.14,0),Lake=('275b63',.155,.08,0),Pad=('658344',.39,0,0),
                Quay=('938e81',.74,0,2.4),Shale=('737471',.74,0,1),
                Gravel=('928979',.79,0,1.65),WetRock=('565a4c',.48,0,1.4),
                Rush=('a9b662',.82,0,0),Sedge=('66813e',.78,0,0),Reed=('536c3b',.81,0,0))
    bodies=[*rivers,*lakes]
    for poly in ground_strips(bodies,size):
        face(parts['SiteGround'],[(x,y,-.03) for x,y in poly],'Grass',[(x/3.5,y/3.5) for x,y in poly])
    for index,r in enumerate(bodies):
        lake=index>=len(rivers)
        rng=Random(r.id)
        spans=edges(r.sections) if lake else pairs(r.sections)
        for i,(a,b) in enumerate(spans):
            tile=f'{index}T{int(a.length//48)}'
            # Use one water mesh for the lake, but cull its shore details in sections.
            bed=parts['RiverBank'+tile]
            stream=parts['RiverWater'+(f'Lake{index}' if lake else tile)]
            water(stream,r,a,b,lake)
            for side in ((1,) if lake else (-1,1)):
                bank_strip(bed,r,a,b,side,mats,lake)
                width=a.width/2
                if any(abs(a.at(side*width)[1-axis]-across)<breadth/2+1 and
                       abs(a.at(side*width)[axis]-along)<span/2+2
                       for axis,along,across,span,breadth in r.bridges):
                    continue
                if r.bank=='natural':
                    vegetation(parts['RiverPlants'+tile],r,a,side,rng,lake)
                elif i%5==0:
                    x,y=a.at(side*(width+.24*r.margin))
                    bed.box(x,y,.19,.26,.26,.32,'Stone')
                    bed.box(x,y,.375,.32,.32,.065,'Metal')
        if lake: continue
        for i,s in enumerate((r.sections[0],r.sections[-1])):
            end=parts[f'RiverEnd{index}']
            for side in (-1,1):
                for (u,z,_),(v,h,_) in pairs(bank_profile(r,s,side)):
                    if v<=u or min(z,h)>=-.03: continue
                    verts=[(*s.at(side*u),z),(*s.at(side*v),h),(*s.at(side*v),-.03),(*s.at(side*u),-.03)]
                    if h==-.03: verts.pop(2)
                    if side==(-1 if i else 1): verts.reverse()
                    face(end,verts,'Gravel')
