"""Validation for editable Jiading survey solids. No Blender or OpenCV at runtime."""
from functools import lru_cache
import math
if __package__:
    from . import streets
    from .layout import check,fields,array,number
else:
    import streets
    from layout import check,fields,array,number


def inside(p,ring):
    x,y=p
    return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a,b in streets.edges(ring))%2==1


@lru_cache(maxsize=1024)
def topology(rings):
    for i,ring in enumerate(rings):
        streets.triangulate(ring)
        if not i:continue
        check(inside(ring[0],rings[0]),'内院须在外轮廓内')
        for j in range(i):
            other=rings[j]
            if j:
                check(not inside(ring[0],other) and not inside(other[0],ring),'内院重叠')
            for a,b in streets.edges(ring):
                for c,d in streets.edges(other):
                    check(streets.intersection(a,b,c,d) is None and
                          math.dist(a,streets.nearest(a,c,d))>.1 and
                          math.dist(c,streets.nearest(c,a,b))>.1,'内院边界相交或过近')


def validate(items):
    seen=set()
    check(len(array(items))<=1500,'白模数量超出上限')
    for m in items:
        fields(m,('source','name','position','height','rotation','rings','kind','method','reviewed'))
        for key in ('name','source'):
            check(isinstance(m[key],str) and m[key].strip() and len(m[key])<=120,'白模名称无效')
        check(m['source'] not in seen,'重复的白模来源')
        seen.add(m['source'])
        try:
            check(type(m['reviewed']) is bool,'复核状态无效')
            check(m['kind'] in ('building','support','outside','structure'),'白模类别无效')
            check(m['method'] in ('surface','walls'),'轮廓提取方法无效')
            x,y,z=array(m['position'],3)
            number(x,-1000,1000);number(y,-1200,1200);number(z,-500,500)
            number(m['height'],.1,500)
            angle=math.radians(number(m['rotation'],-360,360))
            c,s=math.cos(angle),math.sin(angle)
            check(1<=len(array(m['rings']))<=16,'缺少轮廓或内院过多')
            rings=[]
            for ring in m['rings']:
                check(3<=len(array(ring))<=128,'每条轮廓需要 3 至 128 个顶点')
                for p in ring:
                    u,v=array(p,2)
                    number(u,-2400,2400);number(v,-2400,2400)
                    number(x+c*u+s*v,-1000,1000);number(y-s*u+c*v,-1200,1200)
                rings.append(tuple(map(tuple,ring)))
            topology(tuple(rings))
        except ValueError as err:
            raise ValueError(m['name']+' · '+str(err)) from err
