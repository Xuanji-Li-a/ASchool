"""Blender background extraction. Evaluate only named building meshes, in world metres."""
import json
from pathlib import Path
import bpy
import numpy as np

root=Path(__file__).resolve().parents[1]
folder=root/'Build/JiadingMap'
folder.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scale=scene.unit_settings.scale_length
deps=bpy.context.evaluated_depsgraph_get()
records={}
groups=[]
for collection in scene.collection.children:
    objects=[o for o in collection.all_objects if o.type=='MESH']
    groups.append([collection.name,len(objects),[o.name for o in objects[:3]]])
    if not collection.name.startswith('建筑 · 按建筑'):
        continue
    for obj in objects:
        if obj.name in records:continue
        evaluated=obj.evaluated_get(deps)
        mesh=evaluated.data
        if not mesh.polygons:continue
        xyz=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',xyz.ravel())
        matrix=np.asarray(evaluated.matrix_world,dtype='f')
        xyz=(xyz@matrix[:3,:3].T+matrix[:3,3])*scale
        mesh.calc_loop_triangles()
        tri=np.empty((len(mesh.loop_triangles),3),'i')
        mesh.loop_triangles.foreach_get('vertices',tri.ravel())
        if not np.isfinite(xyz).all():raise ValueError(obj.name)
        key='mesh%03d'%len(records)
        np.savez(folder/(key+'.npz'),xyz=xyz,tri=tri)
        records[obj.name]=key
if not records:raise RuntimeError('Missing named building collection')
(folder/'building_meshes.json').write_text(json.dumps(records,ensure_ascii=False),encoding='utf8')
(folder/'collections.json').write_text(json.dumps(groups,ensure_ascii=False),encoding='utf8')
print('Buildings:',len(records))
