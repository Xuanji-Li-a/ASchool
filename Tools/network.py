"""Survey geometry in world metres. Independent of UE's procedural road constraints."""
from functools import lru_cache
from math import dist
if __package__:
    from .layout import fields,check,array,number
    from .massing import inside
    from .streets import edges,cross
else:
    from layout import fields,check,array,number
    from massing import inside
    from streets import edges,cross


def coords(points,minimum,limit):
    check(minimum<=len(array(points))<=limit,f'控制点数量应为 {minimum} 至 {limit}')
    for p in points:
        x,y=array(p,2)
        number(x,-1000,1000);number(y,-1200,1200)
    return tuple(map(tuple,points))


@lru_cache(maxsize=64)
def shoreline(rings):
    segments=[]
    for i,ring in enumerate(rings):
        n=len(ring)
        check(abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in edges(ring)))>.5,'水面轮廓面积过小')
        if i:
            check(inside(ring[0],rings[0]),'岛屿须在水面内')
            for other in rings[1:i]:
                check(not inside(ring[0],other) and not inside(other[0],ring),'岛屿重叠')
        for j,(a,b) in enumerate(edges(ring)):
            check(dist(a,b)>=.1,'岸线相邻点不能重合')
            c=ring[j-1]
            check(abs(cross(c,a,b))>1e-8 or dist(c,b)>max(dist(c,a),dist(a,b)),'岸线折返')
            segments.append((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),i,j,a,b))
    # Sweep by X to reject crossings (including touching islands) without all-pairs scans.
    active=[]
    for seg in sorted(segments):
        l,r,b,t,i,j,p,q=seg
        active=[s for s in active if s[1]>=l]
        for _,_,lo,hi,k,h,u,v in active:
            if hi<b or lo>t or (i==k and abs(j-h) in (1,len(rings[i])-1)):continue
            check(cross(p,q,u)*cross(p,q,v)>0 or cross(u,v,p)*cross(u,v,q)>0,'岸线自交或岛屿与岸线相交')
        active.append(seg)


def validate(roads,waters):
    check(len(array(roads))<=5000 and len(array(waters))<=128,'道路或水域数量超限')
    seen=set()
    for is_water,items in ((False,roads),(True,waters)):
        for obj in items:
            fields(obj,('source','name','reviewed')+(('level','rings') if is_water else ('kind','width','points')))
            for k in ('source','name'):
                check(isinstance(obj[k],str) and obj[k].strip() and len(obj[k])<=128,'名称或来源无效')
            check(obj['source'] not in seen,'重复来源 '+obj['source'])
            seen.add(obj['source'])
            check(type(obj['reviewed']) is bool,'复核状态无效')
            try:
                if is_water:
                    number(obj['level'],-500,500)
                    check(1<=len(array(obj['rings']))<=64,'水面缺少岸线或岛屿过多')
                    shoreline(tuple(coords(r,3,4096) for r in obj['rings']))
                else:
                    check(obj['kind'] in ('drive','walk','trail','bridge'),'道路类别无效')
                    number(obj['width'],.3,60)
                    ps=coords(obj['points'],2,512)
                    check(all(dist(a,b)>=.1 for a,b in zip(ps,ps[1:])),'相邻点间距须至少 0.1 m')
            except ValueError as err:
                raise ValueError(obj['name']+' · '+str(err)) from err
