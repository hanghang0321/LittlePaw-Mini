"""Write two complete, nominal, installed assembly STEP files from the native KiCad STEP.
Run native_check.py first. The mating faces of the board fit the mechanical 1.20 mm datum.
"""
from generate import *
import struct
path=Path(sys.argv[1])if len(sys.argv)>1 else work/'PCB/LittlePaw-Mini-M1.step'
report=json.loads((qa/'Native_check.json').read_text('utf8'))
assert sha(path)==report['step_sha256']
glb=path.with_suffix('.glb')
assert sha(glb)==report['glb_sha256']
buf=glb.read_bytes()
n,=struct.unpack_from('<I',buf,12)
nodes=json.loads(buf[20:20+n])['nodes']
frame=json.loads((qa/'BoardFrame.json').read_text('utf8'))
refs=[nodes[k]['name']for k in nodes[0]['children'] if nodes[k]['name']in frame]
native=cq.importers.importStep(str(path)).val()
items=list(native)
assert len(refs)+1==len(items)
def paint(h):
    return cq.Color(*(int(h[i:i+2],16)/255. for i in (1,3,5)))
pcb=cq.Assembly(name='PCBA')
for ref,o in zip(refs,items):
    x=frame[ref]
    dz=-report['native_F_mount_mm'] if x['side']=='F' else -1.2-report['native_B_mount_mm']
    moved=o.translate((0,0,dz))
    assert max(abs(a-b)for a,b in zip(bounds(moved),x['b']))<.002
    col='#2B3034'if ref.startswith(('R','U','Q','D'))else '#ABA8A2' if ref.startswith('C')else'#ADB7BC'
    if ref=='U4':col='#A6AAA6'
    if ref=='LED1':col='#409441'
    if ref in ('H3','J1'):col='#E5DFC8'
    pcb.add(moved,name=ref,color=paint(col))
# Expand the actual substrate symmetrically to include soldermask and copper at the design datum.
mb=items[-1];b=mb.BoundingBox()
# Use a fused extrusion of the native board's flat face, retaining real drilled holes and slots.
flats=[o for o in mb.Faces()if o.geomType()=='PLANE' and o.BoundingBox().zlen<1.e-4]
face=max(flats,key=lambda f:f.Area())
board=cq.Solid.extrudeLinear(face.outerWire(),face.innerWires(),(0.,0.,-1.2))
board=board.translate((0,0,-board.BoundingBox().zmax))
assert board.isValid()and abs(board.Volume()-mb.Volume()*1.2/b.zlen)<.01
pcb.add(board,name='Substrate',color=paint('#296D61'))
manifest=json.loads((work/'animation/assembly.json').read_text('utf8'))
record={'native_step':sha(path),'pcb_count':len(refs),'note':'The 1.20 mm outline uses the native STEP board face and its mechanical holes and slots. Routing, copper zones and the small vias are omitted. Exporter offsets are removed from the component planes. Each solid is a reference model. Adhesive compresses at real contacts.'}
out=base/'Assembly';out.mkdir(exist_ok=True)
for v in ('thin','battery'):
    a=cq.Assembly(name='LittlePaw_Mini_'+v)
    a.add(pcb,name='PCBA')
    names=[]
    for item in manifest['parts']:
        k=item['id']
        if item['variant'] not in ('both',v)or k=='07_EdgeStand':continue
        o=get(k)
        a.add(o,name=k,color=paint(item['color']))
        names.append(k)
    f=out/(v.title()+'_M13.step')
    a.export(str(f))
    print('export',v,f.stat().st_size,flush=True)
    q=cq.importers.importStep(str(f)).val()
    g=q.isValid();dims=sizes(q)
    counts=len(q.Solids())
    assert g and counts==len(native.Solids())+len(names),(g,counts,len(native.Solids()),len(names))
    nominal=[29.65,41.0,21.75]if v=='thin'else[38.60,49.50,39.55]
    assert max(abs(d-e)for d,e in zip(nominal,dims))<.002,dims
    record[v]={'filename':f.name,'sha256':sha(f),'solid_count':counts,'dimensions_mm':dims,'valid':g,'parts':names}
    print(v,counts,dims,flush=True)
    save(qa/'Assembly_STEP.json',record)

