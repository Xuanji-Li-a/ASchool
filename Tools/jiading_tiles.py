"""Build local 500px reference tiles and fit the optional campus guide in world metres."""
from pathlib import Path
from PIL import Image
import numpy as np
import json
import secrets
import shutil
import argparse

root=Path(__file__).resolve().parents[1]
work=root/'Build/JiadingMap'
dest=root/'Saved/Jiading'
dest.mkdir(exist_ok=True,parents=True)
read=lambda f: json.loads(f.read_text(encoding='utf8'))
sites=read(work/'sites.json')

def fit():
    anchors=read(root/'Data/Jiading/controls.json')
    pairs=[]
    for name,(x,y) in anchors.items():
        site=next((s for s in sites if s['name']==name),None)
        if not site:
            matches=[s for s in sites if s['name'].startswith(name)]
            if len(matches)==1:site=matches[0]
        if site:
            pairs.append((site['name'],x/3744,y/2716,*site['center'][:2]))
    # Deliberately reserve dispersed checkpoints. Do not use them in the fit.
    tests={'图书馆','济事楼','嘉定同济体育中心','天骄公寓','友园7号','朋园2号','开物馆'}
    test=np.array([any(k in a[0] for k in tests) for a in pairs],dtype=bool)
    if test.sum()<3 or (~test).sum()<6:return None
    uv=np.array([[u,v,1] for n,u,v,x,y in pairs])
    xy=np.array([[x,y] for n,u,v,x,y in pairs])
    use=~test
    for _ in range(8):
        if use.sum()<6 or np.linalg.matrix_rank(uv[use])<3:return None
        mat=np.linalg.lstsq(uv[use],xy[use],rcond=None)[0]
        residual=np.linalg.norm(uv@mat-xy,axis=1)
        if np.array_equal(use,(residual<23)&~test):break
        use=(residual<23)&~test
    else:return None
    return dict(matrix=mat.T.tolist(),used=int(use.sum()),checkpoints=int(test.sum()),
                median=round(float(np.median(residual[test])),1),maximum=round(float(max(residual[test])),1),
                errors=[dict(name=p[0],role='check' if t else 'fit' if u else 'excluded',error=round(float(r),1))
                        for p,u,t,r in zip(pairs,use,test,residual)])

def pyramid(name,pic):
    folder=dest/name
    folder.mkdir(exist_ok=True)
    sizes=[]
    for level in range(4,-1,-1):
        if level<4:pic=pic.resize((pic.width//2,pic.height//2),Image.Resampling.BOX)
        for y in range(0,pic.height,500):
            for x in range(0,pic.width,500):
                tile=pic.crop((x,y,min(pic.width,x+500),min(pic.height,y+500)))
                tile.save(folder/f'{level}-{x//500}-{y//500}.png',compress_level=2)
        if level==1:pic.save(work/(name+'.png'))
        sizes.append(list(pic.size))
    print(name,sizes,flush=True)

def build():
    raw=work/'ortho.rgba'
    if raw.stat().st_size!=8000*9600*5:raise RuntimeError('invalid projection')
    rgb=np.memmap(raw,mode='r',dtype='u1',shape=(9600,8000,4))
    mask=np.memmap(raw,mode='r',dtype='u1',offset=9600*8000*4,shape=(9600,8000))
    pyramid('plan',Image.fromarray(rgb[:,:,:3].copy()))
    for bit,(name,color) in enumerate([('roof','#486b83'),('road','#879389'),('water','#489eb6'),('green','#75a355')]):
        im=Image.new('RGB',(8000,9600),'#f4f6f1')
        alpha=Image.fromarray(((mask>>bit)&1)*255)
        im.paste(color,(0,0,8000,9600),alpha)
        pyramid(name,im)
        del im,alpha

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--align',action='store_true')
    parser.add_argument('--guide',type=Path)
    opt=parser.parse_args()
    if not opt.align:build()
    if opt.guide:
        with Image.open(opt.guide) as ref:
            if ref.format!='JPEG' or abs(ref.width/ref.height-3744/2716)>.003:
                parser.error('expected the uncropped Jiading campus JPEG')
            ref.verify()
        if opt.guide.resolve()!=(dest/'official.jpg').resolve():
            shutil.copyfile(opt.guide,dest/'official.jpg')
    alignment=fit()
    print('guide', {k:v for k,v in alignment.items() if k!='errors'} if alignment else 'alignment unavailable')
    data=dict(size=[2000,2400],origin=[0,0],tile=500,levels=5,sites=sites,
              version=secrets.token_hex(6),official=alignment)
    tmp=dest/'manifest.tmp'
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(dest/'manifest.json')
