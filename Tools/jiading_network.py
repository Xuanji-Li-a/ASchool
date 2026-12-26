"""Convert evaluated ground meshes to editable survey centerlines and water rings."""
from collections import Counter
from pathlib import Path
import json
import argparse
import cv2
import numpy as np
if __package__:
    from . import network as schema
else:
    import network as schema

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'Build/JiadingSurface'
DEST=ROOT/'Saved/Jiading/network.json'
SCALE=4
ORIGIN=np.array([-1000.,-1200.])
KINDS={'车行':'drive','人行':'walk','步径':'trail'}
LABEL={'drive':'车行道','walk':'人行道','trail':'步径','bridge':'桥面'}

def xy(points):
    return (np.asarray(points,dtype=float)/SCALE+ORIGIN).round(2).tolist()


def thin(mask):
    """Zhang-Suen thinning. Only reconsider neighbours of removed pixels."""
    values=np.arange(256)
    n=[(values>>i)&1 for i in range(8)]
    neighbors=sum(n)
    runs=sum((1-a)*b for a,b in zip(n,n[1:]+n[:1]))
    allowed=(neighbors>=2)&(neighbors<=6)&(runs==1)
    p,q,r,s=n[::2]
    tables=[allowed & (p*q*r==0)&(q*r*s==0),allowed & (p*q*s==0)&(p*r*s==0)]
    binary=np.pad(mask,1).astype('u1')
    w=binary.shape[1]
    offsets=(-w,1-w,1,w+1,w,w-1,-1,-1-w)
    pixels=binary.ravel()
    border=np.flatnonzero(binary-cv2.erode(binary,np.ones((3,3),'u1')))
    # A pixel surviving one pass may still be eligible in the other pass.
    todo=[border,border]
    while len(todo[0]) or len(todo[1]):
        for j in (0,1):
            a=todo[j]
            if not len(a):continue
            code=np.zeros(len(a),'u1')
            for i,d in enumerate(offsets):
                code |= pixels[a+d]<<i
            deleted=a[tables[j][code]]
            todo[j]=np.empty(0,dtype=np.intp)
            if not len(deleted):continue
            pixels[deleted]=0
            near=np.concatenate([deleted+d for d in offsets])
            near=np.unique(near[pixels[near]!=0])
            todo[j]=near
            todo[1-j]=np.union1d(todo[1-j],near)
    return binary[1:-1,1:-1]


def chains(skeleton):
    """Trace maximal chains. Merge adjacent branch pixels into a single junction."""
    stride=skeleton.shape[1]
    occupied=set(map(int,np.flatnonzero(skeleton)))
    def adj(v):
        for d in (-1,1,-stride,stride):
            if v+d in occupied:yield v+d
        for dx in (-1,1):
            for dy in (-stride,stride):
                if v+dx+dy in occupied and v+dx not in occupied and v+dy not in occupied:
                    yield v+dx+dy
    graph={v:list(adj(v)) for v in occupied}
    branches={v for v in graph if len(graph[v])>2}
    anchor={}
    for start in sorted(branches):
        if start in anchor:continue
        group={start}
        stack=[start]
        while stack:
            for v in graph[stack.pop()]:
                if v in branches and v not in group:
                    group.add(v);stack.append(v)
        center=min(group,key=lambda v:(sum(abs(v%stride-k%stride)+abs(v//stride-k//stride) for k in group),v))
        anchor.update(dict.fromkeys(group,center))
    visited=set()
    for v in sorted(graph,key=lambda u:(len(graph[u])==2,u)):
        for u in graph[v]:
            if (v,u) in visited or (v in branches and u in branches):continue
            line=[anchor.get(v,v)]
            prev,cur=v,u
            while True:
                visited.add((prev,cur));visited.add((cur,prev))
                line.append(anchor.get(cur,cur))
                if cur==v or len(graph[cur])!=2:break
                a,b=graph[cur]
                prev,cur=cur,b if a==prev else a
            ends=[len(graph[k])==1 for k in (v,cur)]
            yield np.array([(i%stride,i//stride) for i in line],np.int32),ends


def roads(mask,kind):
    # Crop before computing the distance field. Keep border cells outside the network.
    x,y,w,h=cv2.boundingRect(mask)
    if not w:return
    img=mask[y:y+h,x:x+w]
    dist=cv2.distanceTransform(img,cv2.DIST_L2,5)
    center=thin(img)
    for line,ends in chains(center):
        length=cv2.arcLength(line,False)/SCALE
        if length<1.5:continue
        widths=(2*dist[line[:,1],line[:,0]]-1)/SCALE
        width=round(float(np.percentile(widths,40)),1)
        if width<.65 or (any(ends) and length<max(3.,width*1.2)):continue
        closed=np.array_equal(line[0],line[-1])
        # Simplify in metric units, retaining endpoints even on a returning loop.
        ps=cv2.approxPolyDP(line,SCALE*(.65 if kind=='drive' else .4),closed).reshape(-1,2)
        if len(ps)<2:continue
        if closed:
            if len(ps)<3:continue
            ps=np.vstack((ps,ps[0]))
        yield dict(kind=kind,width=min(40,width),points=xy(ps+[x,y]))


def water(xyz,tri,source):
    """Trace exposed oriented triangle edges. Islands wind opposite to the shore."""
    edges=Counter()
    for a,b,c in tri.tolist():
        for u,v in [(a,b),(b,c),(c,a)]:edges[min(u,v),max(u,v)]+=1
    nxt={}
    for a,b,c in tri.tolist():
        for u,v in [(a,b),(b,c),(c,a)]:
            if edges[min(u,v),max(u,v)]==1:
                if u in nxt:raise ValueError('non-manifold water boundary')
                nxt[u]=v
    shores=[];islands=[]
    while nxt:
        start=v=next(iter(nxt));indices=[]
        while v in nxt:
            indices.append(v);v=nxt.pop(v)
        if v!=start:raise ValueError('open water boundary')
        raw=xyz[indices,:2].copy()
        ring=cv2.approxPolyDP(raw,.12 if source=='浅池' else .24,True).reshape(-1,2)
        if cv2.contourArea(raw,oriented=True)>0:shores.append([ring])
        else:islands.append(ring)
    for hole in islands:
        matches=[s for s in shores if cv2.pointPolygonTest(s[0],tuple(map(float,hole[0])),False)>0]
        if not matches:raise ValueError('unmatched island')
        min(matches,key=lambda s:cv2.contourArea(s[0])).append(hole)
    for i,rings in enumerate(sorted(shores,key=lambda s:-cv2.contourArea(s[0])),1):
        name='浅池' if source=='浅池' else '同舟河、济海及相连水域' if i==1 else '东侧河道及相连水域'
        yield dict(source=source+str(i),name=name,level=round(float(np.median(xyz[:,2])),3),
                   rings=[r.astype(float).round(3).tolist() for r in rings],reviewed=False)


def deck(name,points):
    # A bridge object contains many railings and piers. Use its deck material only.
    box=cv2.boxPoints(cv2.minAreaRect(points.reshape(-1,2).copy())).astype(float)
    ends=(box+np.roll(box,-1,axis=0))/2
    length,width=np.linalg.norm(ends[2:]-ends[:2],axis=1)
    if length<width:ends=np.roll(ends,1,axis=0);width=length
    return dict(kind='bridge',name=name,width=round(float(width),1),points=ends[::2].round(2).tolist())


def extract():
    records=json.loads((WORK/'index.json').read_text(encoding='utf8'))
    masks={k:np.zeros((2400*SCALE,2000*SCALE),'u1') for k in LABEL if k!='bridge'}
    areas=[];bridges=[]
    for rec in records:
        name=rec['name'];kind=KINDS.get(name.split(' · ')[0])
        bridge=rec['group'].startswith('03')
        if not (bridge or kind or name in ('河水','浅池')):continue
        with np.load(WORK/(rec['key']+'.npz')) as mesh:
            xyz,tri,slots=mesh['xyz'],mesh['tri'],mesh['slots']
        if name in ('河水','浅池'):
            areas.extend(water(xyz,tri,name));continue
        p=xyz[tri]
        a,b,c=p.transpose(1,0,2)
        top=np.cross(b-a,c-a)[:,2]>.00001
        if bridge:
            mats=rec['materials']
            ids=[j for j,n in enumerate(mats) if n in ('景 · 岩灰','场地 · 踏花岗')]
            faces=p[top&np.isin(slots,ids)] if ids else p[top]
            bridges.append(deck(name,faces[:,:,:2]))
        else:
            faces=p[top&(slots==0),:,:2]
            for poly in np.rint((faces-ORIGIN)*SCALE).astype('i'):
                cv2.fillConvexPoly(masks[kind],poly,1)
    if not areas or not bridges or any(not np.any(m) for m in masks.values()):
        raise ValueError('Missing water, bridge or road meshes. Check collection names.')
    network=[]
    for kind,mask in masks.items():
        segments=list(roads(mask,kind))
        print(kind,len(segments),round(sum(cv2.arcLength(np.array(s['points'],'f'),False) for s in segments)),flush=True)
        network.extend(segments)
    network.extend(bridges)
    counts=Counter()
    for r in network:
        k=r['kind'];counts[k]+=1
        r['source']=k+str(counts[k]);r['reviewed']=False
        r.setdefault('name',LABEL[k]+str(counts[k]))
    return dict(surveyRoads=network,waterAreas=areas)


def install(editor,network):
    request=editor.project()
    data=request['data']
    before=json.dumps(data.get('masses',[]),ensure_ascii=False)
    if 'waterAreas' in data or 'surveyRoads' in data:return False
    data.update(surveyRoads=network['surveyRoads'],waterAreas=network['waterAreas'])
    editor.operate('save',request)
    if json.dumps(editor.project()['data'].get('masses',[]),ensure_ascii=False)!=before:
        raise RuntimeError('Building data mismatch')
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--install',action='store_true')
    args=parser.parse_args()
    data=extract()
    schema.validate(data['surveyRoads'],data['waterAreas'])
    DEST.parent.mkdir(parents=True,exist_ok=True)
    tmp=DEST.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    tmp.replace(DEST)
    print(len(data['surveyRoads']),'road and bridge segments,',len(data['waterAreas']),'water areas')
    if args.install:
        from editor import Editor,JIADING
        print('Initialized survey' if install(Editor(JIADING,survey=True),data) else 'Survey already initialized. Preserved edits.')
