"""Build a deterministic, metre-based teaching block for both ASchool players."""
import argparse
import json
import math
import random
from pathlib import Path
if __package__:
    from .layout import Plan
else:
    from layout import Plan

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "Data/teaching_01.json"
OUTPUT = ROOT / "Content/Generated/teaching_01.scene"
WALL, STONE, FRAME, TRIM = "eee7d7", "c6bda9", "233e46", "46706c"
BRICK, TILE, WOOD, LIGHT = "aa583d", "e2decd", "c99052", "fff6d5"
# (min, max, integer). These ranges preserve clearance in this particular layout.
LIMITS = dict(floors=(1, 8, True), floor_height=(3.3, 4.2, False),
              rooms_per_wing=(1, 4, True), room_width=(7, 11, False),
              room_depth=(6.8, 10, False), corridor_width=(4.8, 6, False),
              lobby_width=(4, 8, False), desk_rows=(1, 7, True), desk_columns=(1, 8, True))


def validate(c):
    if not isinstance(c, dict) or set(c) - set(LIMITS) - {"name", "overrides", "floor_plans"}:
        raise ValueError("Unknown config field")
    if not isinstance(c.get("name"), str) or not 0 < len(c["name"]) <= 12 or any(k.isspace() for k in c["name"]):
        raise ValueError("name: use 1-12 characters without whitespace")
    def check(key, val):
        lo, hi, integer = LIMITS[key]
        if type(val) not in ((int,) if integer else (float, int)) or not lo <= val <= hi:
            raise ValueError(f"{key} must be in [{lo}, {hi}]" + (" (integer)" if integer else ""))
    for k in LIMITS:
        check(k, c.get(k))
    plans = c.get("floor_plans",{})
    if not isinstance(plans,dict) or plans.keys()-{str(i+1) for i in range(c['floors'])}:
        raise ValueError("floor_plans: unknown floor")
    rooms = {str(100*f+i) for f in range(1, c["floors"]+1) if str(f) not in plans
             for i in range(1, c["rooms_per_wing"]*4+1)}
    overrides = c.get("overrides", {})
    if not isinstance(overrides, dict) or set(overrides) - rooms:
        raise ValueError("Unknown room in overrides")
    for room, params in [("default", {}), *overrides.items()]:
        if not isinstance(params, dict) or set(params) - {"desk_rows", "desk_columns"}:
            raise ValueError(f"Invalid override for {room}")
        for k, v in params.items():
            check(k, v)
        p = c | params
        if (p["desk_columns"]-1)*0.93 > c["room_width"]-3.72 or (p["desk_rows"]-1)*0.96 > c["room_depth"]-3.75:
            raise ValueError(f"Desk layout too dense in {room}, reduce rows or columns")


class School:
    def __init__(self, config):
        validate(config)
        self.cfg = config
        self.n, self.w, self.d = (config[k] for k in ("rooms_per_wing", "room_width", "room_depth"))
        self.f, self.h = config["floors"], config["floor_height"]
        self.c, self.l = config["corridor_width"]/2, config["lobby_width"]/2
        self.a, self.b = self.l+self.n*self.w, self.c+self.d
        self.items, self.rooms = [], []
        self.sizes, self.plans = {}, {}
        for level,data in config.get('floor_plans',{}).items():
            try:
                self.plans[int(level)] = Plan(data,self)
            except ValueError as error:
                raise ValueError(f"floor_plans.{level}: {error}") from error
        ids = [r.id for p in self.plans.values() for r in p.rooms]
        ids.extend(f*100+i+1 for f in range(1,self.f+1) if f not in self.plans for i in range(self.n*4))
        if not 1<=len(ids)<=1000 or len(ids)!=len(set(ids)):
            raise ValueError("Building needs 1–1000 globally unique room ids")
        self.steps = math.ceil(self.h/0.38)

    # z is the bottom, x/y are centres. Kind: decoration, collider, door,
    # opening pane, foliage, sign. Material selects the native surface shader.
    def box(self, x, y, z, w, d, h, col=WALL, kind=1, mat=0, tag="-"):
        assert min(w, d, h) > 0
        self.items.append((x, y, z+h/2, w, d, h, col, kind, mat, tag))

    def sign(self, x, y, z, w, h, text, col=FRAME):
        self.box(x, y, z, w, .045, h, col, 5, 0, text)

    def classroom(self, x, side, z, number):
        w, d, h, c, B = self.w, self.d, self.h, self.c, self.box
        s, y = side, side*self.b
        p = self.cfg | self.cfg.get("overrides", {}).get(str(number), {})
        self.rooms.append((number, x, s*(c+d/2), z, x-w/2+1.02, s*c))
        self.sizes[number] = w,d
        # Partition, door opening and sliding leaf
        middle = s*c
        door = x-w/2+1.02
        B(x-w/2+.2, middle, z, .4, .18, h)
        B(x+.82, middle, z, w-1.64, .18, h)
        B(door, middle, z+2.38, 1.24, .18, h-2.38)
        for dx in [-.61, .61]:
            B(door+dx, middle, z, .065, .23, 2.4, FRAME)
        B(door, middle, z+2.32, 1.24, .23, .08, FRAME)
        B(door, middle-s*.13, z, 1.16, .07, 2.33, "95613d", 2, 4, str(number))
        self.sign(door, middle-s*.13, z+2.48, .8, .36, str(number))
        B(x+.82, middle-s*.10, z+.05, w-1.64, .03, .86, TRIM, 0)
        B(x+.82, middle-s*.13, z+.91, w-1.64, .06, .045, WOOD, 0)
        # Visible from the corridor even with a door open.
        self.sign(door+2.23, middle-s*.12, z+1.48, .78, .34, str(number))
        self.facade(x,side,z)
        self.furniture(x,middle,s,w,z,p["desk_rows"],p["desk_columns"])
        for dx in [-w*.25, 0, w*.25]:
            for v in [.27, .7]:
                B(x+dx, s*(c+d*v), z+h-.3, 1.6, .36, .1, LIGHT, 0, 7)

    def facade(self,x,s,z):
        w,h,y,B = self.w,self.h,s*self.b,self.box
        # Exterior brickwork, deep pilasters, mullions and operable windows
        B(x, y, z, w, .32, .97, BRICK, 1, 2)
        B(x, y, z+h-.68, w, .32, .68, BRICK, 1, 2)
        B(x, y+.16*s, z+.87, w, .34, .11, STONE)
        B(x, y+.19*s, z+h-.39, w, .5, .27, WALL)
        for i in [-1, 1]:
            B(x+i*(w/2-.41), y, z+.97, .82, .32, h-1.65, BRICK, 1, 2)
            B(x+i*(w/2-.17), y+.22*s, z, .34, .46, h, WALL)
        pitch = (w-1.64)/5
        for i in range(6):
            xx = x+(i-2.5)*pitch
            B(xx, y, z+.97, .085, .19, h-1.65, FRAME)
            if i < 5:
                B(xx+pitch/2, y, z+.99, pitch-.08, .04, h-1.69, "6eabb9", 3, 6)
        for level in [.98, h-1.23, h-.71]:
            B(x, y, z+level, w-1.55, .16, .065, FRAME)
    def furniture(self,x,middle,s,w,z,rows,columns,vertical=False):
        def B(px,py,pz,width,depth,*args):
            if vertical:
                self.box(py,px,pz,depth,width,*args)
            else:
                self.box(px,py,pz,width,depth,*args)
        B(x+.57, middle+s*.13, z+.88, w-3.3, .1, 1.52, WOOD, 0, 4)
        B(x+.57, middle+s*.2, z+.94, w-3.44, .06, 1.4, "204b43", 0)
        B(x+.57, middle+s*.28, z+.87, w-3.28, .21, .046, STONE, 0)
        B(x+.57, middle+s*1.03, z, 1.36, .56, .94, "945838", 1, 4)
        B(x+.57, middle+s*1.03, z+.94, 1.5, .68, .075, WOOD, 0, 4)
        for i in range(rows):
            for j in range(columns):
                xx = x+(j-(columns-1)/2)*.93 + (.22 if j>=columns/2 else -.22)
                yy = middle+s*(2.14+i*.96)
                B(xx, yy, z+.7, .75, .45, .07, "daa769", 1, 4)
                B(xx, yy+s*.44, z+.42, .39, .36, .06, WOOD, 1, 4)
                B(xx, yy+s*.61, z+.45, .39, .055, .4, TRIM, 0)
                for u in [-1, 1]:
                    B(xx+u*.29, yy, z, .045, .36, .7, FRAME, 0)
                    B(xx+u*.15, yy+s*.44, z, .034, .29, .42, FRAME, 0)
    def interior(self,plan,z):
        materials = {'plaster':(WALL,0),'brick':(BRICK,2),'wood':(WOOD,4),'trim':(TRIM,0)}
        def segment(vertical,k,a,b,base,thickness,height,color,kind=1,mat=0,tag="-"):
            x,y,w,d = (a+b)/2,k,b-a,thickness
            if vertical:
                x,y,w,d = y,x,d,w
            self.box(x,y,z+base,w,d,height,color,kind,mat,tag)
        for axis,k,a,b,t,h,material in plan.walls:
            color,mat = materials[material]
            segment(axis,k,a,b,0,t,h,color,1,mat)
        lamps = []
        def light_grid(rect,hall):
            x,y,u,v = rect
            nx,ny = (max(1,math.ceil(span/(6 if hall else 4.5))) for span in (u-x,v-y))
            for i in range(nx):
                for j in range(ny):
                    px,py = x+(i+.5)*(u-x)/nx,y+(j+.5)*(v-y)/ny
                    if not any(abs(px-a)<1.8 and abs(py-b)<1.3 for a,b in lamps):
                        lamps.append((px,py))
                        self.box(px,py,z+self.h-.3,min(1.6,u-x-.3),.36,.1,LIGHT,0,7,
                                 "hall" if hall else "room")
        for room in plan.rooms:
            x,y = room.center
            a,b,u,v = room.rect
            self.rooms.append((room.id,x,y,z,*room.entry()))
            self.sizes[room.id] = u-a,v-b
            axis,k,lo,hi = room.line
            pos = room.door
            segment(axis,k,pos-.62,pos+.62,2.38,.18,self.h-2.38,WALL)
            for edge in (pos-.61,pos+.61):
                segment(axis,k,edge-.0325,edge+.0325,0,.23,2.4,FRAME)
            segment(axis,k,pos-.62,pos+.62,2.32,.23,.08,FRAME)
            segment(axis,k,pos-.58,pos+.58,0,.07,2.33,"95613d",2,4,str(room.id))
            sign = 1 if room.side in ('west','south') else -1
            segment(axis,k-sign*.14,pos-.4,pos+.4,2.48,.045,.36,FRAME,6 if axis else 5,0,str(room.id))
            if room.desks:
                self.furniture((lo+hi)/2,k,sign,hi-lo,z,*room.desks,vertical=axis)
            light_grid(room.rect,False)
        for hall in plan.halls:
            light_grid(hall,True)

    def stair(self, side, z, level):
        a, h, B, s = self.a, self.h, self.box, side
        # Lower landing opens into the corridor. Two switchback flights share a half landing.
        B(s*(a+2.1), -1.95, z-.2, 4.2, 2.3, .2, TILE, 1, 3)
        B(s*(a+4.2), .5, z, .22, 7.2, h, BRICK, 1, 2)
        for yy in [-3.1, 4.1]:
            B(s*(a+2.1), yy, z, 4.2, .23, h, BRICK, 1, 2)
        B(s*(a+.02), 1.66, z, .16, 4.88, h)
        self.sign(s*(a+2.12), -2.96, z+1.44, 1.08, .58, f"{level+1}F")
        if level == self.f-1:
            B(s*(a+3.15), -.76, z, 2.1, .11, 1.1, TRIM)
            B(s*(a+2.1), .7, z, .12, 3, 1.1, TRIM)
            B(s*(a+2.1), .5, z+h-.2, 4.4, 7.5, .22, STONE)
            return
        B(s*(a+2.1), 3.15, z+h/2-.2, 4.2, 1.9, .2, STONE)
        B(s*(a+2.1), .7, z, .12, 3, h, TRIM)
        for flight in range(2):
            for i in range(self.steps):
                yy = -.8+(i+.5)*3/self.steps
                top = z+h/2*(flight+(i+1)/self.steps)
                B(s*(a+(1.05 if flight else 3.15)), 1.4-yy if flight else yy,
                  top-.22, 2.1, 3/self.steps, .22, STONE if i%2 else TILE)

    def grounds(self):
        B, b, a = self.box, self.b, self.a
        B(0, 0, -.35, 220, 190, .32, "799555", 1, 8)
        B(0, 0, -.08, 2*a+13, 2*b+9, .075, "b7b4a9", 1, 1)
        B(0, -b-43, -.08, 7.6, 77, .075, "c9c4b4", 1, 1)
        B(0, -b-19, -.08, 190, 4, .08, "bbb9b1", 1, 1)
        rng = random.Random(106)
        for s in [-1, 1]:
            B(s*3.88, -b-43, -.03, .15, 77, .11, STONE)
            for j in range(5):
                x, y = s*4.6, -b-6-j*8
                B(x, y, 0, .14, .14, 3.4, FRAME)
                B(x, y, 3.4, .36, .36, .56, LIGHT, 0, 7)
                B(x, y, 3.96, .49, .49, .12, FRAME, 0)
            for t in [-1, 1]:
                B(s*(a/2+2), t*(b+2.7), -.02, a-6, 1.24, .34, STONE)
                B(s*(a/2+2), t*(b+2.7), .32, a-6.3, 1.02, .54, "507740", 1, 8)
        for i in range(92):
            x, y = rng.uniform(-67, 67), rng.uniform(-58, 58)
            if (abs(x)<a+8 and abs(y)<b+6) or abs(y+b+19)<3 or (y<0 and abs(x)<7):
                continue
            h = rng.uniform(4, 8)
            B(x, y, -.05, .36, .35, h*.69, "634635", 1, 4)
            for j in range(5):
                r = h*rng.uniform(.39,.62)
                B(x+rng.uniform(-1.3,1.3), y+rng.uniform(-1,1), h*(.38+j*.078),
                  r, r, r, rng.choice(["628845","86a951","447349","607f38"]), 4, 5)

    def build(self):
        B, a, b, h, l = self.box, self.a, self.b, self.h, self.l
        self.grounds()
        for floor in range(self.f):
            z = h*floor
            plan = self.plans.get(floor+1)
            B(0, 0, z-.2, 2*a, 2*b, .2, TILE, 1, 3)
            for s in [-1, 1]:
                self.stair(s, z, floor)
                B(s*(a-.48), -1.54, z+2.36, .09, 1.57, .49, FRAME, 6, 0, "楼梯")
                B(s*(a-.48), -1.54, z+2.85, .045, .14, h-3.05, FRAME, 0)
                if plan:
                    continue
                for side in [-1, 1]:
                    for i in range(self.n+1):
                        B(s*(l+i*self.w), side*(self.c+self.d/2), z, .18, self.d, h)
            if plan:
                self.interior(plan,z)
            for side in [-1, 1]:
                for i in range(2*self.n):
                    x = (i-self.n+.5)*self.w+(-l if i<self.n else l)
                    if plan:
                        self.facade(x,side,z)
                        continue
                    num = (floor+1)*100+1+i+(2*self.n if side>0 else 0)
                    self.classroom(x, side, z, num)
                    if side < 0:  # One shared row down the corridor.
                        B(x, 0, z+h-.28, 1.6, .38, .08, LIGHT, 0, 7)
                for s in [-1, 1]:
                    B(s*(l-.19), side*b, z, .38, .82, h, FRAME)
                B(0, side*b, z+h-.66, l*2, .48, .66, FRAME)
                if floor:
                    B(0, side*b, z, l*2, .29, .9, TRIM)
                    for j in range(4):
                        B((j-1.5)*l/2, side*b, z+.9, l/2-.06, .06, h-1.56, "6eabb9", 3, 6)
                    for j in range(-1, 2):
                        B(j*l/2, side*b, z+.9, .08, .2, h-1.56, FRAME)
            self.sign(0, b-.28, z+h-.6, 2.3, .46, f"{floor+1}F")
            if plan:
                try:
                    plan.validate_access(self,z)
                except ValueError as error:
                    raise ValueError(f"floor_plans.{floor+1}: {error}") from error
                continue
            self.sign(0, -self.c+.2, z+2.41, 3.5, .45, f"←楼梯·{floor+1}F·楼梯→")
            for px in (-1.55,1.55):
                B(px,-self.c+.2,z+2.86,.035,.035,h-3.06,FRAME,0)
        B(0, 0, self.f*h-.2, a*2+.96, b*2+1.2, .38, STONE)
        B(0, 0, self.f*h+.18, a*2+.58, b*2+.65, .32, FRAME)
        B(0, -b-1.32, 2.85, 2*l+1.25, 3.4, .26, STONE)
        self.sign(0, -b-3.05, 2.94, 2*l+1.25, .98, self.cfg["name"])
        for s in [-1, 1]:
            B(s*(l-.12), -b-2.56, 0, .32, .32, 2.89, FRAME)
        return self

    def serialize(self, out):
        print("AS2" if self.plans else "AS1", self.f, self.h, self.a, self.b, self.c,
              self.steps, len(self.rooms), len(self.items), file=out)
        for r in self.rooms:
            extra = self.sizes[r[0]] if self.plans else ()
            print(*r,*extra,file=out)
        for item in self.items:
            print(*(round(v, 5) for v in item[:6]), *item[6:], file=out)

    def write(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as out:
            self.serialize(out)
        temp.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path, nargs="?", default=DEFAULT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        scene = School(json.loads(args.config.read_text(encoding="utf-8-sig"))).build()
    except ValueError as error:
        parser.error(f"{args.config}: {error}")
    scene.write(args.output)
    print(f"{scene.f} floors, {len(scene.rooms)} rooms, {len(scene.items)} objects -> {args.output}")
