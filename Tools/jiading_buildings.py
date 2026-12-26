"""Convert named Blender meshes to editable survey massing. Run outside Blender."""
from pathlib import Path
import json
import argparse
import numpy as np
import cv2
if __package__:
    from . import massing
else:
    import massing

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'Build/JiadingMap'
OUTPUT=ROOT/'Saved/Jiading/buildings.json'
PPM=10
# Confirmed campus corrections. Roof openings do not always extend down to the ground.
SOLID_FOOTPRINTS={'同济大学嘉定校区图书馆'}

def project(xyz,tri):
    lo=xyz.min(0).astype(float)
    hi=xyz.max(0).astype(float)
    origin=np.floor(lo[:2])-2
    wh=np.ceil((hi[:2]-origin+2)*PPM).astype(int)
    if min(wh)<1 or max(wh)>6000:
        raise ValueError('building exceeds raster budget')
    mask=np.zeros(tuple(wh[::-1]),np.uint8)
    xy=np.rint((xyz[:,:2]-origin)*PPM).astype(np.int32)
    # Upper walls also project to lines. Include them for buildings with missing roofs.
    elevated=xyz[tri,2].max(1)>lo[2]+min(2.5,(hi[2]-lo[2])*.42)
    faces=xy[tri[elevated]]
    for face in faces:
        cv2.fillConvexPoly(mask,face,255)
    kernel=lambda n:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(n,n))
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,kernel(13))
    outer=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    gross=sum(cv2.contourArea(c) for c in outer)
    ratio=cv2.countNonZero(mask)/max(1,gross)
    if ratio<.55:
        for c in outer:cv2.drawContours(mask,[c],-1,255,-1)
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,kernel(7))
    return mask,origin,lo,hi,ratio

def meshes():
    records=json.loads((WORK/'building_meshes.json').read_text(encoding='utf8'))
    for name,key in records.items():
        with np.load(WORK/(key+'.npz')) as mesh:
            yield name,project(mesh['xyz'],mesh['tri'])


def category(name):
    if name.startswith(('春归路','嘉实生活广场')):return 'outside'
    if name.startswith(('仰望星空','承前门','启后门')):return 'structure'
    if any(w in name for w in ('配楼','附楼','服务亭','西院','东亭','北亭','后勤','西翼')):return 'support'
    return 'building'


def convert(name,projection):
    mask,origin,lo,hi,ratio=projection
    cs,tree=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if not cs:raise ValueError(name+' has no footprint')
    outer=max(range(len(cs)),key=lambda i:cv2.contourArea(cs[i]))
    indices=[outer]
    for i,h in enumerate(tree[0]):
        if i==outer or cv2.contourArea(cs[i])<7*PPM**2:continue
        if h[3]==outer:indices.append(i)
        elif h[3]<0:raise ValueError(name+' contains disconnected buildings')
    if name in SOLID_FOOTPRINTS:indices=[outer]
    center=((lo+hi)/2)[:2].round(3)
    item=dict(source=name,name=name,kind=category(name),method='walls' if ratio<.55 else 'surface',
              position=[*center.tolist(),round(float(lo[2]),3)],height=round(float(hi[2]-lo[2]),3),
              rotation=0,reviewed=False)
    # Small rectangular annexes have rounded pixel corners after morphology.
    # Fit the four wall lines only if the resulting rectangle really matches the mask.
    if len(indices)==1 and cv2.contourArea(cs[outer])<150*PPM**2:
        pivot,(w,h),angle=cv2.minAreaRect(cs[outer])
        best=.94
        for delta in (0,1,2):
            rect=cv2.boxPoints((pivot,(w-delta,h-delta),angle))
            box=np.zeros_like(mask)
            cv2.fillConvexPoly(box,np.rint(rect).astype(np.int32),255)
            score=cv2.countNonZero(mask&box)/cv2.countNonZero(mask|box)
            if score>best:
                item['rings']=[(rect/PPM+origin-center).round(3).tolist()]
                best=score
        if 'rings' in item:
            massing.validate([item])
            return item
    # Simplify the original contour repeatedly instead of compounding rounding errors.
    # A 45 cm simplification would cut deep into small pavilions.
    small=(.16,.22,.3,.38) if cv2.contourArea(cs[outer])<150*PPM**2 else ()
    for tolerance in small+(.45,.6,.8,1.,1.25,1.5,2.,2.5):
        rings=[]
        for i in indices:
            points=cv2.approxPolyDP(cs[i],PPM*tolerance,True).reshape(-1,2)
            rings.append((points/PPM+origin-center).round(3).tolist())
        item['rings']=rings
        try:
            massing.validate([item])
            return item
        except ValueError as err:reason=err
    raise reason


def build():
    objects=[]
    for name,projection in meshes():
        m=convert(name,projection)
        mask,origin=projection[:2]
        if name in SOLID_FOOTPRINTS:
            exterior=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            cv2.drawContours(mask,exterior,-1,255,-1)
        approx=np.zeros_like(mask)
        rings=[np.rint((np.array(r)+m['position'][:2]-origin)*PPM).astype(np.int32) for r in m['rings']]
        cv2.fillPoly(approx,rings,255)
        score=cv2.countNonZero(mask&approx)/max(1,cv2.countNonZero(mask|approx))
        if score<.90:print('Check simplification:',name,round(score,3))
        objects.append(m)
    if not objects:raise ValueError('No objects found')
    massing.validate(objects)
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    temp=OUTPUT.with_suffix('.tmp')
    temp.write_text(json.dumps(objects,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    temp.replace(OUTPUT)
    print(len(objects),'objects,',sum(len(r) for m in objects for r in m['rings']),'vertices,',
          sum(len(m['rings'])-1 for m in objects),'courtyards')
    return objects


def install(editor,items):
    request=editor.project()
    if 'masses' in request['data']:return False
    request['data']['masses']=items
    editor.operate('save',request)
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--install',action='store_true',help='populate a survey that has never imported buildings')
    opt=parser.parse_args()
    items=build()
    if opt.install:
        from editor import Editor,JIADING
        editor=Editor(JIADING,survey=True)
        if install(editor,items):
            print('Initialized survey')
        else:
            print('Survey preserved. Reload in editor to compare with new source.')
