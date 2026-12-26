"""Dorm facade kit. Lengths use local building metres. No UE dependency."""
import math
import re

from ..SurfaceLibrary import FINISHES
SLOTS = {'Shell','Masonry','Fascia','Base','Cladding','Stone','Rail','Metal','Tile','Floor','Oak','Maple'}


def validate(f, clear, balcony, op, slab, parapet, fields, number, require):
    fields(f, 'plinth_height pier_width accent_every band_height crown_height canopy_depth '
           'canopy_height window_trim sill_projection rail_base rail_spacing downpipe_every '
           'pipe_diameter ac_size sign surfaces'+(' courtyard' if 'courtyard' in f else ''))
    if 'courtyard' in f:
        c=f['courtyard']
        fields(c,'return_width light_width light_sill light_height vent_height screen_width eaves')
        for key,lo,hi in [('return_width',.92,1.65),('light_width',.35,c['return_width']-.24),
                          ('light_sill',.88,1.28),('light_height',.9,clear-c['light_sill']-.08),
                          ('vent_height',.3,c['light_sill']-.26),('screen_width',.36,1.25),
                          ('eaves',.25,1.4)]:
            number(c[key],key,lo,hi)
    for key,lo,hi in [('plinth_height',.18,.95), ('pier_width',.2,.52),
                      ('band_height',slab,.48), ('crown_height',.06,parapet),
                      ('canopy_depth',.5,4), ('canopy_height',.22,min(.65,clear+slab-op['door_height']-.1)),
                      ('window_trim',.025,min(.085,clear-op['window_sill']-op['window_height'])),
                      ('sill_projection',.05,.2), ('rail_base',.2,.75),
                      ('rail_spacing',.09,.26), ('pipe_diameter',.06,f['pier_width']-.04)]:
        number(f[key],key,lo,hi)
    for key in ['downpipe_every','accent_every']:
        number(f[key],key,0,40,True)
    require(isinstance(f['sign'],str) and re.fullmatch('[A-Z0-9 -]{1,10}',f['sign']), 'Expected short ASCII sign')
    if f['ac_size'] is not None:
        require(isinstance(f['ac_size'],list) and len(f['ac_size'])==3,'ac_size needs three dimensions')
        for v,lo,hi in zip(f['ac_size'],(.5,.2,.32),(balcony-.2,.5,clear-2.16)):
            number(v,'ac_size',lo,hi)
    slots=SLOTS | ({'Frame','Screen'} if 'courtyard' in f else set())
    require(isinstance(f['surfaces'],dict) and set(f['surfaces'])==slots,'Unexpected facade surface slots')
    for slot,spec in f['surfaces'].items():
        fields(spec,'finish color repeat roughness metallic relief')
        require(spec['finish'] in FINISHES,f'{slot}: unknown finish')
        require(isinstance(spec['color'],str) and re.fullmatch('[a-fA-F0-9]{6}',spec['color']),f'{slot}: expected hex color')
        for key,lo,hi in [('repeat',.2,12),('roughness',.04,1),('metallic',0,1),('relief',0,1.5)]:
            number(spec[key],slot+'.'+key,lo,hi)


def courtyard_bay(f,piece,x1,x2,edge,z,top,rail,bay,require):
    """Measure from the closed end of each bay towards its shared open balcony."""
    c=f['courtyard']
    width=x2-x1
    end=c['return_width']
    require(width-end>=c['screen_width']+.38,'Narrow balcony for courtyard return and screen')
    def put(mat,a,b,p,q,lo,hi):
        l,r=(x2-b,x2-a) if bay%2 else (x1+a,x1+b)
        piece(mat,l,r,edge+p,edge+q,z+lo,z+hi)
    # Full-height horizontal facing tiles with recessed window and low vent.
    low=c['light_sill']
    high=low+c['light_height']
    a=(end-c['light_width'])/2
    b=end-a
    vent=low-.15-c['vent_height']
    for l,r in ((0,a),(b,end)):
        put('Masonry',l,r,-.12,.095,0,top-z)
    for bottom,cap in ((0,vent),(low-.15,low),(high,top-z)):
        put('Masonry',a,b,-.12,.095,bottom,cap)
    # Recessed, opaque grille. A filtered material draws all seven blades
    # on the front face, eliminating the thin silhouettes and their cull pop.
    put('Vent',a,b,-.07,.061,vent,low-.15)
    for x in (a,b-.042):
        put('Frame',x,x+.042,-.064,-.005,low,high)
    split=high-.31
    for level in (low,split,high-.042):
        put('Frame',a+.042,b-.042,-.064,-.005,level,level+.042)
    for bottom,cap in ((low+.042,split),(split+.042,high-.042)):
        put('Frost',a+.042,b-.042,-.052,-.037,bottom,cap)
    put('Cladding',a-.014,b+.014,.001,.128,low-.043,low)
    # Opaque guards double as the collision surface. The middle pair of sheets
    # meets at the thin divider between adjacent sleeping rooms.
    start=width-c['screen_width']
    put('Rail',end,start,-.12,.013,0,rail-z)
    put('Rail',start,width,-.12,.013,0,f['rail_base'])
    put('Screen',start,width,-.052,-.012,f['rail_base'],rail-z)
    put('Cladding',start-.016,start+.016,.013,.031,f['rail_base'],rail-z)
    put('Cladding',end,width,-.12,.019,rail-z,rail-z+.022)
    put('Masonry',end,width,-.11,.018,top-z-.155,top-z)


def balcony_parts(f,piece,x1,x2,face,edge,z,top,w,win,sill,head,rail,bay,require):
    trim=f['window_trim']
    piece('Fascia',w-trim,w+win+trim,face,face+.052,head,head+trim)
    for x in (w-trim,w+win):
        piece('Fascia',x,x+trim,face,face+.045,sill,head)
    if 'courtyard' in f:
        courtyard_bay(f,piece,x1,x2,edge,z,top,rail,bay,require)
        piece('Soffit',x1,x2,face,edge-.12,top-.018,top)
        # Drying rail on the open half, clear of the outdoor unit.
        l,r=x1+.51,x2-.51
        p=(face+edge)/2
        piece('Hanger',l,r,p,p+.023,top-.24,top-.216)
        for u in (l+.09,r-.11):
            piece('Hanger',u,u+.02,p,p+.023,top-.216,top-.018)
    else:
        base=z+f['rail_base']
        count=math.ceil((x2-x1)/f['rail_spacing'])
        for i in range(1,count):
            x=x1+(x2-x1)*i/count
            if abs(x-(x1+x2)/2)>.045:
                piece('Baluster',x-.009,x+.009,edge-.046,edge-.024,base,rail-.055)
        piece('Fascia',x1,x2,edge-.12,edge+.023,base-.052,base)
    if f['ac_size']:
        length,depth,height=f['ac_size']
        p=face+(edge-face-length)/2
        mirror='courtyard' in f and bay%2
        x=x1+.045 if mirror else x2-depth-.045
        front=x+depth if mirror else x
        def panel(mat,a,b,l,r,lo,hi):
            u,v=(front+a,front+b) if mirror else (front-b,front-a)
            piece(mat,u,v,l,r,lo,hi)
        bottom=top-height-.115
        piece('Unit',x,x+depth,p,p+length,bottom,top-.115)
        if 'courtyard' in f:
            diameter=min(length*.76,height-.064)
            y=p+length*.43
            t=bottom+height*.5
            panel('Fan',0,.016,y-diameter/2,y+diameter/2,t-diameter/2,t+diameter/2)
        else:
            panel('Vent',0,.014,p+.06,p+length*.79,bottom+.052,top-.167)
            for i in range(1,7):
                t=bottom+.052+(height-.104)*i/7
                panel('Louvre',.014,.029,p+.06,p+length*.79,t,t+.012)
        for t in (p+.086,p+length-.13):
            panel('Bracket',-depth-.045,.02,t,t+.044,bottom-.035,bottom)


def portal(piece, left, right, a, b, inner, face, top, dh, require):
    """Glazed side lights, kick plates and an open passage of the configured width."""
    require(a-left>=.40 and right-b>=.40, 'Entrance needs 0.40 m for each canopy post')
    centre=(inner+face)/2
    for l,r in ((left,a),(b,right)):
        piece('Base',l,r,inner,face,0,.25)
        piece('Glass',l+.067,r-.067,centre-.009,centre+.009,.25,dh)
        for x in (l,r-.067):
            piece('Cladding',x,x+.067,inner,face,.25,dh)
        if r-l>1.2:
            x=(l+r)/2
            piece('Cladding',x-.024,x+.024,centre-.055,centre+.055,.25,dh)
        piece('Cladding',l+.067,r-.067,centre-.047,centre+.047,1.02,1.065)
    piece('Cladding',left,right,inner,face,dh,dh+.054)
    if top-dh>.3:
        piece('Glass',left,right,centre-.009,centre+.009,dh+.054,top-.08)
        for x in (left+.036,a-.035,(a+b)/2,b+.035,right-.036):
            piece('Cladding',x-.032,x+.032,centre-.066,centre+.066,dh+.054,top-.08)
        piece('Cladding',left,right,inner,face,top-.08,top)
    else:
        piece('Cladding',left,right,inner,face,dh+.054,top)
    for x in (left+.23,right-.29):
        piece('Strip',x,x+.06,inner-1.7,inner-.12,top-.02,top)


def exterior(f, box, signs, rooms, xs, length, edge, floors, h, height, wall):
    half=length/2
    roof=floors*h
    crown=f['crown_height']
    court=f.get('courtyard')
    eaves=court['eaves'] if court else .121
    lobby=next(r for r in rooms if r['kind']=='lobby')
    a,b=lobby['bounds']
    mid=lobby['door']
    # A split plinth, generous entry portal, canopy with recessed soffit and light bars.
    depth=f['canopy_depth']
    bottom=h-f['canopy_height']
    for u in (a,b-.35):
        box('Base',u,u+.35,-edge-.3,-edge+.19,0,bottom)
        box('Cladding',u+.04,u+.31,-edge-.335,-edge-.30,.12,bottom)
    box('Cladding',a-.18,b+.18,-edge-depth,-edge,bottom,h)
    box('Fascia',a-.2,b+.2,-edge-depth-.025,-edge,h,h+.054)
    box('Shell' if court else 'Oak',a+.39,b-.39,-edge-depth+.085,-edge-.04,bottom-.043,bottom)
    for t in (a+.65,b-.69):
        box('Strip',t,t+.04,-edge-depth+.12,-edge-.1,bottom-.052,bottom-.043)
    signs.append([mid,-edge-depth-.012,(bottom+h)/2,f['canopy_height']*.69,f['sign']])
    for side in (-1,1):
        def face(mat,u1,u2,d1,d2,z1,z2):
            v1,v2=sorted((side*(edge+d1),side*(edge+d2)))
            box(mat,u1,u2,v1,v2,z1,z2)
        for k in range(1,floors+1):
            spans=[(-half,a-.18),(b+.18,half)] if side==-1 and k==1 else [(-half,half)]
            for left,right in spans:
                face('Fascia',left,right,0,.062,k*h-f['band_height'],k*h)
                if not court:
                    face('Cladding',left,right,.062,.068,k*h-f['band_height'],k*h-f['band_height']+.033)
        if not court:
            for left,right in ([(-half,a),(b,half)] if side==-1 else [(-half,half)]):
                face('Base',left,right,0,.035,0,min(f['plinth_height'],f['rail_base']))
        face('Shell' if court else 'Cladding',-half-.088,half+.088,0,eaves-.016,height-crown,height)
        face('Fascia',-half-.107,half+.107,-.29,eaves,height,height+.045)
        if court and height-crown>roof+.001:
            face('Masonry',-half,half,0,.095,roof,height-crown)
        for i,x in enumerate(xs):
            is_entry=side==-1 and a-wall < x < b+wall
            start=h+.054 if is_entry else 0
            accent=(i in (0,len(xs)-1) or is_entry or
                    (f['accent_every'] and i%f['accent_every']==0))
            if court:
                accent=i%2
            width=wall if court else f['pier_width'] if accent else wall+.024
            front=(.095 if accent else .077) if court else .172 if accent else .085
            # A merged room has no partition at its internal bay axes.
            holes={r['floor'] for r in rooms if r['side']==('front' if side<0 else 'back')
                   and r['bay']<=i<r['bay']+r['span']-1}
            for k in range(floors):
                if k+1 not in holes and not (is_entry and k==0):
                    face('Masonry' if accent else 'Shell' if court else 'Fascia',x-width/2,x+width/2,.069,front,
                         max(k*h,start), (k+1)*h)
                    face('Masonry' if accent else 'Fascia',x-wall/2,x+wall/2,0,.069,
                         max(k*h,start),(k+1)*h-f['band_height'])
            if not court and accent and floors not in holes and height-crown>roof+.001:
                face('Masonry',x-width/2,x+width/2,0,front,roof,height-crown)
            if not is_entry and not holes and f['downpipe_every'] and (i-int(bool(court)))%f['downpipe_every']==0:
                d=f['pipe_diameter']
                t=front+.045
                face('Pipe',x-d/2,x+d/2,t,t+d,.09,height-.06)
                for k in range(floors):
                    face('Bracket',x-d*.59,x+d*.59,front,t+d+.009,k*h+.58,k*h+.628)
    for side in (-1,1):
        def end(mat,p,q,d1,d2,z1,z2):
            x,y=sorted((side*(half+d1),side*(half+d2)))
            box(mat,x,y,p,q,z1,z2)
        end('Base',-edge,edge,0,.065,0,f['plinth_height'])
        end('Shell' if court else 'Cladding',-edge,edge,0,.088,height-crown,height)
        end('Fascia',-edge+.29,edge-.29,-.29,.107,height,height+.045)
        if court:
            end('Masonry',-edge,edge,0,.06,f['plinth_height'],height-crown)
            continue
        for p,q in ((-edge,-edge+1.35),(-2.1,2.1),(edge-1.35,edge)):
            end('Masonry',p,q,0,.078,f['plinth_height'],height-crown)
        for k in range(1,floors+1):
            end('Fascia',-edge,edge,.079,.104,k*h-f['band_height'],k*h)
        for p in (-2.18,2.1):
            end('Fascia',p,p+.08,0,.118,f['plinth_height'],height-crown)
