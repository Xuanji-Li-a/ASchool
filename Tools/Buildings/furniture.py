"""Compile shared loft-bed modules in metres, independently of the campus editor."""

def overlaps(a, b):
    return all(min(a[i+1], b[i+1])-max(a[i], b[i]) > .00001
               for i in range(0, len(a), 2))


def module(cfg, fields, number, require):
    """Local axes are length along the bed, depth from wall, height from floor."""
    bed = cfg['bed']
    fields(bed, 'length width deck_height rail_height')
    length = number(bed['length'], 'bed.length', 1.75, 2.4)
    width = number(bed['width'], 'bed.width', .84, 1.35)
    deck = number(bed['deck_height'], 'bed.deck_height', 1.55, 2.15)
    rail = number(bed['rail_height'], 'bed.rail_height', .33, .65)
    bounds = {}
    for key, limits in [('desk', (.95, .44, .62)), ('wardrobe', (.35, .4, .85)),
                        ('bookcase', (.52, .15, .33))]:
        part = cfg[key]
        fields(part, 'at size levels' if key=='bookcase' else 'at size')
        for prop in ['at','size']:
            require(isinstance(part[prop], list) and len(part[prop])==3, f'{key}.{prop}: expected three metres')
        a,d,z = [number(v, key+'.at', 0, 3) for v in part['at']]
        l,w,h = [number(v, key+'.size', lo, 3) for v,lo in zip(part['size'], limits)]
        require(a>=.045 and a+l<=length-.045 and d>=.02 and d+w<=width-.06 and z+h<=deck-.085,
                f'{key} does not fit below the bed deck or between the posts')
        if key!='bookcase':
            require(z==0, f'{key} must stand on the floor')
        current = (a,a+l,d,d+w,z,z+h)
        for other, volume in bounds.items():
            require(not overlaps(current,volume), f'{key} overlaps {other}')
        bounds[key] = current
    levels = number(cfg['bookcase']['levels'],'bookcase.levels',1,5,True)
    desk,robe,shelf = (bounds[k] for k in ('desk','wardrobe','bookcase'))
    require(.62<=desk[5]<=.93 and desk[3]>=.49, 'Desk height or front edge outside usable range')
    require(shelf[4]>=desk[5]+.025 and shelf[3]<=desk[3]-.15,
            'Bookcase must clear the desktop and leave space to work')
    require((shelf[5]-shelf[4])/levels>=.20, 'Bookcase compartments too short')
    require(robe[0]>=desk[1] and robe[0]>=shelf[1], 'Wardrobe must follow the desk and bookcase')
    parts = []

    def put(mat, a,b,d,e,p,q, detail=False):
        require(b>a and e>d and q>p, f'Degenerate furniture part {mat}')
        parts.append([mat,int(detail),*[round(v,5) for v in (a,b,d,e,p,q)]])

    # Powder-coated tube frame, ladder and two guard rails.
    for a in (0,length-.043):
        for d in (0,width-.043):
            put('Iron',a,a+.043,d,d+.043,0,deck+rail)
        put('Iron',a,a+.043,.043,width-.043,deck+rail-.04,deck+rail)
    put('Iron',.043,length-.043,0,width,deck-.075,deck)
    put('Oak',.043,length-.043,width,width+.008,deck-.061,deck-.012)
    for a in (.075,.445):
        put('Iron',a,a+.034,width+.01,width+.048,.07,deck+.055)
    for i in range(1,7):
        z=i*deck/7
        put('Iron',.109,.445,width+.01,width+.048,z,z+.034,True)
    for a in (.52,length*.69):
        put('Iron',a,a+.033,width-.038,width,deck,deck+rail)
    for z in (deck+rail-.036,deck+rail*.60):
        put('Iron',.52,length-.043,width-.036,width,z,z+.032)
    # Mattress, folded throw and pillow. Bedding colour varies per occupant.
    put('Linen',.05,length-.05,.04,width-.045,deck,deck+.106)
    put('Duvet',.20,length-.54,.055,width-.06,deck+.106,deck+.161)
    put('Linen',.27,.39,.05,width-.055,deck+.16,deck+.169,True)
    put('Pillow',length-.54,length-.075,.13,width-.13,deck+.09,deck+.24)
    # Paired cabinet doors, recessed plinth, pulls and ventilation slots.
    a,b,d,e,_,h=robe
    m=(a+b)/2
    put('Iron',a+.02,b-.02,d+.02,e-.04,0,.08)
    put('Oak',a,b,d,e-.024,.08,h)
    for x,y in ((a+.006,m-.004),(m+.004,b-.006)):
        put('Maple',x,y,e-.024,e,.089,h-.008)
        for i in range(3):
            put('Trim',x+.032,y-.032,e,e+.004,h-.11-i*.032,h-.10-i*.032,True)
    for x in (m-.048,m+.032):
        put('Iron',x,x+.016,e,e+.027,h*.48,h*.48+.17,True)
    # Desktop, legs, modesty board and tucked chair.
    a,b,d,e,_,h=desk
    put('Maple',a,b,d,e,h-.046,h)
    for x in (a,b-.032):
        put('Oak',x,x+.032,d,e-.02,0,h-.046)
    put('Oak',a+.032,b-.032,d,d+.023,h-.37,h-.046)
    center=(max(.51,a+.04)+b-.04)/2
    require(center-.21>=max(.48,a+.04) and center+.21<=b-.04, 'Chair clearance at ladder too small')
    seat=min(width-.055,e+.215)
    for x in (center-.19,center+.16):
        for y in (seat-.38,seat-.03):
            put('Iron',x,x+.03,y,y+.03,0,.425,True)
        put('Iron',x,x+.03,seat-.03,seat,.47,.83,True)
    put('Duvet',center-.21,center+.21,seat-.41,seat,.425,.47)
    put('Oak',center-.21,center+.21,seat,seat+.027,.62,.86)
    put('Pad',center-.18,center+.18,e-.19,e-.045,h,h+.013,True)
    # Wall-mounted shelves and short runs of books with varied spines.
    a,b,d,e,z,h=shelf
    put('Oak',a,b,d,d+.018,z,h)
    for x in (a,b-.024):
        put('Maple',x,x+.024,d+.018,e,z,h)
    for i in range(levels+1):
        p=z+(h-z-.024)*i/levels
        put('Maple',a+.024,b-.024,d+.018,e,p,p+.024)
        if i==levels:
            continue
        start=a+.045 if i%2==0 else b-.394
        for j,mat in enumerate(('Sage','Linen','ClayBook','Iron','Denim','Linen')):
            x=start+j*.054
            height=min(.26-(j*7+i*3)%5*.018, (h-z-.024)/levels-.037)
            put(mat,x,x+.051,d+.025,e-.01,p+.024,p+.024+height,True)
    put('Strip',a+.07,b-.07,e-.04,e-.012,z-.014,z,True)
    return dict(length=length, width=width+.05, height=deck+rail, parts=parts)


def plan_furniture(cfg, rooms, n, count, half, wall, h, clear, fields, number, require):
    fields(cfg, 'default_layout by_template overrides bed desk wardrobe bookcase layouts')
    unit=module(cfg,fields,number,require)
    require(unit['height']+.30<=clear, 'Bed rails too close to ceiling')
    layouts=cfg['layouts']
    require(isinstance(layouts,dict) and cfg['default_layout'] in layouts, 'Unknown default_layout')
    by_template=cfg['by_template']
    require(isinstance(by_template,dict) and all(v in layouts for v in by_template.values()),
            'Unknown furniture layout for template')
    for name,stations in layouts.items():
        require(isinstance(stations,list) and len(stations) in (2,4), f'{name}: expected 2 or 4 stations')
        for slot in stations:
            fields(slot,'wall from_entry inset')
            require(slot['wall'] in ('left','right'), 'Expected left or right wall')
            number(slot['from_entry'],'from_entry',0,40)
            number(slot['inset'],'inset',0,4)
    overrides={}
    require(isinstance(cfg['overrides'],list), 'Expected furniture overrides')
    for rule in cfg['overrides']:
        fields(rule,'side floors bays layout')
        require(rule['layout'] in layouts and rule['side'] in ('front','back'), 'Invalid furniture assignment')
        floors=list(range(1,n+1)) if rule['floors']=='all' else rule['floors']
        require(isinstance(floors,list) and floors and isinstance(rule['bays'],list) and rule['bays'],
                'Specify floors and bays for furniture')
        for floor in floors:
            for bay in rule['bays']:
                key=(number(floor,'floor',1,n,True),rule['side'],number(bay,'bay',1,count,True))
                require(key not in overrides, f'Duplicate furniture override {key}')
                overrides[key]=rule['layout']
    instances=[]
    start=half+wall
    for r in rooms:
        if r['kind']!='room':
            continue
        key=(r['floor'],r['side'],r['bay'])
        layout=overrides.pop(key,by_template.get(r['template'],cfg['default_layout']))
        slots=layouts[layout]
        s=1 if r['side']=='back' else -1
        x1,x2=r['bounds']
        mid=(x1+x2)/2
        entry_end=r['bath']['face']+.04 if 'bath' in r else start
        near,far=start+min(t['from_entry'] for t in slots),start+max(t['from_entry'] for t in slots)+unit['length']
        require(near-entry_end>=.80, f'{key} {layout}: furniture blocks entry or bathroom')
        require(start+r['depth']-far>=.86, f'{key} {layout}: furniture blocks balcony approach')
        occupied=[]
        for index,slot in enumerate(slots):
            direction=s if slot['wall']=='left' else -s
            u=(x1 if direction==1 else x2)+direction*slot['inset']
            v=start+slot['from_entry']
            tip=u+direction*unit['width']
            require((mid-tip)*direction>=.43, f'{key} {layout}: center aisle narrower than 0.86 m')
            footprint=(*sorted((u,tip)),v,v+unit['length'])
            require(not any(overlaps(footprint,other) for other in occupied),f'{key} {layout}: overlapping beds')
            occupied.append(footprint)
            instances.append([u,s*v,(r['floor']-1)*h,direction,s,(index+r['floor']+r['bay'])%3])
        r['furniture']=dict(layout=layout,people=len(slots),aisle=mid,
                            entry=(near+entry_end)/2,window=(far+start+r['depth'])/2,
                            study=(near+far)/2,footprints=occupied)
    require(not overrides, f'No sleeping room for furniture overrides: {list(overrides)[:3]}')
    return dict(module=unit,instances=instances)
