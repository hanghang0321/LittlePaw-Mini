"""把 M13 四层 Gerber 正供电铜皮离散为直流电阻网，求板内正端铜降灵敏度。
仅读本地设计数据，输出 JSON 至 stdout。未计回流、焊接、电芯、芯片及接插件。
环境 Python 3.12、numpy、scipy、shapely、gerbonara，详见配套说明。
"""
from pathlib import Path
import sys, argparse, hashlib, json, math, itertools, warnings
from zipfile import ZipFile
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
import shapely as sh
from gerbonara import GerberFile
from gerbonara.utils import MM
if not __debug__:raise RuntimeError("必须开启断言")
root=Path(__file__).resolve().parents[2]
arg=argparse.ArgumentParser(description=__doc__)
arg.add_argument('--gerber',type=Path,default=root/'01-JLC/LittlePaw-Mini-M1-Gerber.zip')
arg.add_argument('--lands',type=Path,default=root/'07-复核与动画源码/再导出/land.json')
arg.add_argument('--primitives',type=Path,default=root/'07-复核与动画源码/再导出')
opts=arg.parse_args()
assert (opts.primitives/'primitives.py').is_file(), '缺少原包中配套的 primitives.py'
sys.path.insert(0,str(opts.primitives))
from primitives import prim
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
land=json.loads(opts.lands.read_text('utf-8-sig'))
rho=1.724e-8
cu=[35,15.2,15.2,35]
dz=[0.1,1.0,0.1]
via_t=18
via_d=.20
pitches=[0.025,0.018]
config={
 'VBUS':[(src,{'U1.10':1.1, 'R15.1':5/14899, 'R19.1':(5-1.25)/20000,'U5.8':.001,'R11.1':.0005, 'R27.1':5/200000})for src in [['J2.A4/B9','J2.A9/B4'],['J2.A4/B9'],['J2.A9/B4']]],
 'BAT':[(['J1.1'],{'U1.2':1.0}),(['U1.2'],{'J1.1':.333334})],
 'SYS':[(['U1.1'],{'U2.4':3.3*.55/.80/3.25,'U7.6':.40/.70/3.25})],
 'V33':[(['U2.1'],{'U4.2':.50,'U3.1':.03,'U6.4':.010,'U8.7':.010})],
 'A30':[(['U3.5'],{'U8.22':.010,'U8.23':.010,'U6.11':.010})],
 'COLD':[(['R15.2'],{'R16.1':5/14899})],
}
def layers():
 out=[]
 with ZipFile(opts.gerber)as z:
  for ext in ['.gtl','.g1','.g2','.gbl']:
   paths=[s for s in z.namelist()if s.endswith(ext)]
   assert len(paths)==1
   f=GerberFile.from_string(z.read(paths[0]).decode('ascii'))
   portions=(p for x in f.objects for p in x.to_primitives(unit=MM))
   g=sh.Polygon()
   for dark,group in itertools.groupby(portions,key=lambda p:p.polarity_dark):
    segment=sh.union_all([prim(p)for p in group])
    g=g.union(segment)if dark else g.difference(segment)
   parts=sh.get_parts(g)
   out.append((parts,sh.STRtree(parts)))
 return out
def system(stack,net,dx):
 # 每个网络的外层焊盘、全部中间过孔横截面。自通孔连接各层节点。
 pads={}; contacts=[[]for _ in stack];ids=0; edges=[]
 for p in land['pads']:
  if p['net']!=net:continue
  layer={'F':0,'B':3}[p['side']]; r=p['ref']+'.'+p['pin']
  assert r not in pads and not p['drill'], r
  pads[r]=ids
  contacts[layer].append((ids,p['x'],p['y'],p['w']*.26,p['h']*.26))
  ids+=1
 for x,y,n in land['via']:
  if n!=net:continue
  for i in range(len(stack)):
   contacts[i].append((ids,x,y,0,0))
   if i:
    resistance=rho*(dz[i-1]*.001)/(math.pi*(via_d*.001)*(via_t*1e-6))
    edges.append((np.array([ids-1]), np.array([ids]), 1/resistance))
   ids+=1
 for k,((g,tree),points)in enumerate(zip(stack,contacts)):
  by_piece={}
  for p in points:
   idx=tree.query(sh.Point(*p[1:3]),predicate='intersects')
   assert len(idx)==1,(net,k,p,idx)
   by_piece.setdefault(int(idx[0]),[]).append(p)
  cond=cu[k]*1e-6/rho
  for m,terminals in by_piece.items():
   if len(terminals)<2:continue
   piece=g[m]
   u,v,w,h=piece.bounds
   xgrid=np.arange(u+dx*.5,w,dx)
   ygrid=np.arange(v+dx*.5,h,dx)
   x=xgrid[None,:]; y=ygrid[:,None]
   mask=sh.contains_xy(piece,x,y)
   a=np.full(mask.shape,-1,dtype=np.int32)
   for pad_id,px,py,wx,wy in terminals:
    touch=((abs(x-px)<=wx)&(abs(y-py)<=wy)if wx else ((x-px)**2+(y-py)**2<=.1**2))&mask
    assert touch.any()and (a[touch]==-1).all(),(k,net,pad_id)
    a[touch]=pad_id
   free=mask&(a==-1)
   a[free]=np.arange(ids,ids+free.sum(),dtype=np.int32)
   ids+=int(free.sum())
   for x1,x2 in [(a[1:],a[:-1]),(a[:,1:],a[:,:-1])]:
    ok=(x1>=0)&(x2>=0)&(x1!=x2)
    if ok.any():edges.append((x1[ok],x2[ok],cond))
 row=np.concatenate([e[0]for e in edges])
 col=np.concatenate([e[1]for e in edges])
 gain=np.concatenate([np.full(len(e[0]),e[2])for e in edges])
 g=sp.coo_matrix((gain,(row,col)),shape=(ids,ids)).tocsr()
 g=g+g.T
 lap=sp.diags(np.asarray(g.sum(axis=1)).ravel())-g
 num,labels=sp.csgraph.connected_components(g, directed=False)
 selected=labels[next(iter(pads.values()))]
 assert all(labels[q]==selected for q in pads.values()), (net,num,labels[:len(pads)])
 result=[]
 for src,sinks in config[net]:
  fixed=np.array([pads[q]for q in src])
  rhs=np.zeros(ids)
  for name,amps in sinks.items():rhs[pads[name]]=amps
  free=labels==selected
  free[fixed]=False
  phi=np.zeros(ids)
  phi[free]=splu(lap[free,:][:,free].tocsc(),permc_spec='MMD_AT_PLUS_A').solve(rhs[free])
  check=lap@phi-rhs
  assert np.max(abs(check[free]))<1e-7 and abs(sum(check[fixed])+sum(sinks.values()))<1e-7
  taps=list(sinks)+({'COLD':['U5.3']}.get(net,[]))
  drops={q:round(1000*float(phi[pads[q]]),7)for q in taps}
  result.append({'source':src, 'loads_A':sinks, 'drop_mV':drops,'total_copper_loss_mW':round(1000*float(rhs@phi),7)})
 return result
stack=layers()
runs=[]
for pitch in pitches:
 runs.append({'pitch_mm':pitch,'results':{n:system(stack,n,pitch)for n in config}})
print(json.dumps({'Gerber':sha(opts.gerber),'land':sha(opts.lands),'primitives':sha(opts.primitives/'primitives.py'),'model':{'rho_ohm_m':rho,'foil_um':cu,'z_mm':dz,'via_plating_um':via_t,'via_bore_mm':via_d,'pad_central_fraction_each_axis':.52},'runs':runs,'scope':'DC positive copper only. Numerical estimate, no physical test.'},indent=2,ensure_ascii=False))
