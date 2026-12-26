"""Run via Blender -b --disable-autoexec. Export ortho primitives in model metres."""
import bpy
import json
import numpy as np
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
work = ROOT/'Build'/'JiadingMap'
work.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
scale = scene.unit_settings.scale_length
groups = {o.name: c.name for c in scene.collection.children for o in c.all_objects}
sites = []
for obj in scene.objects:
    if obj.type!='MESH' or not groups.get(obj.name,'').startswith('建筑 · 按建筑'):
        continue
    corners = np.array([obj.matrix_world @ Vector(p) for p in obj.bound_box])*scale
    lo, hi = corners.min(0), corners.max(0)
    sites.append(dict(name=obj.name, center=((lo+hi)/2).round(3).tolist(),
                      bounds=[lo.round(3).tolist(), hi.round(3).tolist()]))
(work/'sites.json').write_text(json.dumps(sites,ensure_ascii=False),encoding='utf-8')
print('Building references',len(sites),flush=True)

# Omit hidden faces from the plan only when they project to zero area.
dtype=np.dtype([('xyz','<f4',(3,3)),('color','u1',4)])
def mesh_data(mesh):
    xyz=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    mesh.calc_loop_triangles()
    tri=np.empty((len(mesh.loop_triangles),3),'i')
    mesh.loop_triangles.foreach_get('vertices',tri.ravel())
    slots=np.empty(len(tri),'i')
    mesh.loop_triangles.foreach_get('material_index',slots)
    colors=np.array([m.diffuse_color[:3] if m else (.64,.65,.62) for m in mesh.materials]
                    or [(.65,.65,.62)],'f')
    return xyz,tri,(np.clip(colors,0,1)**(1/2.2)*255).astype('u1')[slots.clip(0,len(colors)-1)]

cache={}
def project(out,obj,matrix,instance):
    mesh=obj.data
    if not len(mesh.polygons): return
    name=obj.original.name
    group=groups.get(name,'')
    category=0
    if instance or group.startswith('02'): category=4
    elif group.startswith('建筑 · 按建筑') or name.startswith(('外部 ·','屋面 ·')): category=1
    elif group.startswith(('03','04','地表 ·','09')): category=2
    elif group.startswith('01'): category=3
    key=mesh.as_pointer()
    if instance and key in cache: xyz,tri,color=cache[key]
    else:
        xyz,tri,color=mesh_data(mesh)
        if instance: cache[key]=xyz,tri,color
    mat=np.asarray(matrix,dtype='f')
    world=(xyz@mat[:3,:3].T+mat[:3,3])*scale
    p=world[tri]
    a,b,c=p[:,0],p[:,1],p[:,2]
    area=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
    valid=np.isfinite(p).all((1,2)) & (np.abs(area)>.001)
    if not valid.any(): return
    buf=np.empty(int(valid.sum()),dtype)
    buf['xyz']=p[valid]
    buf['color'][:,:3]=color[valid]
    buf['color'][:,3]=category
    out.write(buf.tobytes())

with (work/'ortho.bin').open('wb') as out:
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj=instance.object
        if instance.show_self and obj.type=='MESH':
            project(out,obj,instance.matrix_world,instance.is_instance)
    print('Ortho triangles',out.tell()//40)
