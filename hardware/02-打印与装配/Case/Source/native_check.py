"""Check independent native KiCad exports against the design and postprocessed physical assembly.
python native_check.py path/to/native.step path/to/native.glb
Do not pass the top-face-normalized full assembly as the raw input.
"""
from generate import *
from scipy.spatial.transform import Rotation as Rot
import struct
rawstep=Path(sys.argv[1]) if len(sys.argv)>1 else work/'PCB'/'LittlePaw-Mini-M1.step'
rawglb=Path(sys.argv[2]) if len(sys.argv)>2 else rawstep.with_suffix('.glb')
manifest=json.loads((qa/'BoardFrame.json').read_text('utf8'))
f=rawglb.read_bytes()
assert f[:4]==b'glTF'
n,=struct.unpack_from('<I',f,12)
nodes=json.loads(f[20:20+n])['nodes']
anchors=[nodes[t]for t in nodes[0]['children']if nodes[t]['name'] in manifest]
assert len(anchors)==len(set(x['name']for x in anchors))==len(manifest)
rot=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
top=[];bottom_parts=[];err_xy=[];err_orient=[]
for node in anchors:
    k=node['name'];model=manifest[k];x,z,y=np.array(node['translation'])*1000
    err_xy.append((abs(x-model['x'])+abs(y-model['y']),k))
    got=rot.T @ Rot.from_quat(node.get('rotation',[0.,0.,0.,1.])).as_matrix() @ rot
    expected=Rot.from_euler('z',model['angle'],degrees=True).as_matrix()
    if model['side']=='B':
        expected=Rot.from_euler('y',180,degrees=True).as_matrix() @ expected
        bottom_parts.append(z)
    else:top.append(z)
    err_orient.append((abs(got-expected).max(),k))
print('GLB anchors',len(anchors),'max delta',max(err_xy),max(err_orient),flush=True)
assert max(err_xy)[0]<.0001 and max(err_orient)[0]<.00001
assert np.ptp(top)<1.e-6 and np.ptp(bottom_parts)<1.e-6
zf=float(top[0]);zb=float(bottom_parts[0]);origin=(zf+zb+1.2)*.50;offset=(zf-zb-1.2)/2
qc={'references':len(anchors),'step_sha256':sha(rawstep),'glb_sha256':sha(rawglb),'boardframe_sha256':sha(qa/'BoardFrame.json'),
    'anchors_max_xy_l1_error_mm':round(float(max(err_xy)[0]),8),'max_orientation_matrix_error':round(float(max(err_orient)[0]),10),
    'F_rotation_B_rotation':'Side F Rz(angle), side B Ry(180)*Rz(angle). Native glTF metre Y up.',
    'native_F_mount_mm':zf,'native_B_mount_mm':zb,'subtract_native_height_mm':round(origin,8),'external_float_per_side_mm':round(offset,8)}
print('STEP read',flush=True)
shape=cq.importers.importStep(str(rawstep)).val()
assert shape.isValid()
solidlist=list(shape)
assert len(solidlist)==len(anchors)+1
qc['native_step_solids']=len(shape.Solids());qc['native_step_valid']=True
parts={};bberr=[]
for a,t in zip(anchors,solidlist[:-1]):
    k=a['name'];ref=manifest[k]
    r=t.translate((0.,0.,-origin))
    nominal=r.translate((0,0,-offset if ref['side']=='F'else offset))
    diff=max(abs(u-v) for u,v in zip(ref['b'],bounds(nominal)))
    bberr.append((diff,k));parts[k]=r
print('STEP solids',qc['native_step_solids'],'bounds vs nominal',max(bberr),flush=True)
assert max(bberr)[0]<.002
qc['native_bounds_to_nominal_after_alignment_mm']=round(max(bberr)[0],6)
parts['Substrate']=solidlist[-1].translate((0,0,-origin))
qc['substrate_mm']=bounds(parts['Substrate'])
shell=['01_UI','02_Thin','04_Carrier','05_VentDeck','06_Bay','03_Key','KeyL','07_EdgeStand','SPK_HR','SPK_membrane','SPK_dustcap','Cell','BAT_P','BAT_T','BAT_N','SPK_P','SPK_N','Seal_SPK','Strip1','Strip2']
pc=list(parts)
for k in shell:parts[k]=get(k)
# Adapters represented to mating plane only, with the actual native mount offset.
for k in ['PHR3','51021']:
    parts[k]=get(k).translate((0,0,-offset))
    shell.append(k)
bb={k:bounds(t)for k,t in parts.items()}
def sep(x,y):return max(max(x[i]-y[i+1],y[i]-x[i+1])for i in (0,2,4))
checks=[];bad=[];n=0
for a in pc:
    for b in shell:
        n+=1
        if sep(bb[a],bb[b])>.00001:continue
        d=parts[a].distance(parts[b])
        v=parts[a].intersect(parts[b]).Volume() if d<1.e-6 else 0.
        checks.append([a,b,round(d,5),round(v,8)])
        if v>.000001:bad.append(checks[-1])
qc['potential_pairs']=n;qc['native_cross_pairs']=checks;qc['hard_conflicts']=bad
qc['details']='Raw native component mounts project outward beyond nominal PCB faces. Matching plug tails follow their export offsets. Foam top gaps reported separately. Printed parts and auxiliary components keep assembly coordinates.'
print('native joints',n,len(checks),bad,flush=True)
def gap(a,b):return round(parts[a].distance(parts[b]),5)
qc['native_focus_mm']={k+' / '+m:gap(k,m) for k,m in [('U4','01_UI'),('J2','01_UI'),('H3','02_Thin'),('51021','02_Thin'),('J1','02_Thin'),('PHR3','04_Carrier'),('Key5','KeyL'),('Key4','03_Key'),('MIC1','01_UI'),('MIC2','01_UI'),('U3','SPK_HR'),('U7','SPK_HR')]}
# Conservative sectioned box sweeps. PH and speaker plug are not inserted through the same opening.
sweeps={'PHR3_pass': (rect(11.40,5.55,7.80,4.50,-36.,-7.8),['04_Carrier','05_VentDeck','SPK_P','SPK_N']),
        'PHR3_clearance_0p30':(rect(11.40,5.55,8.40,5.10,-36.,-7.8),['04_Carrier','05_VentDeck']),
        '51021_before_close': (rect(19.80,7.20,3.20,4.25,-14.,-5.90),['02_Thin','04_Carrier','05_VentDeck','SPK_HR','J1']),
        'USB_outer_mold':(box(4.60,18.8,31.95,45,-1.78,5.22),['01_UI','02_Thin','04_Carrier','05_VentDeck','06_Bay']),
        'max_box_insertion':(rect(sx,sy,20.8,16.2,spfront,0),['02_Thin','04_Carrier']),
        'cell_EOL':(box(*battery_bounds[:5],battery_bounds[4]+12.10),['05_VentDeck','04_Carrier','06_Bay','SPK_HR','J1','U4'])}
qc['sweeps_mm']={}
for k,(q,against) in sweeps.items():
    z={item:round(q.distance(parts[item]),5)for item in against}
    print(k,z,flush=True)
    qc['sweeps_mm'][k]=z
qc['sweep_scope']='Straight nominal housing sections. No free wire bending, mating force, clip stress, package tolerances or insertion tooling assumed.'
save(qa/'Native_check.json',qc)
assert not bad,bad
assert all(min(t.values())>.00001 for t in qc['sweeps_mm'].values())
print('Native placement and straight passages valid.')

