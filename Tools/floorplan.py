"""Generate an offline floor-by-floor viewer from the actual scene boxes."""
from pathlib import Path
import argparse
import json
from generate import School, ROOT, DEFAULT


def drawings(s):
    levels = []
    for i in range(s.f):
        z = i*s.h
        rooms = []
        for num,x,y,floor,_,_ in s.rooms:
            if floor==z:
                rooms.append((num,x,y,*s.sizes[num]))
        plan = s.plans.get(i+1)
        halls = plan.halls if plan else [(-s.a,-s.c,s.a,s.c),(-s.l,-s.b,s.l,s.b)]
        boxes = []
        for x,y,cz,w,d,h,col,kind,mat,_ in s.items:
            if abs(x)>s.a+.01 or abs(y)>s.b+.01:
                continue
            if kind==1 and cz-h/2<z+.8 and cz+h/2>z+.12:
                style = 'furniture' if h<1 and mat==4 else 'wall'
            elif kind in (2,3) and z<cz<z+s.h:
                style = 'door' if kind==2 else 'glass'
            else:
                continue
            boxes.append([style,*[round(t,4) for t in (x,y,w,d)]])
        levels.append(dict(rooms=rooms,halls=halls,boxes=boxes,custom=bool(plan)))
    return dict(name=s.cfg['name'],a=s.a,b=s.b,levels=levels)


def write(s,path):
    template = Path(__file__).with_name("floorplan.html").read_text(encoding='utf-8')
    payload = json.dumps(drawings(s),separators=(',',':')).replace('<',r'\u003c')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(template.replace('/*DATA*/',payload),encoding='utf-8')
    print(path)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('config',type=Path,nargs='?',default=DEFAULT)
    parser.add_argument('--output',type=Path,default=ROOT/'Preview/FloorPlan.html')
    args=parser.parse_args()
    write(School(json.loads(args.config.read_text(encoding='utf-8-sig'))).build(),args.output)
