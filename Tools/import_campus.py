"""Assemble a campus in UE from two reusable local-space mesh sets."""
import sys
import json
import shutil
import unreal as ue

sys.path.insert(0,ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())+'/Tools')
import campus
import import_ue as imp
from import_ue import LEVELS, ACTORS, TAG, LIB, ensure, ROOT

SCHOOL=imp.DST
LEVEL='/Game/ASchool/Campus/Campus'


def shared(path):
    obj=LIB.load_asset(SCHOOL+'/'+path)
    ensure(obj,'Missing teaching asset: '+path)
    return obj


def main():
    data=campus.read(campus.LAYOUT)
    templates,yard=campus.prepare(data)
    imp.ART=campus.ART
    imp.DST='/Game/ASchool/Residence'
    snapshot=imp.ART/'campus.scene'
    ensure(snapshot.read_text(encoding='utf-8')==campus.compile_scene(data,templates,yard),
           'Layout changed since CampusArt')
    ensure(LEVELS.load_level(imp.LEVEL),'Missing teaching level')
    names=[a.get_actor_label() for a in ACTORS.get_all_level_actors()
           if a.actor_has_tag(TAG) and isinstance(a,ue.StaticMeshActor)]
    ensure('Campus_Building1' in names,'Missing teaching mesh set')
    if LIB.does_asset_exist(LEVEL):
        ensure(LEVELS.load_level(LEVEL),'Cannot open campus')
    else:
        ensure(LEVELS.new_level(LEVEL),'Cannot create campus')
    LIB.make_directory(imp.DST)
    # The packaged renderer cannot compile missing ISM permutations at runtime.
    for key in ('Oak','Glass','Brass'):
        material=shared('Materials/M_'+key)
        if not material.get_editor_property('used_with_instanced_static_meshes'):
            material.set_editor_property('used_with_instanced_static_meshes',True)
            imp.MAT.recompile_material(material)
            ensure(LIB.save_loaded_asset(material,False),'Cannot save '+key)
    shore={prefix+'_'+key for key in ('Quay','Gravel','WetRock','Shale','Asphalt') for prefix in 'TNR'}
    images=imp.textures({'R_Contact','T_Signs','N_River'}|shore)
    images['T_Signs'].set_editor_property('never_stream',True)
    LIB.save_loaded_asset(images['T_Signs'],False)
    for key in ('Terrazzo','Ceiling'):
        for prefix in ('T_','N_','R_'):
            images[prefix+key]=shared('Textures/'+prefix+key)
    palette=campus.read(imp.ART/'palette.json')
    custom={k:imp.make_material(k,palette[k],images)
            for k in ('Terrazzo','Ceiling','Signs','Denim','Ivory','Sage','DistantPane')}
    for key in ('Asphalt','Paint','Pane','River','Lake','Pad','Quay','Rush','Sedge','Reed','Shale','Gravel','WetRock'):
        if key in palette:
            custom[key]=imp.make_material(key,palette[key],images)
    meshes=imp.static_meshes()
    rotation,scale=imp.calibrate(meshes)
    buildings=data['buildings']
    pending=[]
    detail={'teaching':[], 'dorm':[]}
    origin=dict(id='Detail',position=[0,0,0],rotation=0)
    def queue(mesh,places,paints):
        surfaces=[]
        for slot in mesh.get_editor_property('static_materials'):
            key=str(slot.get_editor_property('material_slot_name')).split('AS_')[-1]
            surfaces.append(paints.get(key) or shared('Materials/M_'+key))
        # Re-resolve after switching levels. Never retain references to unloaded actors.
        entry=mesh.get_path_name(),[m.get_path_name() for m in surfaces]
        if isinstance(places,str):
            detail[places].append((*entry,origin))
        else:
            for p in places:
                pending.append((*entry,p))

    for name in names:
        if name=='Campus_GroveHedge' or not name.startswith(('Campus_Garden','Campus_Grove')):
            queue(shared('Meshes/'+name),'teaching',{})
    for mesh in meshes:
        name=mesh.get_name().removeprefix('Campus_')
        if name.startswith('Axis'):
            continue
        if name.startswith(('SiteGround','GroveSite','River','Street','Block')):
            places=[dict(id='Ground',position=[0,0,0],rotation=0)]
        elif name in ('CoverTeaching','CoverDorm'):
            places=[dict(p,cover=i) for i,p in enumerate(buildings,1) if p['type']==name[5:].lower()]
        elif name in ('FarTeaching','FarDorm'):
            places=[dict(p,proxy=i) for i,p in enumerate(buildings,1) if p['type']==name[3:].lower()]
        elif name.startswith('Base'):
            places=[buildings[int(name[4:])]]
        elif name=='Planters':
            places='teaching'
        else:
            places='dorm'
        queue(mesh,places,{} if name=='FarTeaching' else custom)
    ensure(sum('cover' in p for _,_,p in pending)==len(buildings),'Missing window infill')
    ensure(sum('proxy' in p for _,_,p in pending)==len(buildings),'Missing far shells')
    def replace_generated(entries):
        for actor in ACTORS.get_all_level_actors():
            if actor.actor_has_tag(TAG):
                ACTORS.destroy_actor(actor)
        for path,materials,p in entries:
            place(LIB.load_asset(path),[LIB.load_asset(m) for m in materials],p)

    def place(mesh,surfaces,p):
        ensure(mesh and all(surfaces),'Missing building asset')
        x,y,z=p['position']
        rot=ue.Rotator(roll=0,pitch=0,yaw=rotation.yaw+p['rotation'])
        actor=ACTORS.spawn_actor_from_object(mesh,ue.Vector(y*100,x*100,z*100),rot)
        ensure(actor,'Cannot place '+mesh.get_name())
        factor=1
        if 'type' in p and not mesh.get_name().startswith('Campus_Base'):
            factor=campus.height_scale(p,templates[p['type']])
        actor.set_actor_scale3d(ue.Vector(scale.x,scale.y,scale.z*factor))
        tags=[ue.Name(TAG)]
        if 'proxy' in p:
            tags.append(ue.Name('ASchoolProxy_'+str(p['proxy'])))
        if 'cover' in p:
            tags.append(ue.Name('ASchoolCover_'+str(p['cover'])))
        actor.set_editor_property('tags',tags)
        actor.set_actor_label(p['id']+'_'+mesh.get_name())
        comp=actor.get_component_by_class(ue.StaticMeshComponent)
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if 'cover' in p or mesh.get_name().startswith('Campus_RiverWater'):
            comp.set_cast_shadow(False)
        if mesh.get_name().startswith('Campus_RiverPlants'):
            comp.set_editor_property('ld_max_draw_distance',8600.0)
        if mesh.get_name().startswith(('Campus_StreetPaint','Campus_BlockTrim','Campus_StreetCurb','Campus_StreetInlay')):
            comp.set_cast_shadow(False)
            comp.set_editor_property('ld_max_draw_distance',11000.0)
        if mesh.get_name().startswith('Campus_StreetLamp'):
            comp.set_editor_property('ld_max_draw_distance',15500.0)
        if mesh.get_name().startswith('Campus_Interior'):
            comp.set_editor_property('ld_max_draw_distance',4500.0)
        for i,material in enumerate(surfaces):
            comp.set_material(i,material)
    LIB.save_directory(imp.DST,only_if_is_dirty=True,recursive=True)
    for kind,entries in detail.items():
        path='/Game/ASchool/Campus/'+kind.title()+'Detail'
        ensure(len(entries)>5,'No detail meshes: '+kind)
        ensure(LEVELS.load_level(path) if LIB.does_asset_exist(path) else LEVELS.new_level(path),path)
        replace_generated(entries)
        ensure(LEVELS.save_current_level(),'Save failed: '+path)
    ensure(LEVELS.load_level(LEVEL),'Cannot restore campus')
    replace_generated(pending)
    rig=ACTORS.spawn_actor_from_class(ue.load_class(None,'/Script/ASchool.SchoolDaylight'),ue.Vector())
    rig.set_editor_property('tags',[ue.Name(TAG)])
    x,y,angle=data['spawn']
    start=ACTORS.spawn_actor_from_class(ue.PlayerStart,ue.Vector(y*100,x*100,110),
                                       ue.Rotator(roll=0,pitch=0,yaw=angle))
    start.set_editor_property('tags',[ue.Name(TAG)])
    ensure(LEVELS.save_current_level(),'Campus save failed')
    LIB.save_directory(imp.DST,only_if_is_dirty=True,recursive=True)
    dst=ROOT/'Content/Generated/campus_ue.scene'
    tmp=dst.with_suffix('.partial')
    shutil.copyfile(snapshot,tmp)
    tmp.replace(dst)
    result=dict(level=LEVEL,static_meshes=len(pending),detail={k:len(v) for k,v in detail.items()},buildings=buildings)
    (ROOT/'Saved/ASchoolCampus.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    ue.log('Campus import complete: '+str(result))


if __name__=='__main__':
    main()
