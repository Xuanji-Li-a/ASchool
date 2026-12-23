"""Deterministic tiling PBR maps and a Chinese wayfinding atlas (no downloads)."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageFont, ImageDraw
from generate import School, ROOT, DEFAULT
import json

import sys
from campus import DORM, Dorm, read
residence = '--residence' in sys.argv
ART = ROOT / 'Art' / ('Residence' if residence else '')
TEX = ART / 'Surfaces'
SIZE = 1024
Y, X = np.mgrid[:SIZE, :SIZE].astype(np.float32) / SIZE
rng = np.random.default_rng(456)


def noise(n, m=None):
    m = m or n
    grid = rng.normal(size=(m,n)).astype(np.float32)
    border = np.pad(grid, 1, mode="wrap")
    enlarged = Image.fromarray(border).resize((SIZE+2*round(SIZE/n),SIZE+2*round(SIZE/m)), Image.Resampling.BICUBIC)
    x, y = round(SIZE/n),round(SIZE/m)
    return np.asarray(enlarged.crop((x,y,x+SIZE,y+SIZE)))


def save(name, rgb, h, rough):
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(TEX/f"T_{name}.png")
    Image.fromarray(np.uint8(np.clip(rough*255,0,255))).convert("RGB").save(TEX/f"R_{name}.png")
    nx = (np.roll(h,1,1) - np.roll(h,-1,1))*.5
    ny = (np.roll(h,-1,0) - np.roll(h,1,0))*.5
    normal = np.stack([nx,ny,np.ones_like(nx)],axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    Image.fromarray(np.uint8(normal*127.49+127.5)).save(TEX/f"N_{name}.png")


def stone(name, count_x, count_y, color, mortar, gap, stagger, contrast, roughness):
    brick = name == "Brick"
    warp = .82 if brick else .08
    a = (Y + warp*noise(16)/SIZE)*count_y
    b = (X + warp*noise(32)/SIZE)*count_x+(np.floor(a)%2)*stagger
    def variation():
        cells = rng.normal(size=(count_y,count_x))
        return cells[np.floor(a).astype(int)%count_y,np.floor(b).astype(int)%count_x]
    cell = variation()
    dist = np.minimum((.5-abs(a%1-.5))*SIZE/count_y,(.5-abs(b%1-.5))*SIZE/count_x)
    fine = noise(512)*.65+noise(256)*.4
    broad = noise(16)*.5+noise(64)*.4
    edge = np.clip((dist-gap/2+fine*(.65 if brick else .14))/1.7,0,1)
    tint = contrast*(cell*1.45+broad)+fine*4
    rgb = np.array(color)+(tint[:,:,None])
    height = edge*.86+fine*.038+broad*.06
    rough = roughness+.025*fine+.12*(1-edge)+.023*cell
    if brick:
        # Firing variation, slightly chipped edges, fine horizontal drag marks.
        pores = np.maximum(0, noise(512)-1.05)
        drag = noise(32,512)
        rgb += variation()[:,:,None]*[8,2,-3]+(drag*4-pores*24-15*(1-edge))[:,:,None]
        height += edge*(drag*.052+cell*.22-pores*.34+fine*.13)
        rough += .046*broad
    if name == "Terrazzo":
        chips = np.clip((abs(noise(256))-1.05)*2,0,1)
        rgb += (chips*(noise(128)*31-20)+noise(32)*2)[:,:,None]
        rough += noise(16)*.034-chips*.04
        height *= .49
    rgb = rgb*edge[:,:,None]+(mortar+fine[:,:,None]*8)*(1-edge[:,:,None])
    save(name, rgb, height, rough)


def light_atlas(school):
    """UV1 atlas. Give each floor its own ceiling when fixture layouts differ."""
    count = school.f*2 if school.plans else school.f+1
    rows = 2**math.ceil(math.log2(count/2))
    atlas = np.ones((rows*512, 2048), np.float32)
    # One metre of padding separates adjacent islands at lower mip levels.
    sx, sy = 512/(school.a+1), 256/(school.b+1)
    for level in range(count):
        u, v = (level%2)*1024, (level//2)*512
        tile = atlas[v:v+512,u:u+1024]
        ceiling = level >= school.f
        if ceiling:
            tile.fill(.13)
        base = (level%school.f)*school.h
        def stamp(x,y,w,d,blur,power):
            px,py = 512+x*sx,256-y*sy
            rx,ry = (w/2+blur*3)*sx,(d/2+blur*3)*sy
            i,j = max(0,int(px-rx)),max(0,int(py-ry))
            area = tile[j:int(py+ry)+1,i:int(px+rx)+1]
            dx = np.maximum(0,abs((np.arange(area.shape[1])+i+.5-px)/sx)-w/2)
            dy = np.maximum(0,abs((np.arange(area.shape[0])+j+.5-py)/sy)-d/2)
            weight = power*np.exp(-(dx**2+dy[:,None]**2)/(2*blur**2))
            if power > 0:
                area += weight
            else:
                area *= 1+weight
        for x,y,z,w,d,h,color,kind,material,_ in school.items:
            if abs(x)>school.a or abs(y)>school.b or not base < z < base+school.h:
                continue
            if ceiling and material==7:
                stamp(x,y,w,d,.21,.42)
                stamp(x,y,w,d,.78,.18)
            elif h > 2.3 and kind == 1:
                stamp(x,y,w,d,.24,-.42)
            elif not ceiling:
                if color in ('daa769','c99052') and kind==1:
                    stamp(x,y,w*.62,d*.56,.22,-.32)
                if abs(z-h/2-base)<.005 and w<2 and d<2 and kind!=2:
                    stamp(x,y,w,d,.065,-.44)
    Image.fromarray(np.uint8(np.clip(atlas*255,0,255))).convert('RGB').save(TEX/'R_Contact.png')


def main():
    TEX.mkdir(parents=True,exist_ok=True)
    school = Dorm(read(DORM)).build() if residence else School(json.loads(DEFAULT.read_text(encoding='utf-8-sig'))).build()
    light_atlas(school)
    stone("Brick",10,32,[156,84,60],[172,159,142],3,.5,9,.76)
    stone("Pavers",4,8,[174,170,159],[103,100,91],2,.5,4,.72)
    stone("Terrazzo",4,4,[192,193,183],[125,123,110],1,0,2,.41)
    stone("Ceiling",4,4,[218,218,209],[158,160,153],2,0,1,.79)
    g = noise(8,256)
    waves = np.sin((Y*68+.37*noise(4,16)+.05*g)*math.tau)
    grain = waves*3+noise(4,128)*9+g*6+noise(32,512)*4+noise(8,32)*4
    grain = grain*.76 + 2.8*noise(32,256)
    save("Oak", [176,124,77]+grain[:,:,None],grain*.005,.44+grain*.002+noise(16)*.026)
    fine = noise(512)
    skim = noise(8)*2.8+noise(32)*1.8+noise(128)*2
    save("Plaster",[218,216,205]+(skim+fine*4)[:,:,None],fine*.083+skim*.021,.78+fine*.034+skim*.007)
    sand = noise(64)*4+noise(512)*6+noise(8)*5
    pores = np.maximum(0,noise(256)-1.5)
    save("Stone",[191,185,171]+(sand-42*pores)[:,:,None],sand*.012-pores*.4,.67+sand*.005)
    turf=noise(8)*7+noise(64)*6+noise(256)*12+noise(512)*11
    save("Grass",[93,118,55]+turf[:,:,None],turf*.012,.84+fine*.03)
    labels = sorted({b[-1] for b in school.items
                     if b[7] in (5,6)})
    columns, rows = 4, max(1,math.ceil(len(labels)/4))
    atlas = Image.new("RGB",(columns*512,rows*128),"#15383e")
    draw = ImageDraw.Draw(atlas)
    for i, name in enumerate(labels):
        x, y = (i%columns)*512,(i//columns)*128
        draw.rounded_rectangle((x+8,y+6,x+503,y+121),8,outline='#cca764',width=3)
        size = min(93,int(438/len(name)))
        font = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)
        draw.text((x+256,y+60),name,fill='#fff2d6',anchor="mm",font=font)
    atlas.save(TEX/'T_Signs.png')
    # Classroom chalk layer. Font rasterisation stays in the build step.
    board=Image.new("RGB",(2048,576),"#1c3c34")
    chalk=ImageDraw.Draw(board)
    def write(x,y,text,size,tint="#d3d9c5"):
        chalk.text((x,y),text,font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",size),fill=tint)
    write(85,60,"第 3 讲    抛体运动",43,"#e1d89b")
    write(90,168,"x(t) = v₀ t cos θ",42)
    write(90,264,"y(t) = v₀ t sin θ − ½ gt²",42)
    write(90,404,"忽略空气阻力",32,"#afc9bb")
    chalk.line([(770,61),(770,449),(1287,449)],fill="#d7dbd2",width=3)
    chalk.line([(761,80),(770,59),(779,80)],fill="#d7dbd2",width=3)
    chalk.line([(1265,440),(1287,449),(1265,458)],fill="#d7dbd2",width=3)
    chalk.line([(770+i,449-.0056*i*(440-i)) for i in range(441)],fill="#e9d898",width=5)
    for y in range(178,440,18):
        chalk.line([(990,y),(990,y+8)],fill="#a8bfb4",width=3)
    write(730,35,"y",34)
    write(1285,438,"x",34)
    write(1008,132,"H",30)
    write(1450,99,"讨论",39,"#e1d89b")
    write(1450,196,"初速度相同时，",36)
    write(1450,270,"怎样改变发射角度",36)
    write(1450,344,"才能使射程最远？",36)
    data = np.asarray(board).astype(float)
    data += rng.normal(0,3.6,(576,2048,1))
    Image.fromarray(np.clip(data,0,255).astype('uint8')).save(TEX/'T_Chalk.png')
    (ART/'labels.json').write_text(json.dumps(dict(names=labels,cols=columns,rows=rows),ensure_ascii=False),encoding='utf-8')
    if residence:
        stone('Quay',4,9,[145,140,125],np.array([65,69,62]),4,.5,8,.78)
        # Low-amplitude, seamless bands in the tangent direction of flow.
        ripple=noise(32,8)*.72+noise(64,16)*.48+noise(128,32)*.22+noise(128,128)*.12
        save('River',np.array([45,95,96])+ripple[:,:,None]*4,ripple,np.full_like(ripple,.15))
        # Weathered stones and damp sediment, tiled and generated locally.
        for key,base,gloss in [('Gravel',[124,116,97],.79),('WetRock',[76,78,65],.51),('Shale',[102,101,94],.68)]:
            grain=noise(512)*.55+noise(256)*.45
            broad=noise(8)*.56+noise(16)*.42+noise(32)*.36
            chips=noise(64)*.7+noise(128)*.32+grain*.13
            cracks=np.exp(-abs(chips)*8)
            height=broad*.5+chips*.57+grain*.17-cracks*.54
            value=grain*13+broad*18+chips*14-cracks*34
            moss=np.maximum(0,noise(8)+grain*.2-.25)
            rgb=base+value[:,:,None]+moss[:,:,None]*[-9,3,-16]
            save(key,rgb,height,gloss+grain*.06+broad*.04)
        grain=noise(512)*.76+noise(256)*.42
        aggregate=noise(128)*.4+noise(32)*.28+noise(8)*.56
        pores=np.maximum(0,-grain-.84)
        asphalt=np.array([76,78,79])+(grain*14+aggregate*8-pores*14)[:,:,None]
        save('Asphalt',asphalt,grain*.17+aggregate*.12-pores*.38,.84+grain*.057)
    print(f"{len(labels)} labels, PBR sets and contact atlas ready")


if __name__ == '__main__':
    main()
