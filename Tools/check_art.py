"""Blender FBX round-trip smoke test. Exits nonzero on any failed invariant."""
import bpy
from pathlib import Path
import json

art=Path(__file__).resolve().parents[1]/'Art'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(art/'Campus.fbx'),use_anim=False)
objects={o.name:o for o in bpy.context.scene.objects if o.type=='MESH'}
palette=json.loads((art/'palette.json').read_text(encoding='utf-8'))
assert not any('Operable' in name for name in objects)
for axis,center in [('AxisOrigin',(0,0,0)),('AxisEast',(4,0,0)),('AxisNorth',(0,4,0)),('AxisTop',(0,0,4))]:
    mesh=objects[axis]
    p=sum((mesh.matrix_world@v.co for v in mesh.data.vertices),mesh.location.copy()*0)/len(mesh.data.vertices)
    assert all(abs(a-b)<.002 for a,b in zip(p,center)), (axis,p)
slots=set()
for ob in objects.values():
    assert len(ob.data.uv_layers)>0, ob.name
    slots.update(m.name for m in ob.data.materials)
assert not (slots-{'AS_'+s for s in palette}),slots
assert {'AS_Brick','AS_Signs','AS_Chalk','AS_Oak','AS_Terrazzo','AS_Ceiling'}<=slots
for ob in objects.values():
    if any(m.name in ('AS_Terrazzo','AS_Ceiling') for m in ob.data.materials) and ob.name.startswith('Building'):
        assert len(ob.data.uv_layers)>=2, ob.name
for key,desc in palette.items():
    if desc['texture']:
        assert (art/'Surfaces'/('T_'+desc['texture']+'.png')).is_file()
print("FBX CHECK PASS",len(objects),'meshes',len(slots),'material slots',sum(len(ob.data.polygons) for ob in objects.values()),'faces')
bpy.ops.wm.open_mainfile(filepath=str(art/'Teaching01.blend'))
missing=[i.filepath for i in bpy.data.images if i.source=='FILE' and not Path(bpy.path.abspath(i.filepath)).is_file()]
assert not missing,missing
print('BLEND CHECK PASS')
