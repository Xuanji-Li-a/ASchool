"""Compile a read-only Jiading mass and independent dorm plan into local metre boxes."""
from pathlib import Path
import hashlib
import json
import math
import sys
ROOT = Path(__file__).resolve().parents[2]
if not __package__:
    sys.path.insert(0, str(ROOT))
from Tools.Buildings import fittings, furniture, facade as skin

CAMPUS = ROOT/'Data/Jiading/campus.json'
CONFIG = ROOT/'Data/Buildings/Jiading/Y19.json'
OUT = ROOT/'Build/Y19'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(value, name, lo, hi, integer=False):
    require(type(value) in ((int,) if integer else (int, float)) and lo <= value <= hi,
            f'{name}: expected {"integer " if integer else ""}in [{lo:g}, {hi:g}], got {value}')
    return value


def fields(obj, keys):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()), f'Expected fields: {keys}, got {obj}')


def reference(campus, name):
    found = [b for b in campus['masses'] if b['name'] == name]
    require(len(found) == 1, f'Expected exactly one campus mass named {name}')
    b = found[0]
    x, y, z = b['position']
    angle = math.radians(-b['rotation'])
    c, s = math.cos(angle), math.sin(angle)
    ring = [(x+c*u-s*v, y+s*u+c*v) for u, v in b['rings'][0]]
    require(3 <= len(ring) <= 128, 'Invalid footprint')
    # Every minimum-area rectangle has a side on a convex hull edge.
    # Evaluate all vertex pairs so concave outlines work without a GIS dependency.
    def bounds(a):
        c, s = math.cos(a), math.sin(a)
        us = [x*c+y*s for x,y in ring]
        vs = [y*c-x*s for x,y in ring]
        u, v = (max(us)+min(us))/2, (max(vs)+min(vs))/2
        return max(us)-min(us), max(vs)-min(vs), [u*c-v*s, u*s+v*c, z]
    axes = [math.atan2(v-y,u-x) for i,(x,y) in enumerate(ring) for u,v in ring[:i] if (u,v)!=(x,y)]
    axis = min(axes, key=lambda a: math.prod(bounds(a)[:2]))
    length, width, center = bounds(axis)
    if length < width:
        length, width = width, length
        axis += math.pi/2
    axis = (axis+math.pi/2) % math.pi - math.pi/2
    return dict(center=center, ring=ring, axis=math.degrees(axis), length=length,
                width=width, height=b['height'], anchor=b['position'])


def compile_plan(cfg, campus):
    if cfg.get('schema')==1:
        cfg=dict(cfg,schema=2,room_types={'standard':dict(bathroom=None,window_width=None,rail_height=1.1)},
                 default_room='standard',assignments=[])
    fields(cfg, 'schema id units source provenance envelope structure layout openings stair room_types default_room assignments'
           + (' furniture' if cfg.get('schema')==3 else '') + (' facade' if 'facade' in cfg else ''))
    require(cfg['schema'] in (2,3) and (cfg['id'],cfg['units']) == ('Y19','m'), 'Expected Y19 schema 2/3 in metres')
    ref = reference(campus, cfg['source'])
    env, st, plan, op, steps = (cfg[k] for k in ('envelope','structure','layout','openings','stair'))
    fields(env, 'length width height')
    fields(st, 'floor_count floor_height slab outer_wall partition')
    fields(plan, 'corridor balcony bay_widths stairs entrance standard overrides')
    fields(op, 'door_width door_height door_offset balcony_door window_width window_sill window_height')
    fields(steps, 'risers_per_run tread landing')
    L,W,H = [number(ref[k] if env[k] is None else env[k], k, low, high)
             for k,low,high in [('length',18,140),('width',16,40),('height',3,80)]]
    n = number(st['floor_count'], 'floor_count', 2, 16, True)
    h = number(st['floor_height'], 'floor_height', 2.7, 4.5)
    slab = number(st['slab'], 'slab', .1, .35)
    ext = number(st['outer_wall'], 'outer_wall', .12, .5)
    wall = number(st['partition'], 'partition', .08, .32)
    parapet = H-n*h
    require(.1 <= parapet <= 2.5, f'height {H:.3f} - {n} floors x {h} = {parapet:.3f} m. Set envelope.height or floor_height (roof 0.1..2.5 m).')
    half = number(plan['corridor'], 'corridor', 1.5, 5)/2
    edge = W/2
    facade = edge-number(plan['balcony'], 'balcony', 1.1, 3)
    inner = facade-ext
    depth = inner-half-wall
    clear = h-slab
    risers = number(steps['risers_per_run'], 'risers_per_run', 6, 15, True)
    rise = h/(2*risers)
    require(.115 <= rise <= .205, f'Invalid stair rise {rise:.3f} m')
    tread = number(steps['tread'], 'tread', .26, .42)
    first = half+wall+number(steps['landing'], 'landing', 1.35, 3)
    last = first+risers*tread
    require(inner-last >= 1.4, f'Stair landing too small: {inner-last:.2f} m')
    dw = number(op['door_width'], 'door_width', .8, 1.6)
    dh = number(op['door_height'], 'door_height', 2, clear-.08)
    offset = number(op['door_offset'], 'door_offset', .1, 3)
    bd = number(op['balcony_door'], 'balcony_door', .8, 1.5)
    default_win = number(op['window_width'], 'window_width', .6, 3)
    sill = number(op['window_sill'], 'window_sill', .65, 1.3)
    wh = number(op['window_height'], 'window_height', .6, clear-sill-.08)
    finish=cfg.get('facade')
    if 'facade' in cfg:
        skin.validate(finish,clear,edge-facade,op,slab,parapet,fields,number,require)
    widths = plan['bay_widths']
    require(isinstance(widths,list) and 5 <= len(widths) <= 40, 'Expected 5..40 bay_widths')
    count = len(widths)
    assignments=fittings.templates(cfg,n,count,fields,number,require)
    controls=[]
    # Widths run between partition axes. Outer axes lie half a partition outside the clear face.
    run = L-2*ext+wall
    missing = widths.count(None)
    rest = run-sum(number(v, 'bay_width', 2, 12) for v in widths if v is not None)
    require(missing or abs(rest) < .0001, f'Bay axes must span {run:.4f} m (remaining {rest:.4f})')
    xs = [-run/2]
    for w in widths:
        pitch = rest/missing if w is None else w
        require(2 <= pitch <= 12, f'Invalid bay width {pitch:.3f} m')
        xs.append(xs[-1]+pitch)
    stairs = plan['stairs']
    require(isinstance(stairs,list) and len(stairs) >= 2, 'Provide at least two stair bays')
    for b in stairs:
        number(b, 'stairs', 1, count, True)
    require(len(set(stairs)) == len(stairs), 'Duplicate stair bay')
    lobby = plan['entrance']
    fields(lobby, 'bay span width')
    entry = number(lobby['width'], 'entrance width', 1.4, 6)
    overrides = plan['overrides']
    require(isinstance(overrides,dict) and set(overrides) <= {str(k+1) for k in range(n)}, 'Invalid floor override')
    require(isinstance(plan['standard'],list), 'standard must be a list')
    for row in plan['standard']:
        fields(row,'side bay span type')
    boxes, rooms, towers, signs = [], [], {}, []
    def box(mat,x1,x2,y1,y2,z1,z2):
        require(x2-x1>.0001 and y2-y1>.0001 and z2-z1>.0001, f'Degenerate {mat} at {x1}, {y1}, {z1}')
        boxes.append([mat]+[round(t,6) for t in (x1,x2,y1,y2,z1,z2)])
    box('Lawn',-145,145,-145,145,-.65,-slab)
    box('Stone',-L/2-8,L/2+8,-edge-42,-edge,-slab,0)
    box('Stone',-L/2-8,L/2+8,edge,edge+8,-slab,0)
    for a in (-L/2-8,L/2):
        box('Stone',a,a+8,-edge,edge,-slab,0)
    for k in range(n):
        z = k*h
        top = z+clear
        for u in xs[1::2]:
            box('Panel',u-.65,u+.65,-.14,.14,top-.04,top)
        room_rows = {(s,b):(1,'room') for s in ('front','back') for b in range(1,count+1)}
        def insert(side,b,span,kind,replace=False):
            number(b,'bay',1,count,True)
            number(span,'span',1,count-b+1,True)
            require(side in ('front','back'), f'Invalid side {side}')
            # A floor override may replace whole cells, never half a merged room.
            occupied = [(s,j) for (s,j),(length,t) in room_rows.items()
                        if s==side and j < b+span and j+length > b]
            for key in occupied:
                length,t = room_rows[key]
                require(key[1]>=b and key[1]+length<=b+span and
                        (t=='room' or (replace and t=='common')), f'Overlap on floor {k+1}: {side} {b}, {key}')
                del room_rows[key]
            room_rows[side,b]=(span,kind)
        for b in stairs:
            insert('back',b,1,'stair')
        if k==0:
            insert('front',lobby['bay'],lobby['span'],'lobby')
        for custom,rows in enumerate([plan['standard'], overrides.get(str(k+1),[])]):
            require(isinstance(rows,list),'Expected a list of floor cells')
            used=set()
            for row in rows:
                fields(row,'side bay span type')
                require(row['type'] in ('common','room'), 'Expected room or common')
                insert(row['side'],row['bay'],row['span'],row['type'],bool(custom))
                keys={(row['side'],j) for j in range(row['bay'],row['bay']+row['span'])}
                require(not keys & used,'Duplicate room assignment')
                used.update(keys)
        # Full-width front slab. Cut actual holes for the two return flights.
        box('Floor',-L/2,L/2,-edge,first,z-slab,z)
        cursor=-L/2
        if k:
            for b in sorted(stairs):
                left,right=xs[b-1]+wall/2,xs[b]-wall/2
                box('Floor',cursor,left,first,edge,z-slab,z)
                box('Floor',left,right,inner,edge,z-slab,z)
                cursor=right
        box('Floor',cursor,L/2,first,edge,z-slab,z)
        for a in [-L/2,L/2-ext]:
            box('Shell',a,a+ext,-edge,edge,z,top)
        for (side,b),(span,kind) in sorted(room_rows.items()):
            sign=1 if side=='back' else -1
            x1,x2=xs[b-1]+wall/2,xs[b+span-1]-wall/2
            mid=(x1+x2)/2
            width=x2-x1
            def piece(mat,a,b,p,q,low=z,high=top):
                v,t=(p,q) if sign==1 else (-q,-p)
                box(mat,a,b,v,t,low,high)
            if b>1:
                piece('Wall',x1-wall,x1,half,edge)
            if kind=='stair':
                require(width>=2.6, f'Narrow stair bay {b}')
                towers[b]=(mid,(width+.14)/4)
                piece('Accent',x1,x2,inner,facade)
                piece('Accent',x1,x2,half,half+wall,z+dh,top)
                signs.append([mid,half-.016,z+dh+(clear-dh)/2,min(.32,(clear-dh)*.72),
                              f'{k+1}F   /   STAIR {stairs.index(b)+1}'])
                piece('Panel',mid-.55,mid+.55,first-.95,first-.68,top-.04,top)
                piece('Rail',x1,x2,edge-.12,edge,z,z+1.1)
                if k<n-1:
                    piece('Stone',x1,x2,last,inner,z+h/2-slab,z+h/2)
                    for j in range(risers):
                        a=first+j*tread
                        for l,r,high in [(x1,mid-.07,z+(j+1)*rise),
                                         (mid+.07,x2,z+h-j*rise)]:
                            piece('Tread',l,r,a,a+tread,high-rise-.045,high)
                # Continuous spine between flights, closed void at lowest and highest floors.
                piece('Accent',mid-.07,mid+.07,first,last,z,z+h-slab if k==n-1 else z+h)
                if k==0:
                    piece('Rail',mid+.07,x2,first-.1,first,z,z+1.05)
                if k==n-1:
                    piece('Rail',x1,mid-.07,first-.1,first,z,z+1.05)
                continue
            is_lobby=kind=='lobby'
            door=entry if is_lobby else dw
            dx=mid if is_lobby else x1+offset+door/2
            a,bx=dx-door/2,dx+door/2
            require(x1+.05<=a and bx<=x2-.05, f'Door does not fit {side} bay {b}')
            paint={'room':'Wall','common':'Tint','lobby':'Shell' if finish else 'Accent'}[kind]
            piece(paint,x1,a,half,half+wall)
            piece(paint,bx,x2,half,half+wall)
            piece(paint,a,bx,half,half+wall,z+dh,top)
            rooms.append(dict(floor=k+1,side=side,bay=b,span=span,kind=kind,door=dx,
                              width=width,depth=depth,bounds=[x1,x2]))
            if is_lobby:
                spawn=dx
                if finish:
                    skin.portal(piece,x1,x2,a,bx,inner,facade,top,dh,require)
                else:
                    piece('Accent',x1,a,inner,facade)
                    piece('Accent',bx,x2,inner,facade)
                    piece('Accent',a,bx,inner,facade,z+dh,top)
                    piece('Accent',x1,x2,edge,edge+1.2,top,top+slab)
                    signs.append([mid,-facade-.016,z+dh+(clear-dh)/2,min(.48,(clear-dh)*.72),'Y19'])
                continue
            for fraction in ((.39,.78) if kind=='room' and cfg['schema']==3 else (.48,)):
                y=half+wall+depth*fraction
                piece('Panel',mid-.55,mid+.55,y-.125,y+.125,top-.04,top)
            template_name=assignments.pop((k+1,side,b),cfg['default_room']) if kind=='room' else None
            template=cfg['room_types'][template_name] if template_name else dict(bathroom=None,window_width=None,rail_height=1.15)
            win=template['window_width'] or default_win
            gap=(width-bd-win)/3
            require(gap>=.09, f'Balcony door + window too wide for {side} bay {b} ({width:.3f} m)')
            a=x1+gap
            w=a+bd+gap
            piece('Shell',x1,a,inner,facade)
            piece('Shell',a,a+bd,inner,facade,z+dh,top)
            piece('Shell',a+bd,w,inner,facade)
            piece('Shell',w,w+win,inner,facade,z,z+sill)
            piece('Shell',w,w+win,inner,facade,z+sill+wh,top)
            piece('Shell',w+win,x2,inner,facade)
            rooms[-1]['balcony']=a+bd/2
            rooms[-1]['window']=w+win/4
            rooms[-1]['template']=template_name
            fittings.furnish(rooms[-1],template,piece,controls,z,top,half,wall,inner,facade,
                              edge,op,win,require,finish)
            if finish:
                skin.balcony_parts(finish,piece,x1,x2,facade,edge,z,top,w,win,z+sill,z+sill+wh,
                                   z+template['rail_height'],b,require)
    require(not assignments, f'Room assignments do not match sleeping rooms: {list(assignments)[:4]}')
    furnishing=None
    if cfg['schema']==3:
        furnishing=furniture.plan_furniture(cfg['furniture'],rooms,n,count,half,wall,h,clear,
                                            fields,number,require)
        require(set(cfg['furniture']['by_template'])<=set(cfg['room_types']),
                'Unknown room type in furniture.by_template')
    roof=n*h
    box('Floor',-L/2,L/2,-edge,edge,roof-slab,roof)
    for x in (-L/2,L/2-ext):
        box('Shell',x,x+ext,-edge,edge,roof,H)
    for y in (-edge,edge-ext):
        box('Shell',-L/2+ext,L/2-ext,y,y+ext,roof,H)
    if finish:
        skin.exterior(finish,box,signs,rooms,xs,L,edge,n,h,H,wall)
    # Waypoints use the same local metric axes as the generator, with feet on the floor.
    route=[]
    def point(x,y,k,yaw=0,label='-'):
        route.append([x,y,k*h,yaw,label])
    point(spawn,-edge-36,0,0,'Outside')
    if finish:
        point(-L/2-6,-edge-24,0,46,'Corner')
        if 'courtyard' in finish:
            point(-L*.32,-edge-8,0,39,'Courtyard')
        point(spawn,-edge-9,0,0,'Canopy')
    point(spawn,0,0,90,'Hall')
    candidates=[r for r in rooms if r['floor']==1 and r['kind']=='room']
    sample=next((r for r in candidates if 'bath' in r),candidates[0] if candidates else None)
    require(sample is not None,'Expected at least one ground-floor room')
    door=sample['door']
    s=1 if sample['side']=='back' else -1
    outward=0 if s==1 else 180
    inward=180-outward
    bath=sample.get('bath')
    fit=sample.get('furniture')
    across=fit['entry'] if fit else (bath['face']+.94 if bath else half+wall+1.4)
    far=fit['window'] if fit else inner-1.25
    point(door,s*max(0,half-1.2),0,outward,'OpenDoor')
    point(door,s*(half+wall/2),0,outward,'Guard')
    point(door,s*across,0,outward,'-' if fit else 'Room')
    if bath:
        point(bath['door'],s*across,0,inward,'OpenBathroom')
        point(bath['door'],s*(bath['face']-.62),0,inward-24*s,'Bath')
        point(bath['door'],s*across,0,inward,'CloseBathroom')
    if fit:
        point(fit['aisle'],s*across,0,outward,'Room')
        point(fit['aisle'],s*fit['study'],0,outward+56,'Desk')
        point(fit['aisle'],s*far,0)
    else:
        point(sample['window'],s*across,0)
    for action in ('OpenWindow','CloseWindow'):
        point(sample['window'],s*far,0,outward,action)
    balcony=sample['balcony']
    point(balcony,s*far,0,outward,'OpenBalcony')
    point(balcony,s*(edge-.56),0,inward-58*s,'Balcony')
    for action in ('CloseBalcony','OpenBalcony'):
        point(balcony,s*(edge-.56),0,inward,action)
    point(balcony,s*far,0,outward,'CloseBalcony')
    if fit:
        point(fit['aisle'],s*far,0,inward,'Entry')
        point(fit['aisle'],s*across,0)
    else:
        point(balcony,s*(across+1),0,inward-24*s,'Entry')
        point(balcony,s*across,0)
    point(door,s*across,0)
    point(door,s*max(0,half-1.2),0,outward,'CloseDoor')
    point(door,0,0)
    # Check each combination of bathroom and bed layout on the ground floor.
    def variant(r):
        return r['template'],r.get('furniture',{}).get('layout')
    seen={variant(sample)}
    captured={fit['people']} if fit else set()
    for room in candidates:
        if variant(room) in seen:
            continue
        seen.add(variant(room))
        side=1 if room['side']=='back' else -1
        face=0 if side==1 else 180
        point(room['door'],0,0)
        point(room['door'],side*max(0,half-1.2),0,face,'OpenDoor')
        furnishing_route=room.get('furniture')
        if furnishing_route:
            f=furnishing_route
            label='-'
            if f['people'] not in captured:
                label='Twin' if f['people']==2 else 'Quad'
                captured.add(f['people'])
            point(room['door'],side*f['entry'],0)
            point(f['aisle'],side*f['entry'],0,face,label)
            point(f['aisle'],side*f['window'],0)
            point(f['aisle'],side*f['entry'],0)
            point(room['door'],side*f['entry'],0)
        else:
            point(room['door'],side*(half+wall+1.),0)
        point(room['door'],side*max(0,half-1.2),0,face,'CloseDoor')
        point(room['door'],0,0)
    for up in (True,False):
        mid,dist=towers[stairs[0 if up else -1]]
        a,b=(mid-dist,mid+dist) if up else (mid+dist,mid-dist)
        for k in (range(n-1) if up else range(n-1,0,-1)):
            end=k+(1 if up else -1)
            point(a,0,k)
            point(a,first-.78,k,0,'Stair' if up and not k else '-')
            point(a,last+.7,(k+end)/2)
            point(b,last+.7,(k+end)/2)
            point(b,first-.78,end)
            point(b,0,end,90,'Upper' if up and end==n-1 else '-')
    point(spawn,0,0)
    point(spawn,-edge-4,0)
    return dict(reference=ref, size=[L,W,H], floors=n, bays=xs, rooms=rooms, boxes=boxes, controls=controls,
                furniture=furnishing,surfaces=finish['surfaces'] if finish else {},
                vent_height=(finish or {}).get('courtyard',{}).get('vent_height'),
                route=route, spawn=route[0][:3], signs=signs, stair_rise=rise, clear_height=clear,
                room_depth=depth, roof_height=parapet, stairs=stairs)


def main():
    raw, layout = CONFIG.read_bytes(), CAMPUS.read_bytes()
    result=compile_plan(json.loads(raw), json.loads(layout))
    result['revision']=hashlib.sha256(raw+layout).hexdigest()
    summary={k:v for k,v in result.items() if k not in ('rooms','boxes','route','controls','signs','furniture','surfaces')}
    summary['bed_spaces']=len((result['furniture'] or {}).get('instances',[]))
    summary.update(controls=len(result['controls']),bathrooms=sum('bath' in r for r in result['rooms']))
    summary.update(instances=len(result['boxes']), rooms=sum(r['kind']=='room' for r in result['rooms']))
    print(json.dumps(summary,indent=2))
    if '--check' not in sys.argv:
        OUT.mkdir(parents=True,exist_ok=True)
        temp=OUT/'plan.tmp'
        temp.write_text(json.dumps(result,allow_nan=False),encoding='utf8')
        temp.replace(OUT/'plan.json')


if __name__=='__main__':
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError) as exc:
        sys.exit(f'Y19 configuration error: {exc}')
