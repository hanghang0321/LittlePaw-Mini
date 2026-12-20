"""Build local STEP and manufacturing STL from the mm-coordinate CadQuery definition."""
from box import *
from harness import *
from itertools import combinations
import argparse
scratch=work/'scratch'
scratch.mkdir(exist_ok=True)
cache=scratch/'shapes';cache.mkdir(exist_ok=True)
stl=base/'Print';opt=base/'Optional';stepdir=base/'STEP';qa=base/'QA'
for folder in (stl,opt,stepdir,qa):folder.mkdir(exist_ok=True,parents=True)
PRINT={'01_UI':lambda:build_front(True),'02_Thin':build_rear,'03_Key':lambda:cap(right),
       '04_Carrier':lambda:build_rear(True),'05_VentDeck':build_deck,'06_Bay':build_tray,
       '07_EdgeStand':stand}
def orient(name,f):
    if name in ('07_EdgeStand','03_Key'):t=f.rotate((0,0,0),(0,1,0),-90)
    elif name=='01_UI':t=f.rotate((0,0,0),(1,0,0),180)
    else:t=f
    b=t.BoundingBox()
    return t.translate((-b.center.x,-b.center.y,-b.zmin))
def get(name,builder=None,regen=False):
    q=cache/(name+'.brep')
    if q.exists()and not regen:return cq.Shape.importBrep(str(q))
    if builder is None:builder=PRINT.get(name)
    assert builder,name
    obj=builder()
    assert obj.isValid()and obj.Volume()>0,name
    obj.exportBrep(str(q));return obj
def build(regen,sel=None):
    f=qa/'Printed_parts.json'
    report={}if not f.exists()else json.loads(f.read_text('utf8'))
    for name,maker in PRINT.items():
        if sel and name not in sel:continue
        m=get(name,maker,regen)
        assert m.isValid()and len(m.Solids())==1,name
        mm=orient(name,m);ft=stepdir/(name+'.step');mm_stl=(opt if name.startswith('07_')else stl)/(name+'.stl')
        m.exportStep(str(ft));mm.exportStl(str(mm_stl),tolerance=.008,angularTolerance=.10,relative=False,parallel=False)
        body=cq.importers.importStep(str(ft)).val()
        mesh=tm.load_mesh(mm_stl)
        assert body.isValid()and len(body.Solids())==1 and abs(body.Volume()-m.Volume())<.03,name
        item=dict(print_dims_mm=[round(float(x),4) for x in mesh.extents],in_assembly_XY_Z=bounds(body),analytic_volume_mm3=round(m.Volume(),5),
                  roundtrip_valid=body.isValid(),roundtrip_volume_mm3=round(body.Volume(),5),
                  mesh_vol=round(mesh.volume,5),connected=int(mesh.body_count),faces=len(mesh.faces),
                  watertight=bool(mesh.is_watertight),oriented=bool(mesh.is_winding_consistent),base_z=round(float(mesh.bounds[0][2]),7),
                  step_sha256=sha(ft),stl_sha256=sha(mm_stl))
        report[name]=item;save(f,report)
        print(name,item['print_dims_mm'],item['watertight'],item['connected'],item['oriented'],item['faces'],flush=True)
        assert item['watertight']and item['connected']==1 and item['oriented']and mesh.volume>0 and abs(item['base_z'])<.0001,name
def cable(padroute,radius):
    e=[cq.Edge.makeBezier([vec(*p)for p in c]) for c in padroute]
    path=cq.Wire.assembleEdges(e)
    start=vec(*padroute[0][0]);normal=vec(*padroute[0][1])-start
    disc=cq.Wire.makeCircle(radius,start,normal)
    t=cq.Solid.sweep(disc,[],path,makeSolid=True)
    assert t.isValid()and len(t.Solids())==1
    return t
def spk():
    p=rect(sx,sy,SW,SL,spfront,spback,.20)
    well=rect(sx,sy,16.2,11.6,spfront-.28,spfront+.51,.42)
    inner=rect(sx,sy,15.32,10.62,spfront+.23,spfront+.51,.98)
    black=rect(sx,sy,11.4,6.7,spfront+.12,spfront+.23,.94)
    return {'SPK_HR':cut(p,well),'SPK_membrane':inner,'SPK_dustcap':black}
def make_extras():
    objs={'KeyL':cap(left),'Seal_SPK':gasket(),'Seal_MIC2':microphone_pad(2.25),'Seal_MIC1':microphone_pad(21.15),
          'Cell':pack(),'Strip1':pack_tape(4.5),'Strip2':pack_tape(18.9)}
    objs.update(spk())
    # Only the protruding ends of the mating plugs are represented. Internal overlapping contacts omitted.
    objs.update({'PHR3':rect(11.4,5.55,7.8,4.5,-9.80,-7.80,.25),'51021':rect(19.80,7.2,3.20,4.25,-6.95,-5.90,.12)})
    for i,letter in enumerate(('P','N')):objs['SPK_'+letter]=cable(matching(i,25),.315)
    for i,letter in enumerate(('P','T','N')):objs['BAT_'+letter]=cable(battery_matching(i),.50)
    for nm,q in objs.items():
        print(nm,bounds(q),len(q.Solids()),q.isValid(),flush=True)
        assert q.isValid() and len(q.Solids())==1,nm
        q.exportBrep(str(cache/(nm+'.brep')))
def read_board(placement,model_dir):
    data=json.loads(Path(placement).read_text('utf8'))
    shapes={}
    refs={}
    for k,info in data.items():
        file=info['f']
        if file not in shapes:
            fp=Path(model_dir)/file
            if not fp.is_file():fp=Path(model_dir)/(file+'.brep')
            if fp.suffix=='.brep':shapes[file]=cq.Shape.importBrep(str(fp))
            else:shapes[file]=cq.importers.importStep(str(fp)).val()
        sh=shapes[file]
        if info['angle']:sh=sh.rotate((0,0,0),(0,0,1),info['angle'])
        if info['side']=='B':sh=sh.rotate((0,0,0),(0,1,0),180)
        sh=sh.translate(pos(info['x'],info['y'],0 if info['side']=='F'else -1.2))
        assert max(abs(a-b)for a,b in zip(bounds(sh),info['b']))<.002,k
        refs[k]=sh
    f=box(0,W,0,L,-pcb_thick,0,1.40)
    cutters=[]
    for k in data:
        for tag,x,y,w,h,drill,r in data[k]['lands']:
            if not drill:continue
            a,d=drill
            cutters.append(slot(x,y,a,d,-2.,1.)if a!=d else hole(x,y,a/2,-2.,1.))
    refs['PCB']=cut(f,*cutters)
    return data,refs
if __name__=='__main__':
    arg=argparse.ArgumentParser();arg.add_argument('--keep',action='store_true');arg.add_argument('--parts',nargs='*');arg.add_argument('--skip-extras',action='store_true');opts=arg.parse_args()
    build(not opts.keep,opts.parts)
    if not opts.skip_extras:make_extras()

