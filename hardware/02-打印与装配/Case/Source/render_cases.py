"""Render the true CAD assembly with Blender Cycles. No image editing or generative textures."""
from pathlib import Path
from mathutils import Matrix,Vector,Euler
import sys,math,bpy,json,os
from math import pi
root=Path(__file__).resolve().parents[1]
local=root.parent
argv=sys.argv[sys.argv.index('--')+1:]if '--'in sys.argv else []
source=Path(os.getenv('M1_ASSEMBLY_MESH',str(local/'animation')))
dest=Path(os.getenv('M1_OUTPUT',str(root/'Images')))
dest.mkdir(parents=True,exist_ok=True)
skeleton=json.loads((source/'assembly.json').read_text('utf8'))
fast='test'in argv;medium='medium'in argv
glb=os.getenv('M1_PCBA_GLB',str(local/'PCB/LittlePaw-Mini-M1.glb'))
if not Path(glb).is_file():raise FileNotFoundError('Set M1_PCBA_GLB to the physical board GLB')
stage=bpy.context.scene
def rgb(v):
    a=[int(v[i:i+2],16)/255. for i in (0,2,4)]
    return tuple(t/12.92 if t<.04045 else ((t+.055)/1.055)**2.4 for t in a)
materials={}
def material(name,code,metal=0.,rough=.46,grain=0):
    if name in materials:return materials[name]
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True;bs=mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*rgb(code),1.)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['IOR'].default_value=1.47
    if grain:
        n=mat.node_tree.nodes;links=mat.node_tree.links
        coord=n.new('ShaderNodeTexCoord');noise=n.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=grain
        noise.inputs['Detail'].default_value=1.5;noise.inputs['Roughness'].default_value=.47
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.23;bump.inputs['Distance'].default_value=.025
        links.new(coord.outputs['Object'],noise.inputs['Vector'])
        links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    materials[name]=mat;return mat
def locate(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
def studio(name,point,w,h,p,c,target):
    data=bpy.data.lights.new(name,type='AREA')
    data.shape='RECTANGLE';data.size=w;data.size_y=h;data.energy=p;data.color=c
    o=bpy.data.objects.new(name,data);stage.collection.objects.link(o)
    o.location=point;locate(o,target)
    return o
def erase():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete()
    for code in (bpy.data.meshes,bpy.data.lights,bpy.data.cameras):
        for m in list(code):
            if not m.users:code.remove(m)
def obj_read(f):
    bpy.ops.wm.stl_import(filepath=str(f),forward_axis='Y',up_axis='Z',use_scene_unit=False)
    return bpy.context.object
def setup():
    stage.render.engine='CYCLES'
    stage.cycles.device='CPU'
    stage.cycles.samples=6 if fast else 16 if medium else 28
    stage.cycles.use_denoising=True;stage.cycles.max_bounces=6
    stage.cycles.diffuse_bounces=3;stage.cycles.glossy_bounces=3
    stage.cycles.transparent_max_bounces=4;stage.cycles.sample_clamp_indirect=2.7
    stage.cycles.adaptive_threshold=.030 if fast else .021
    stage.render.image_settings.file_format='PNG';stage.render.image_settings.color_mode='RGB'
    stage.render.image_settings.color_depth='8';stage.render.resolution_percentage=100
    stage.render.film_transparent=False;stage.view_settings.view_transform='AgX'
    try:stage.view_settings.look='AgX - Medium High Contrast'
    except Exception:pass
    stage.view_settings.exposure=-.18
    stage.world=bpy.data.worlds.new('Studio')
    stage.world.use_nodes=True
    w=stage.world.node_tree.nodes['Background'];w.inputs['Color'].default_value=(.87,.94,1.,1.)
    w.inputs['Strength'].default_value=.42
def mat_part(o,rec):
    name=rec['id'];color=rec['color'][1:]
    finish={'01_UI':'EEE9DD','02_Thin':'285459','04_Carrier':'285459','05_VentDeck':'78AA9A','06_Bay':'29535A','03_Key':'EC8350','KeyL':'EC8350'}
    if name in finish:
        mat=material(finish[name],finish[name],0,.39 if name=='01_UI'else .44,7.)
    elif name=='Cell':mat=material('BatteryPack','979B96',.36,.29)
    else:mat=material(color,color,0,.49)
    o.data.materials.append(mat)
    if name=='01_UI':
        # A muted paint-fill option in the physical 0.32-mm depressions only.
        o.data.materials.append(material('Inset','629889',0,.46))
        o.data.materials.append(material('RSTBOOT','45594F',0,.48))
        for p in o.data.polygons:
            if abs(p.center.z-4.68)<.003 and p.normal.z>.9:p.material_index=1 if p.center.y>-12 else 2
    if name in finish or name in ('SPK_HR','Cell','PHR3','51021'):
        mod=o.modifiers.new('Edge light','BEVEL')
        mod.width=.044 if name!='Cell'else .65;mod.segments=3;mod.limit_method='ANGLE';mod.angle_limit=.62
        mod.harden_normals=True;mod.use_clamp_overlap=True
        o.modifiers.new('Surface normals','WEIGHTED_NORMAL')
def build(v,back,exploded,withstand=False):
    erase();cy=-16.4 if v=='battery'else -12.15
    dims=(38.6,49.5,39.55)if v=='battery'else (29.65,41.,21.75)
    layers={'cover':(0,0,64),'keys':(0,0,41),'mic':(0,0,29),'pcba':(0,0,9),'speaker':(0,0,-22),
        'speaker_gasket':(0,0,-32),'speaker_leads':(0,0,-22),'carrier':(0,0,-61),
        'deck':(0,0,-97),'pack':(0,0,-136),'pack_leads':(0,0,-136),'pack_tape':(0,0,-146),'tray':(0,0,-183)}
    # Spread the physical stack along Z. Captive buttons separate laterally.
    flip=Matrix.Rotation(pi if back else 0,4,'Y')
    main=flip@Matrix.Translation((-11.7,-cy,0.))
    stage.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.63 if exploded else .42
    loaded=[]
    for rec in skeleton['parts']:
        if rec['variant'] not in ('both',v):continue
        if rec['id']=='07_EdgeStand'and not withstand:continue
        group=rec['group']
        obj=obj_read(source/rec['file']);obj.name=rec['id']
        mat_part(obj,rec)
        move=Vector((0,0,0))
        if exploded:
            move=Vector(layers[group])
            if group=='keys':move.x=11 if rec['id']=='03_Key'else-11
            if group=='mic' or rec['id']=='03_Key':move.z+=11.0;move.y+=(-3.6 if back else 3.6)
        if group=='pack_leads'and exploded:
            # The cable is factory-terminated; all its segments remain attached to the cell.
            move=Vector(layers['pack'])
        obj.matrix_world=main@Matrix.Translation(move)@obj.matrix_world
        loaded.append(obj)
    # The full board can be supplied in the CAD frame in one GLB.
    board_offset=Vector(layers['pcba'] if exploded else (0,0,0))
    if glb:
        from mathutils import Quaternion
        old=set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb)
        objs=[o for o in bpy.data.objects if o not in old]
        tcf=Path(glb).with_suffix('.matrix.json')
        local_m=Matrix(json.loads(tcf.read_text('utf8'))) if tcf.exists()else Matrix([[1000,0,0,0],[0,1000,0,0],[0,0,1000,-1.154999],[0,0,0,1]])
        for o in objs:
            if o.parent is None:o.matrix_world=main@Matrix.Translation(board_offset)@local_m@o.matrix_world
        loaded.extend(o for o in objs if o.type=='MESH')
    else:
        assert not exploded,'Final assemblies use the completed board file'
        # Opaque proxy, fully enclosed. For fitting camera and lighting only.
        bpy.ops.mesh.primitive_cube_add(location=(11.7,-15,-.6))
        o=bpy.context.object;o.scale=(11.7,15,.6)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        o.data.materials.append(material('FR4','193134'));o.matrix_world=main@o.matrix_world;loaded.append(o)
    bpy.context.view_layer.update()
    aabb=[o.matrix_world@Vector(v)for o in loaded if o.type=='MESH'for v in o.bound_box]
    # Ground on the resting face only for the assembled views.
    if not exploded:
        z=min(v.z for v in aabb)
        bpy.ops.mesh.primitive_plane_add(size=1800,location=(0,0,z-.04))
        bpy.context.object.data.materials.append(material('paper','D9DEDB',0,.78))
    else:
        bpy.ops.mesh.primitive_plane_add(size=2200,location=(0,0,-245))
        bpy.context.object.data.materials.append(material('expFloor','E4ECE9',0,.85))
    cd=bpy.data.cameras.new('Lens');c=bpy.data.objects.new('Camera',cd);stage.collection.objects.link(c)
    stage.camera=c;cd.type='ORTHO';cd.clip_start=.05;cd.clip_end=3400
    if exploded:
        eye=Vector((.88,-1.0,1.09))
    elif back:
        eye=Vector((.68,-.96,.97 if v=='battery'else 1.43))
    elif v=='battery':eye=Vector((.65,-1.,1.17))
    else:eye=Vector((.55,-.92,1.39))
    d=eye.normalized();q=(-d).to_track_quat('-Z','Y')
    if exploded:q=q@Euler((0,0,math.radians(-69))).to_quaternion()
    c.rotation_euler=q.to_euler();pt=[q.inverted()@p for p in aabb]
    x0,x1=min(p.x for p in pt),max(p.x for p in pt)
    y0,y1=min(p.y for p in pt),max(p.y for p in pt)
    z0,z1=min(p.z for p in pt),max(p.z for p in pt)
    aim=q@Vector(((x0+x1)*.5,(y0+y1)*.5,(z0+z1)*.5))
    c.location=aim+d*640
    aspect=(2.14 if v=='battery' else 1.75) if exploded else 1.2
    cd.ortho_scale=max(x1-x0,(y1-y0)*aspect)*(1.075 if exploded else 1.085)
    width=880 if fast else (2430 if exploded else 1920) if medium else (2920 if exploded else 2160)
    stage.render.resolution_x=width;stage.render.resolution_y=round(width/aspect)
    sc=(3.6 if v=='battery' else 2.8) if exploded else 1.
    for title,xyz,w,h,e,hue in [
      ('soft key',(-52,-57,99),72,73,87500,(1,.923,.83)),
      ('fill',(74,-30,56),81,50,47000,(.84,.93,1)),
      ('hair',(-35,61,69),78,20,59200,(.90,.97,1)),
      ('edge',(49,31,42),52,8,10600,(1.,.86,.67))]:
        studio(title,aim+sc*Vector(xyz),w*sc,h*sc,e*sc**2,hue,aim)
    if not exploded and not back:
        emit=bpy.data.lights.new('Green status',type='POINT')
        emit.energy=12.0;emit.color=(.15,1.,.46);emit.shadow_soft_size=.49
        ob=bpy.data.objects.new('Green status',emit);stage.collection.objects.link(ob)
        ob.location=main@Vector((22.20,-12.52,4.32))
    return cd.ortho_scale
setup()
names=['Thin_Front','Thin_Back','Battery_Front','Battery_Back','Thin_E_Front','Thin_E_Back','Battery_E_Front','Battery_E_Back']
for stem in names:
    if stem not in argv:continue
    v='battery'if stem.startswith('Battery')else'thin'
    scale=build(v,stem.endswith('Back'),'_E_'in stem)
    print('render',stem,scale,flush=True)
    stage.render.filepath=str(dest/(stem+'.png'))
    bpy.ops.render.render(write_still=True)

