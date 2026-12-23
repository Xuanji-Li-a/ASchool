"""Compile orthogonal floor plans in metres. No Blender/UE dependency."""
from collections import defaultdict, deque
from dataclasses import dataclass
import math


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, required, optional=()):
    check(isinstance(obj, dict), "expected an object")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    check(not missing and not extra, f"missing {sorted(missing)}, unknown {sorted(extra)}")


def number(x, lo, hi):
    check(type(x) in (int, float) and lo <= x <= hi, f"{x!r} must be in [{lo}, {hi}]")
    return round(x, 4)


def array(values, size=None):
    check(isinstance(values, list) and (size is None or len(values)==size),
          "expected an array" if size is None else f"expected {size} coordinates")
    return values


def point(x, y, school):
    return number(x,-school.a,school.a), number(y,-school.b,school.b)


def bounds(values, school, minimum):
    x,y,u,v = array(values,4)
    x,y = point(x,y,school)
    u,v = point(u,v,school)
    check(min(u-x,v-y) >= minimum, f"invalid bounds {values}, minimum span {minimum} m")
    return x,y,u,v


def overlap(a,b):
    return min(a[2],b[2]) > max(a[0],b[0]) and min(a[3],b[3]) > max(a[1],b[1])


def edges(rect):
    x,y,u,v = rect
    # Each line has a fixed coordinate and an increasing interval along its other axis.
    return {'south':(False,y,x,u), 'north':(False,v,x,u),
            'west':(True,x,y,v), 'east':(True,u,y,v)}


def merge(spans):
    result = []
    for start,end in sorted(spans):
        if result and start <= result[-1][1]:
            result[-1][1] = max(result[-1][1],end)
        else:
            result.append([start,end])
    return result


def subtract(start,end,cuts):
    for left,right in merge(cuts):
        if start < left:
            yield start,min(left,end)
        start = max(start,right)
        if start >= end:
            return
    if end > start:
        yield start,end


@dataclass
class Room:
    id: int
    rect: tuple
    side: str
    door: float
    desks: tuple

    @property
    def line(self):
        return edges(self.rect)[self.side]

    @property
    def center(self):
        x,y,u,v = self.rect
        return (x+u)/2,(y+v)/2

    def entry(self, distance=0):
        vertical,fixed,_,_ = self.line
        fixed += distance * (1 if self.side in ('west','south') else -1)
        return (fixed,self.door) if vertical else (self.door,fixed)


class Plan:
    def __init__(self, data, school):
        fields(data, ('rooms','corridors'), ('walls',))
        self.rooms, self.walls = [], []
        self.halls = [bounds(r,school,1.4) for r in array(data['corridors'])]
        check(self.halls, "missing corridor")
        lines,holes = defaultdict(list),defaultdict(list)
        # Keep only the boundary of the union. Overlapping and touching corridors
        # form open junctions, including L, T and cross intersections.
        for hall in self.halls:
            for side,(vertical,k,a,b) in edges(hall).items():
                cuts = []
                for x,y,u,v in self.halls:
                    lo,hi = (x,u) if vertical else (y,v)
                    if (lo <= k < hi if side in ('east','north') else lo < k <= hi):
                        cuts.append((y,v) if vertical else (x,u))
                lines[vertical,k].extend(subtract(a,b,cuts))

        for item in array(data['rooms']):
            fields(item, ('id','bounds','door'), ('desks',))
            rid = item['id']
            check(type(rid)==int and 1 <= rid <= 9999 and not any(r.id==rid for r in self.rooms),
                  f"invalid or duplicate room {rid}")
            rect = bounds(item['bounds'],school,2.4)
            check(not any(overlap(rect,t) for t in self.halls+[r.rect for r in self.rooms]),
                  f"room {rid} overlaps a corridor or room")
            door = item['door']
            fields(door,('side','offset'))
            side = door['side']
            check(isinstance(side,str) and side in edges(rect),f"room {rid}: invalid door side")
            vertical,k,a,b = edges(rect)[side]
            pos = a+number(door['offset'],.85,b-a-.85)
            check(any(abs(k-fixed)<1e-5 and left <= pos-.72 and right >= pos+.72
                      for hall in self.halls for axis,fixed,left,right in edges(hall).values()
                      if axis==vertical),f"room {rid}: door must face a corridor")
            desks = ()
            if 'desks' in item:
                rows,cols = array(item['desks'],2)
                depth = rect[2]-rect[0] if vertical else rect[3]-rect[1]
                check(type(rows)==int and type(cols)==int and 1<=rows<=12 and 1<=cols<=16 and
                      (cols-1)*.93 <= b-a-3.72 and (rows-1)*.96 <= depth-3.75 and
                      b-a>=6 and pos-a<=1.15, f"room {rid}: desks need more space or door offset 0.85–1.15")
                desks = rows,cols
            self.rooms.append(Room(rid,rect,side,pos,desks))
            for axis,fixed,left,right in edges(rect).values():
                lines[axis,fixed].append((left,right))
            holes[vertical,k].append((pos-.62,pos+.62))

        # Outer walls reuse the facade, main entrances and both switchback staircases.
        for sign in (-1,1):
            lines.pop((False,sign*school.b),None)
            lines[True,sign*school.a] = [(-school.b,school.b)]
            holes[True,sign*school.a].append((-3.1,4.1))
        for (axis,k),segments in lines.items():
            for a,b in merge(segments):
                for start,end in subtract(a,b,holes[axis,k]):
                    self.walls.append((axis,k,start,end,.18,school.h,'plaster'))

        for wall in array(data.get('walls',[])):
            fields(wall,('from','to'),('height','thickness','material','openings'))
            x,y = point(*array(wall['from'],2),school)
            u,v = point(*array(wall['to'],2),school)
            check((x==u) != (y==v),"walls must be horizontal or vertical with nonzero length")
            axis,k = (True,x) if x==u else (False,y)
            a,b = sorted((y,v) if axis else (x,u))
            thickness = number(wall.get('thickness',.16),.06,.6)
            height = number(wall.get('height',school.h),.3,school.h)
            mat = wall.get('material','plaster')
            check(mat in ('brick','plaster','wood','trim'),"unknown wall material")
            gaps = []
            for gap in array(wall.get('openings',[])):
                offset,width = array(gap,2)
                width = number(width,.8,b-a)
                start = a+number(offset,0,b-a-width+1e-6)
                check(not any(start<r and start+width>l for l,r in gaps),"overlapping openings")
                gaps.append((start,start+width))
            for start,end in subtract(a,b,gaps):
                check(not any(t==axis and abs(k-p)<(thickness+th)/2 and min(end,r)>max(start,l)
                              for t,p,l,r,th,*_ in self.walls),"overlapping wall")
                rect = (k-thickness/2,start,k+thickness/2,end) if axis else (start,k-thickness/2,end,k+thickness/2)
                for room in self.rooms:
                    x,y=room.entry()
                    w,d=(.95,.38) if room.line[0] else (.38,.95)
                    check(not overlap(rect,(x-w,y-d,x+w,y+d)),f"wall obstructs room {room.id} door")
                self.walls.append((axis,k,start,end,thickness,height,mat))

    def validate_access(self, school, z):
        # Conservative 10 cm walk grid at standing height, based on the same
        # boxes/radius as Walk.h. Closed classroom doors are obstacles.
        scale = 10
        mx,my = int((school.a-.3)*scale),int((school.b-.3)*scale)
        blocked = set()
        for x,y,cz,w,d,h,_,kind,*_ in school.items:
            if kind not in (1,2,3) or cz+h/2<=z+.221 or cz-h/2>=z+1.78:
                continue
            for i in range(math.ceil((x-w/2-.24)*scale),math.floor((x+w/2+.24)*scale)+1):
                for j in range(math.ceil((y-d/2-.24)*scale),math.floor((y+d/2+.24)*scale)+1):
                    blocked.add((i,j))
        root = (-mx,-16)
        seen,queue = {root},deque([root])
        check(root not in blocked,"left staircase obstructed")
        while queue:
            x,y = queue.popleft()
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if abs(p[0])<=mx and abs(p[1])<=my and p not in blocked and p not in seen:
                    queue.append(p)
                    seen.add(p)
        check((mx,-16) in seen,"right staircase unreachable")
        if z==0:
            check(all((0,j) in seen for j in (-my,my)),"entrance obstructed")
        for x,y,u,v in self.halls:
            check(any((i,j) in seen for i in range(math.ceil(x*scale),math.floor(u*scale)+1)
                      for j in range(math.ceil(y*scale),math.floor(v*scale)+1)),"unreachable corridor")
        for room in self.rooms:
            def cell(distance):
                return tuple(round(t*scale) for t in room.entry(distance))
            check(cell(-.65) in seen and cell(.65) not in blocked, f"room {room.id}: inaccessible doorway")
