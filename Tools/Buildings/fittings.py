"""Local u runs along the wall. Distances p increase from corridor to balcony."""


def templates(cfg, n, count, fields, number, require):
    types = cfg['room_types']
    require(isinstance(types, dict) and cfg['default_room'] in types, 'Unknown default_room')
    for key, t in types.items():
        fields(t, 'bathroom window_width rail_height')
        number(t['rail_height'], 'rail_height', 1, 1.5)
        if t['window_width'] is not None:
            number(t['window_width'], 'window_width', .7, 3)
        bath = t['bathroom']
        if bath is not None:
            fields(bath, 'width depth door')
            width = number(bath['width'], 'bath width', 1.6, 3)
            number(bath['depth'], 'bath depth', 1.9, 3.4)
            number(bath['door'], 'bath door', .74, (width-.14)/2)
    selected = {}
    require(isinstance(cfg['assignments'], list), 'Expected room assignments')
    for rule in cfg['assignments']:
        fields(rule, 'side floors bays template')
        require(rule['side'] in ('front','back') and rule['template'] in types, 'Invalid template or side')
        floors = rule['floors']
        if floors == 'all':
            floors = list(range(1,n+1))
        require(isinstance(floors,list) and floors and isinstance(rule['bays'],list) and rule['bays'],
                'Specify floors and bays')
        for floor in floors:
            for b in rule['bays']:
                number(floor,'assignment floor',1,n,True)
                number(b,'assignment bay',1,count,True)
                addr = (floor,rule['side'],b)
                require(addr not in selected, f'Duplicate assignment {addr}')
                selected[addr] = rule['template']
    return selected


def furnish(room, template, piece, controls, z, top, half, wall, inner, facade,
            edge, op, win, require, finish=None):
    """Spawn static detail and linked moving parts, all in metres."""
    x1,x2 = room['bounds']
    side = 1 if room['side']=='back' else -1
    dh,dw,bd = op['door_height'],op['door_width'],op['balcony_door']
    sill = z+op['window_sill']
    head = sill+op['window_height']
    mid = room['door']
    start = half+wall
    courtyard=finish and 'courtyard' in finish
    sash='Frame' if courtyard else 'Metal'

    def slider(kind, a, b, p, low, high, distance, glass=False):
        # Only this small set of pieces moves. A non-solid sensor stays on the opening.
        def bounds(u,v,d,e,f,g):
            return [round(t,5) for t in (u,v,min(side*d,side*e),max(side*d,side*e),f,g)]
        parts = []
        def part(mat,*coords):
            parts.append([mat,*bounds(*coords)])
        if glass:
            frame=.045
            part('Glass',a+frame,b-frame,p-.006,p+.006,low+frame,high-frame)
            for t in (a,b-frame):
                part(sash,t,t+frame,p-.017,p+.017,low,high)
            for t in (low,high-frame):
                part(sash,a+frame,b-frame,p-.017,p+.017,t,t+frame)
            grip=low+(high-low)*.42
            part('Trim',a+.02,a+.055,p-.033,p+.033,grip,grip+.21)
        else:
            part('Wood' if kind=='Door' else 'BathDoor',a,b,p-.022,p+.022,low,high)
            part('Metal',a+.07,a+.105,p-.038,p+.038,z+.91,z+1.15)
        controls.append(dict(kind=kind, travel=distance, parts=parts,
                             target=bounds(a,b,p-.032,p+.032,low,high)))
        room.setdefault('controls',{})[kind]=len(controls)

    def casing(a,b,p,q,mat='Metal'):
        for t in (a-.042,b):
            piece(mat,t,t+.042,p-.012,q+.012,z,z+dh)
        piece(mat,a-.042,b+.042,p-.012,q+.012,z+dh,z+dh+.04)

    left,right = mid-dw/2,mid+dw/2
    require(right+dw <= x2, 'Room door needs a clear sliding pocket')
    casing(left,right,half,start)
    slider('Door',left,right,half+wall/2,z+.012,z+dh,dw)
    for a,b in ((x1,left-.043),(right+.043,x2)):
        if b-a>.01:
            piece('Trim',a,b,half-.014,half,z,z+.12)

    a=room['balcony']-bd/2
    w=room['window']-win/4
    require(a+2*bd<=x2,'Balcony slider exceeds wall')
    casing(a,a+bd,inner,facade,sash)
    # The balcony panel runs inside the window track, leaving the sliding sash independent.
    slider('Balcony',a,a+bd,inner-.043,z+.015,z+dh,bd,True)
    slider('Window',w,w+win/2,inner+.03,sill,head,win/2,True)
    p=facade-.035
    piece('Glass',w+win/2,w+win,p-.006,p+.006,sill,head)
    for t in (w+win/2,w+win-.04):
        piece(sash,t,t+.04,p-.02,p+.02,sill,head)
    for t in (sill,head-.04):
        piece(sash,w+win/2,w+win,p-.02,p+.02,t,t+.04)
    projection=finish['sill_projection'] if finish else .04
    piece('Trim',w-.04,w+win+.04,inner-.065,facade+projection,sill-.05,sill)
    piece('Tile',x1,x2,facade,edge-.12,z,z+.018)
    rail = z+template['rail_height']
    if not courtyard:
        base=z+(finish['rail_base'] if finish else .48)
        piece('Rail',x1,x2,edge-.12,edge,z,base-(.052 if finish else 0))
        piece('Metal',x1,x2,edge-.10,edge-.02,rail-.055,rail)
        for t in (x1,(x1+x2)/2-.025,x2-.05):
            piece('Metal',t,t+.05,edge-.085,edge-.035,base,rail-.055)
        piece('Glass',x1+.05,x2-.05,edge-.064,edge-.056,base,rail-.055)

    bath = template['bathroom']
    if bath is None:
        return
    # The wet room is on the high-u side of the entry, with its door facing the bed area.
    l = x2-bath['width']
    r = start+bath['depth']
    require(l-.08 > right+.045 and inner-r>2.1, f'Bathroom blocks passage in {room["side"]} bay {room["bay"]}')
    piece('Tile',l-.08,l,start,r+.08)
    piece('Tile',l,x2,start,start+.012)
    piece('Tile',x2-.012,x2,start+.012,r)
    piece('Tile',l,x2,start,r,z,z+.016)
    u = l+.11
    v = u+bath['door']
    piece('Tile',l,u,r,r+.08)
    piece('Tile',v,x2,r,r+.08)
    piece('Tile',u,v,r,r+.08,z+dh,top)
    casing(u,v,r,r+.08)
    slider('Bathroom',u,v,r+.04,z+.02,z+dh,bath['door'])
    room['bath'] = dict(door=(u+v)/2, face=r+.04, width=x2-l, depth=r-start)
    # Ceramic WC, vanity with basin and mirror, shower riser, spray head and floor drain.
    piece('Porcelain',l+.15,l+.61,start+.03,start+.22,z+.02,z+.79)
    piece('PorcelainRound',l+.25,l+.51,start+.18,start+.60,z+.02,z+.26)
    piece('PorcelainBowl',l+.175,l+.585,start+.155,start+.715,z+.15,z+.405)
    piece('PorcelainRound',l+.17,l+.59,start+.15,start+.72,z+.38,z+.42)
    piece('PorcelainRound',l+.18,l+.58,start+.16,start+.71,z+.421,z+.46)
    piece('ChromeRound',l+.345,l+.415,start+.095,start+.155,z+.79,z+.802)
    piece('Wood',x2-.4,x2,r-.78,r-.09,z+.18,z+.79)
    piece('Porcelain',x2-.44,x2,r-.81,r-.06,z+.79,z+.83)
    for a,b in ((x2-.44,x2-.395),(x2-.125,x2)):
        piece('Porcelain',a,b,r-.81,r-.06,z+.83,z+.91)
    for v0 in (r-.81,r-.115):
        piece('Porcelain',x2-.395,x2-.125,v0,v0+.055,z+.83,z+.91)
    piece('ChromeRound',x2-.29,x2-.23,r-.465,r-.405,z+.83,z+.838)
    piece('ChromeRound',x2-.1,x2-.065,r-.46,r-.42,z+.91,z+1.07)
    piece('Trim',x2-.23,x2-.065,r-.46,r-.42,z+1.07,z+1.10)
    piece('Mirror',x2-.03,x2,r-.75,r-.12,z+1.12,z+1.9)
    piece('ChromeRound',x2-.06,x2-.03,start+.39,start+.42,z+.85,z+2.13)
    piece('Trim',x2-.37,x2-.03,start+.39,start+.42,z+2.13,z+2.16)
    piece('ChromeRound',x2-.48,x2-.22,start+.275,start+.535,z+2.09,z+2.13)
    piece('Trim',x2-.105,x2-.012,start+.28,start+.53,z+.94,z+1.015)
    piece('Trim',l+.65,x2-.49,start+.015,start+.12,z+1.33,z+1.37)
    piece('Accent',l,x2,start+.012,start+.018,z+1.69,z+1.785)
    piece('Accent',x2-.018,x2-.012,start+.012,r,z+1.69,z+1.785)
    piece('Metal',x2-.38,x2-.25,start+.32,start+.45,z+.016,z+.022)
    piece('Panel',l+.33,x2-.33,start+.9,start+1.1,top-.035,top)
