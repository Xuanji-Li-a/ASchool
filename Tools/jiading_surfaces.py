"""Offline export of evaluated ground meshes in Blender world metres, without scene edits."""
from pathlib import Path
import json
import bpy
import numpy as np

root=Path(__file__).resolve().parents[1]
work=root/'Build/JiadingSurface'
work.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
deps=bpy.context.evaluated_depsgraph_get()
records=[]
for collection in scene.collection.children:
    if not collection.name.startswith(('01','03','地表 ·')):continue
    for obj in collection.all_objects:
        if obj.type!='MESH':continue
        if not collection.name.startswith('03') and not obj.name.startswith(
                ('河水','浅池','车行 ·','人行 ·','步径 ·')):continue
        ev=obj.evaluated_get(deps)
        mesh=ev.data
        if not mesh.polygons:continue
        xyz=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',xyz.ravel())
        mat=np.asarray(ev.matrix_world,dtype='f')
        xyz=(xyz@mat[:3,:3].T+mat[:3,3])*scene.unit_settings.scale_length
        mesh.calc_loop_triangles()
        tri=np.empty((len(mesh.loop_triangles),3),'i')
        mesh.loop_triangles.foreach_get('vertices',tri.ravel())
        slots=np.empty(len(tri),'i')
        mesh.loop_triangles.foreach_get('material_index',slots)
        key='surface%03d'%len(records)
        np.savez(work/(key+'.npz'),xyz=xyz,tri=tri,slots=slots)
        records.append(dict(name=obj.name,key=key,group=collection.name,
                            materials=[m.name if m else '' for m in mesh.materials],
                            count=len(tri),lo=xyz.min(0).tolist(),hi=xyz.max(0).tolist()))
if not records:raise RuntimeError('No surface meshes')
(work/'index.json').write_text(json.dumps(records,ensure_ascii=False),encoding='utf8')
print('Surface meshes:',len(records))
