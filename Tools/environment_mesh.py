"""Daytime street furniture and surface details, batched by material and district."""
from math import cos, sin, tau, floor, dist
from random import Random
from river_mesh import face
from street_mesh import flat, beam
from streets import offset, unit, rectangle


def batch(parts,kind,p):
    return parts[f'Street{kind}{floor((p[0]+800)/72)}x{floor((p[1]+800)/72)}']


def tube(part,a,b,r0,r1,key,n=8):
    # Slight taper and an octagonal cross section keep silhouettes round at eye level.
    rings=[[(x+r*cos(tau*j/n),y+r*sin(tau*j/n),z) for j in range(n)]
           for (x,y,z),r in ((a,r0),(b,r1))]
    for j in range(n):
        lower,upper=rings
        face(part,[lower[j-1],lower[j],upper[j],upper[j-1]],key)
    x,y,z=b
    for j in range(n):
        face(part,[upper[j-1],upper[j],(x,y,z)],key)


def lamp(part,p,head):
    tube(part,(*p,-.046),(*p,.16),.24,.21,'Stone')
    tube(part,(*p,.14),(*p,.86),.144,.113,'Metal')
    tube(part,(*p,.85),(*p,5.41),.095,.057,'Metal')
    for z,r in ((.76,.134),(.85,.125),(4.88,.085),(5.27,.085)):
        tube(part,(*p,z),(*p,z+.045),r,r,'Brass')
    beam(part,p,head,0,5.32,1.34,.094,.095,'Metal')
    tube(part,(*p,4.89),(*offset(p,unit(p,head),.64),5.32),.046,.037,'Metal',6)
    beam(part,p,head,0,5.26,.79,.36,.13,'Metal',1.24)
    beam(part,p,head,0,5.164,.64,.29,.068,'Bulb',1.24)
    beam(part,p,head,0,5.335,.59,.26,.037,'Stone',1.24)


def tree(part,p,h,rng):
    part.box(*p,-.025,1.54,1.54,.06,'Quay')
    part.box(*p,.009,1.29,1.29,.025,'Gravel')
    tube(part,(*p,-.04),(*p,h*.67),.19,.079,'Bark')
    phase=rng.random()*tau
    for i in range(4):
        t=phase+i*tau/4
        q=offset(p,(cos(t),sin(t)),h*.14)
        tube(part,(*p,2.15+i*.24),(*q,h*.65),.079,.038,'Bark',5)
        r=h*rng.uniform(.34,.43)
        part.foliage(*q,h*(.65+.035*i),r,r,r*1.16)
    part.foliage(*p,h*.86,h*.49,h*.49,h*.44)


def curb(part,a,b):
    # Chamfer the two upper edges. Keep a narrow joint between adjacent kerbstones.
    dx,dy=unit(a,b)
    profile=[(-.098,-.04),(-.098,.094),(-.075,.122),(.075,.122),(.098,.094),(.098,-.04)]
    rings=[[(*offset(p,(-dy,dx),u),z) for u,z in profile] for p in (a,b)]
    l,r=rings
    for j in range(5):
        face(part,[l[j],r[j],r[j+1],l[j+1]],'Stone',
             [(0,0),(dist(a,b),0),(dist(a,b),.14),(0,.14)])
    for end in (l,list(reversed(r))):
        face(part,[end[0],end[1],end[4],end[5]],'Stone')
        face(part,end[1:5],'Stone')


def details(part,s):
    def rect(x,y,w,h,mat='Paint',z=.003):
        flat(part,[s.at(u,v) for u,v in rectangle(x,y,w,h)],z,mat,2)
    a,b=s.w/2,s.d/2
    if s.kind=='parking':
        for row in s.rows:
            y=row*(b-2.85)
            for i in range(s.count+1):
                x=-a+.5+i*s.pitch
                rect(x,y,.10,5.0)
                if i<s.count:
                    v=row*(b-1.12)
                    u=x+s.pitch/2
                    beam(part,s.at(u-.82,v),s.at(u+.82,v),0,.061,1.64,.17,.135,'Quay')
                    for sign in (-1,1):
                        rect(u+sign*.43,v,.32,.174,'Paint',.132)
            rect(0,row*(b-.3),s.w-1,.10)
        # Contrasting directional arrows in the circulation aisle.
        for side in (-1,1):
            u,v=side*s.w*.23,2.65 if len(s.rows)==1 else 0
            rect(u,v,1.55,.18)
            flat(part,[s.at(u+x,v+y) for x,y in ((.77,-.59),(1.72,0),(.77,.59))],.003,'Paint')
        return
    for gap,w,key in ((.24,.34,'Quay'),(.67,.12,'Stone')):
        for sign in (-1,1):
            rect(0,sign*(b-gap),s.w-2*gap+w,w,key)
            rect(sign*(a-gap),0,w,s.d-2*gap-w,key)
    # Central compass motif in contrasting stone, with an inset border.
    radius=min(3.7,(min(a,b)-.87)*.8)
    for j in range(16):
        t=j*tau/16
        v=t+tau/16
        rim=[s.at(r*cos(angle),r*sin(angle)) for angle,r in
             ((t,radius*.88),(t,radius),(v,radius),(v,radius*.88))]
        flat(part,rim,.004,'Quay',2)
        rays=[s.at((.82 if i%2==0 else .32)*radius*cos(i*tau/16),
                   (.82 if i%2==0 else .32)*radius*sin(i*tau/16)) for i in (j,j+1)]
        flat(part,[s.center,*rays],.004,'Quay' if j%2 else 'Stone',2)


def emit(parts,yard):
    rng=Random(531)
    for a,b in yard.curbs: curb(batch(parts,'Curb',a),a,b)
    for p,head in yard.lamps: lamp(batch(parts,'Lamp',p),p,head)
    for p,h in yard.trees: tree(batch(parts,'Trees',p),p,h,rng)
    for s in yard.spaces: details(batch(parts,'Inlay',s.center),s)
