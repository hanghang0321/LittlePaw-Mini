"""Pack the actual tessellated assembly models and KiCad's GLB for file:// viewing.
Use 1 micron vertex quantisation, no geometric simplification. Python, NumPy, SciPy.
"""
from pathlib import Path as P
import json,numpy as np,struct,gzip,hashlib,base64
from scipy.spatial.transform import Rotation
from collections import defaultdict
import sys,os
home=P(__file__).resolve().parent
stage=home/'web'
A=home/'animation'
PCB=home.parents[1]/'04-主板工程/LittlePaw-Mini-M1.glb'
def get(p):return json.loads(p.read_text('utf-8-sig'))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def hexcolor(data):
 t=np.array(data[:3])
 s=np.where(t<=.0031308,12.92*t,1.055*t**(1/2.4)-.055)
 return '#'+''.join('%02x'%k for k in np.round(np.clip(s*255,0,255)).astype(int))
def board(pcb,t):
 data=pcb.read_bytes()
 length=struct.unpack_from('<I',data,12)[0]
 m=json.loads(data[20:20+length])
 data=memoryview(data)[28+length:]
 def acc(i):
  a=m['accessors'][i];b=m['bufferViews'][a['bufferView']];b0=b.get('byteOffset',0)+a.get('byteOffset',0)
  f=np.dtype({5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']])
  dim={'VEC3':3,'SCALAR':1}[a['type']]
  return np.ndarray((a['count'],dim),dtype=f,buffer=data,offset=b0,strides=(b.get('byteStride',f.itemsize*dim),f.itemsize))
 chunks=defaultdict(list);checked=set()
 def visit(j,mat,level=0,ref=None):
  a=m['nodes'][j];q=np.eye(4)
  if 'translation'in a:q[:3,3]=a['translation']
  if 'rotation'in a:q[:3,:3]=Rotation.from_quat(a['rotation']).as_matrix()
  assert not set(a.keys())&{'matrix','scale'}
  if level==1 and (name:=a.get('name'))in t:
   root=t[name];ref=name
   assert ref not in checked
   checked.add(name)
   # Remove KiCad's rendering offset from both exterior faces.
   z=float(q[1,3])*1000-1.154999
   assert abs(z-(.039999 if root['face']=='F'else -1.239999))<1e-5
   q[1,3]-=np.sign(z)*.000039999
  mat=mat@q
  if 'mesh'in a:
   mesh=m['meshes'][a['mesh']]
   surface='component'if ref else mesh['name'].split('_')[-1]
   for v in mesh['primitives']:
    assert v['mode']==4
    p=acc(v['attributes']['POSITION']);tri=acc(v['indices']).reshape(-1,3)
    p=(p@mat[:3,:3].T)+mat[:3,3]
    # flat vertices will be shared per material, winding retained
    chunks[(surface,v['material'])].append(p[tri])
  for k in a.get('children',[]):visit(k,mat,level+1,ref)
 mat=np.array([[1000,0,0,0],[0,0,-1000,0],[0,1000,0,-1.154999],[0,0,0,1.]])
 for i in m['scenes'][m['scene']]['nodes']:visit(i,mat)
 assert checked==set(t) and len(t)==131
 for (surface,k),frags in chunks.items():
  vs=np.concatenate(frags,axis=0)
  data=m['materials'][k]['pbrMetallicRoughness']
  rgb=hexcolor(data['baseColorFactor'])
  # Display palette. ENIG, green mask, white markings and solder.
  if surface in ['PCB','copper','pad','via','silkscreen','soldermask']:
   rgb={'PCB':'#648075','copper':'#257058','pad':'#dcb561','via':'#236451','silkscreen':'#fefff4','soldermask':'#074737'}[surface]
  yield ('PCBA',surface,rgb,vs)
def pack():
 a=get(A/'assembly.json');placements=get(home.parent/'再导出/land.json')['smt']
 buf=bytearray();records=[];fingerprints={}
 def add(k,s,c,points):
  p=np.rint(points.reshape(-1,3)*1000).astype('i4')
  pts,idx=np.unique(p,axis=0,return_inverse=True)
  idx=idx.reshape(-1,3)
  lo=pts.min(axis=0);hi=pts.max(axis=0)
  assert (hi-lo).max()<65535
  w=2 if len(pts)<65535 else 4
  for v in (pts-lo,idx):
   while len(buf)%4:buf.extend(b'\x00')
   if v is idx:offi=len(buf);buf.extend(idx.astype('<u2'if w==2 else'<u4').tobytes())
   else:offv=len(buf);buf.extend(v.astype('<u2').tobytes())
  records.append(dict(k=k,s=s,c=c,min=lo.tolist(),max=hi.tolist(),pv=offv,iv=offi,nv=len(pts),ni=int(idx.size),iw=w))
 if not any(i['id']=='08_PH_Fork'for i in a['parts']):a['parts'].append(dict(id='08_PH_Fork',name='绝缘双叉推具',file='08_PH_Fork.stl',group='tool',color='#F2A14D',variant='battery'))
 for item in a['parts']:
  p=A/item['file']
  fingerprints[p.name]=sha(p)
  b=p.read_bytes()
  dtype=np.dtype([('n','<3f4'),('v','<f4',(3,3)),('a','<u2')])
  v=np.frombuffer(b,dtype,offset=84)['v']
  assert np.isfinite(v).all()
  actual=np.array([v.min(axis=(0,1)),v.max(axis=(0,1))])
  if 'bounds_mm' not in item:item['bounds_mm']=actual.tolist()
  assert np.max(abs(actual-np.array(item['bounds_mm'])))<.035,(item['id'],actual)
  add(item['id'],item['group'],item['color'],v)
 fingerprints[PCB.name]=sha(PCB)
 gauge=home.parents[1]/'02-打印与装配/可选无电试装/09_Battery_Gauge.stl'
 v=np.frombuffer(gauge.read_bytes(),dtype,offset=84)['v'].astype('f8')
 v=v*np.array([1,-1,-1])+np.array([-4.30,-.15,-20.68])
 fingerprints[gauge.name]=sha(gauge)
 a['parts'].append(dict(id='09_Gauge',name='无电试装规',file=gauge.name,group='gauge',color='#dda95a',variant='battery',bounds_mm=[v.min(axis=(0,1)).tolist(),v.max(axis=(0,1)).tolist()]))
 add('09_Gauge','gauge','#e4a651',v)
 for k,s,c,pts in board(PCB,placements):add(k,s,c,pts)
 compressed=gzip.compress(buf,compresslevel=8,mtime=0)
 assert buf==gzip.decompress(compressed)
 def write(p,s):(stage/p).write_text(s,encoding='utf-8')
 write('models.b64',base64.b64encode(compressed).decode())
 summary=dict(parts=a['parts'],records=records,bytes=len(buf),triangles=sum(k['ni']for k in records)//3,files=fingerprints)
 write('index.json',json.dumps(summary,ensure_ascii=False,separators=(',',':')))
 print(len(records),summary['triangles'],len(buf),len(compressed),flush=True)
 print('PCB bounds',np.min([r['min']for r in records if r['k']=='PCBA'],axis=0),np.max([r['max']for r in records if r['k']=='PCBA'],axis=0))
if __name__=='__main__':pack()

