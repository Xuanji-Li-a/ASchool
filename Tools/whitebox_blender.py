"""Blender background export. All spatial calculations are done by whitebox.py."""
import json
from pathlib import Path
import bpy

out=Path(__file__).resolve().parents[1]/'Build/Jiading'
bpy.ops.wm.read_factory_settings(use_empty=True)
parts=json.loads((out/'mesh.json').read_bytes())
materials={k:bpy.data.materials.new('AS_'+k) for k in json.loads((out/'colors.json').read_bytes())}
scene=bpy.context.scene
for name,entries in parts.items():
    vertices={}
    faces=[]
    slots={}
    ids=[]
    for key,face in entries:
        ids.append(slots.setdefault(key,len(slots)))
        faces.append(tuple(vertices.setdefault(tuple(v),len(vertices)) for v in face))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(list(vertices),[],faces)
    for key in slots: mesh.materials.append(materials[key])
    mesh.polygons.foreach_set('material_index',ids)
    mesh.validate()
    mesh.update()
    # Project locally to keep a consistent tangent direction across the surface.
    uv=mesh.uv_layers.new(name='UVMap')
    for face in mesh.polygons:
        axis=max(range(3),key=lambda i: abs(face.normal[i]))
        u,v=((1,2),(0,2),(0,1))[axis]
        origin=mesh.vertices[face.vertices[0]].co
        for k in face.loop_indices:
            point=mesh.vertices[mesh.loops[k].vertex_index].co-origin
            uv.data[k].uv=(point[u],point[v])
    scene.collection.objects.link(bpy.data.objects.new(name,mesh))
for name,pos in [('Origin',(0,0,0)),('East',(4,0,0)),('North',(0,4,0)),('Top',(0,0,4))]:
    bpy.ops.mesh.primitive_cube_add(size=.1,location=pos)
    bpy.context.object.name='Axis'+name
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
bpy.ops.export_scene.fbx(filepath=str(out/'Campus.fbx'),object_types={'MESH'},
    axis_forward='-Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
    mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,add_leaf_bones=False,path_mode='STRIP')
