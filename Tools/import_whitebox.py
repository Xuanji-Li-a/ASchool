"""UE 5.6 commandlet. Keep this map separate from the procedural demo."""
import hashlib
import json
import sys
import unreal as ue
sys.path.insert(0,ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())+'/Tools')
import import_ue as imp
from import_ue import ACTORS, LEVELS, LIB, ROOT, ensure

imp.ART=ROOT/'Build/Jiading'
imp.DST='/Game/ASchool/Jiading'
level=imp.DST+'/Whitebox'
info=json.loads((imp.ART/'info.json').read_bytes())
ensure(hashlib.sha256((ROOT/'Data/Jiading/campus.json').read_bytes()).hexdigest()==info['revision'],'Layout changed during export')
LIB.make_directory(imp.DST)
if LIB.does_asset_exist(level):
    ensure(LEVELS.load_level(level),'Cannot load whitebox')
else:
    ensure(LEVELS.new_level(level),'Cannot create whitebox')
colors=json.loads((imp.ART/'colors.json').read_bytes())
paints={k:imp.make_material(k,dict(tint=v,texture='',rough=.32 if k=='Pond' else .83,metal=0.),{}) for k,v in colors.items()}
meshes=imp.static_meshes(import_tangents=True)
rot,scale=imp.calibrate(meshes)
ensure(len(meshes)==info['meshes']+4,'Incomplete FBX import: '+str(len(meshes)))
tag='ASchoolJiading'
for actor in ACTORS.get_all_level_actors():
    if actor.actor_has_tag(tag): ACTORS.destroy_actor(actor)
for mesh in meshes:
    name=mesh.get_name()
    if 'Axis' in name: continue
    actor=ACTORS.spawn_actor_from_object(mesh,ue.Vector(0,0,0),rot)
    actor.set_actor_scale3d(scale)
    actor.set_actor_label(name)
    actor.set_editor_property('tags',[ue.Name(tag)])
    comp=actor.get_component_by_class(ue.StaticMeshComponent)
    comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    comp.set_cast_shadow('Block' in name or 'Bridge' in name)
    for i,slot in enumerate(mesh.get_editor_property('static_materials')):
        key=str(slot.get_editor_property('material_slot_name')).split('AS_')[-1]
        comp.set_material(i,paints[key])
rig=ACTORS.spawn_actor_from_class(ue.load_class(None,'/Script/ASchool.SchoolDaylight'),ue.Vector(0,0,0))
rig.set_editor_property('tags',[ue.Name(tag)])
world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
world.get_world_settings().set_editor_property('default_game_mode',ue.load_class(None,'/Script/ASchool.JiadingMode'))
start=info['starts'][0]
marker=ACTORS.spawn_actor_from_class(ue.PlayerStart,ue.Vector(start[1]*100,start[0]*100,120))
marker.set_editor_property('tags',[ue.Name(tag)])
ensure(LEVELS.save_current_level(),'Could not save Jiading')
target=ROOT/'Content/Generated/jiading.scene'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_bytes((imp.ART/'jiading.scene').read_bytes())
for name in ('jiading-map.png','jiading-overview.png'):
    (target.parent/name).write_bytes((imp.ART/name).read_bytes())
(ROOT/'Saved/Whitebox.json').write_text(json.dumps(dict(info,level=level)),encoding='utf8')
ue.log('Jiading generated '+str(info))
