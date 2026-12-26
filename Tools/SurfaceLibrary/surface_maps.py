"""Build deterministic seamless packed PBR textures for the campus material library."""
from pathlib import Path
import numpy as np
from PIL import Image
from . import FINISHES, SOURCE


def generate(kind, size=1024):
    # R = linear albedo variation, AG = normal XY, B = roughness variation.
    rng=np.random.default_rng(6400+FINISHES.index(kind))
    y,x=np.mgrid[:size,:size].astype('f')/size

    def noise(nx,ny=None):
        ny=ny or nx
        grid=rng.normal(size=(ny,nx)).astype('f')
        u,v=x*nx,y*ny
        i,j=u.astype(int),v.astype(int)
        a,b=u-i,v-j
        a,b=a*a*(3-2*a),b*b*(3-2*b)
        r,s=(i+1)%nx,(j+1)%ny
        return (grid[j,i]*(1-a)+grid[j,r]*a)*(1-b)+(grid[s,i]*(1-a)+grid[s,r]*a)*b

    cloud=noise(5)*.6+noise(12)*.32+noise(32)*.22
    aggregate=noise(96)*.55+noise(250)*.38+noise(420)*.3
    grit=rng.normal(size=x.shape).astype('f')
    value=.67+.04*cloud+.034*aggregate+.025*grit
    bump=.18*aggregate+.07*grit
    rough=.5+.1*cloud+.07*aggregate+.06*grit
    if kind=='Punch':
        # Recesses are baked once. Mipmaps average subpixel holes without masked overdraw.
        radius=np.hypot(x*10%1-.5,y*10%1-.5)
        mask=np.clip((radius-.155)*42,0,1)
        rim=np.exp(-((radius-.20)/.028)**2)
        value=.025+.65*mask+.115*rim+.009*grit+.009*cloud
        bump=mask*1.5+.018*grit
        rough=.45+.32*(1-mask)+.025*grit
    elif kind in ('Brick','Ashlar','Paving','Tile','Facing','Upright'):
        nx,ny,seam={'Brick':(8,24,.011/1.92),'Ashlar':(4,8,.009/2.4),
                    'Facing':(8,24,.006/1.68),'Upright':(24,8,.005/1.68),
                    'Paving':(6,12,.012/3.6),'Tile':(4,4,.003/1.2)}[kind]
        v=y*ny
        row=np.floor(v).astype(int)
        u=x*nx+(.5*(row%2) if kind not in ('Tile','Upright') else 0)
        pieces=rng.normal(size=(ny,nx))[row,np.floor(u).astype(int)%nx]
        d=np.minimum((.5-abs(u%1-.5))/nx,(.5-abs(v%1-.5))/ny)
        if kind=='Brick':
            d+=.00043*aggregate
        mask=np.clip((d-seam*.27)/max(.0014,seam*.49),0,1)
        polish=.28 if kind=='Tile' else 1
        body=.68+polish*(.045*cloud+.045*aggregate+.03*grit)+(.088 if kind=='Brick' else .037)*pieces
        value=body*mask+((.86 if kind=='Brick' else .31)+.035*grit)*(1-mask)
        if kind in ('Facing','Upright'):
            body=.67+.025*cloud+.014*aggregate+.012*grit+.032*pieces
            value=body*mask+(.18+.025*grit)*(1-mask)
        rough=rough*polish+.48*(1-polish)+.05*pieces+.23*(1-mask)
        bump=bump*polish+mask*(1.5+.07*pieces)
    elif kind=='Wood':
        grain=2*np.pi*(x*42+.54*noise(8,2)+.22*noise(18,5))
        fibre=noise(360,8)
        value=.68+.052*np.sin(grain)+.023*np.cos(grain*3)+.045*fibre+.04*noise(26,3)+.016*grit
        rough=.48+.09*fibre+.05*grit
        bump=.11*fibre+.055*np.cos(grain)
    elif kind=='Metal':
        value=.68+.012*cloud+.012*grit
        rough=.50+.055*noise(8,256)+.028*grit
        bump=.03*grit
    else:
        pores=np.maximum(0,aggregate-1.05)
        value-=.12*pores
        bump-=.55*pores
    def slope(axis):
        return .50+.22*(np.roll(bump,1,axis)-np.roll(bump,-1,axis))
    channels=np.stack([value,slope(0),rough,slope(1)],axis=2)
    return np.clip(channels*255+.5,0,255).astype('uint8')


if __name__=='__main__':
    SOURCE.mkdir(parents=True,exist_ok=True)
    for kind in FINISHES:
        path=SOURCE/f'T_AS_{kind}.png'
        # Cache source maps between imports. The same seed recreates missing files.
        if not path.exists() or path.stat().st_mtime < Path(__file__).stat().st_mtime:
            Image.fromarray(generate(kind)).save(path,compress_level=2)
            print(path.name,flush=True)
