"""M13: compare idealized uniform differential outer-layer sections.
Python 3.12, NumPy and SciPy. No RF compliance or stackup guarantee.
python -B impedance.py path/to/usb_parallel.csv new-folder
Length units mm; triangular electrostatic FEM uses the right odd half at +1 V.
"""
from pathlib import Path
import sys,json,csv,math,hashlib,os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.constants import c,epsilon_0
if not __debug__: raise RuntimeError('Use normal Python')
def axis(lines,dt,s):
 a=[]
 for x,y in zip(lines,lines[1:]):
  assert y>x
  h=dt
  p=[x];q=[y]
  while q[-1]-p[-1]>2.5*h:
   p.append(p[-1]+h);q.append(q[-1]-h);h*=s
  if q[-1]-p[-1]>1.39*h:p.append((p[-1]+q[-1])*.5)
  a.extend(p+q[:0:-1])
 return np.array(a+[lines[-1]])
def mesh(x,y,flip):
 # Each rectangle is bisected on one diagonal. Deformed cells admit sloped walls.
 m,n=x.shape
 k=np.arange(m*n).reshape(m,n)
 a=k[:-1,:-1].ravel();b=a+1;d=a+n;e=d+1
 t=np.concatenate((np.stack((a,b,d),1),np.stack((b,e,d),1))) if flip else np.concatenate((np.stack((a,b,e),1),np.stack((a,e,d),1)))
 X=x.ravel()[t];Y=y.ravel()[t]
 area2=(X[:,1]-X[:,0])*(Y[:,2]-Y[:,0])-(X[:,2]-X[:,0])*(Y[:,1]-Y[:,0])
 assert area2.min()>0
 dx=X[:,[1,2,0]]-X[:,[2,0,1]]
 dy=Y[:,[1,2,0]]-Y[:,[2,0,1]]
 G=(dx[:,:,None]*dx[:,None,:]+dy[:,:,None]*dy[:,None,:])/(2*area2[:,None,None])
 return t,G
def energy(t,G,er,hi,lo):
 hi,lo=hi.ravel(),lo.ravel()
 assert not (hi&lo).any() and hi.any()and lo.any()
 U=hi*1.0;free=~(hi|lo)
 K=G*er[:,None,None];r=np.broadcast_to(t[:,:,None],G.shape).ravel()
 a=np.broadcast_to(t[:,None,:],G.shape).ravel()
 A=coo_matrix((K.ravel(),(r,a)),shape=(U.size,U.size)).tocsr()
 rhs=-(A@U)[free]
 U[free]=spsolve(A[free,:][:,free].tocsc(),rhs)
 d=A@U;V=U@d
 assert abs(d[hi].sum()-V)<2e-8 and abs(d[hi].sum()+d[lo].sum())<2e-8
 assert 0<V<1e4 and abs(d[free]).max()<1e-8
 return float(V*epsilon_0)
def plates():
 # Analytic two-layer series capacitance per metre, insulated side walls.
 x,y=np.meshgrid(np.linspace(0,2.7,32),np.r_[np.linspace(0,.10,5),np.linspace(.11,.20,10)])
 t,G=mesh(x,y,False);v=np.where(y.ravel()[t].mean(1)<.10,4.05,1.)
 E=energy(t,G,v,y>=.20,y<=0)
 err=abs(E/(epsilon_0*2.7/(.1/4.05+.10))-1)
 assert err<1e-10,err
 return err
def solve(gap=.35,w=.15,h=.0994,dk=4.05,th=.04064,side=.1405,etch=.0254,mask=.0254,cover=.01524,mk=3.8,
          density=.0025,growth=1.23,far=2.5,flip=False,boundary=False):
 assert 0<mask<th and 0<etch<w and 0<cover<gap/2
 left=gap/2;right=left+w;edge=right+side if side else 1e5
 L=[0,left-cover,left,right,right+cover]+([edge-cover,edge] if side else [])+[far]
 R=[-h,0,mask,th,th+cover,far]
 x,y=np.meshgrid(axis(L,density,growth),axis(R,density,growth))
 # Displace the substrate-normal grid so the entire copper wall and its
 # coating are conformal element boundaries. The etch reduction is a trial value.
 a=etch/2
 dx=np.interp(x,L,[0,a,a,-a,-a]+([a,a]if side else[])+[0])
 xx=x+dx*np.clip(y/th,0,1)
 tri,G=mesh(xx,y,flip)
 u=x.ravel()[tri].mean(1);v=y.ravel()[tri].mean(1)
 coat=(v<mask)|(((u>left-cover)&(u<right+cover)|(u>edge-cover))&(v<th+cover))
 dielectric=np.where(v<0,dk,np.where(coat,mk,1.0))
 metal=(y>=0)&(y<=th)
 hi=metal&(x>=left)&(x<=right)
 lo=(metal&(x>=edge))|(x==0)|(y==-h)
 if boundary:lo|=(y==far)|(x==far)
 C0=energy(tri,G,np.ones(tri.shape[0]),hi,lo)
 C1=energy(tri,G,dielectric,hi,lo)
 odd=1/(c*math.sqrt(C0*C1));signal=2*odd
 assert 1<C1/C0<=max(dk,mk)+1e-8
 return {'ohm':round(signal,4),'eff_Dk':round(C1/C0,5),'C_air_pF_m':round(C0*1e12,5),'C_odd_pF_m':round(C1*1e12,5),'vertices':x.size}
def calc(data,folder):
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
 inp=Path(data)
 with inp.open('r',encoding='utf-8-sig')as f:sections=list(csv.DictReader(f))
 assert len(sections)==9
 gaps={}
 for k in sections:
  assert float(k['plus_width'])==float(k['minus_width'])==.15
  g=float(k['gap_without_pads']);gaps[g]=gaps.get(g,0)+float(k['length'])
 checks={'series_plate_relative_error':plates(),'file_sha256':hashlib.sha256(inp.read_bytes()).hexdigest(),'runs':[]}
 for g in sorted(gaps):
  z=[solve(gap=g,**kw)for kw in ({},{'density':.00125,'growth':1.18},{'density':.0008,'growth':1.15,'flip':True},{'far':5,'boundary':True},{'far':5,'flip':True})]
  delta=max(t['ohm']for t in z)-min(t['ohm']for t in z)
  assert delta<1.,(g,delta)
  checks['runs'].append({'gap':g,'cases':['base','fine','finer_flip','far5_dirichlet','far5_flip'],'data':z,'spread_ohm':round(delta,5)})
  print('refine',g,[x['ohm']for x in z],flush=True)
 rows=[]
 tests=[('基准',{}),('薄介质',{'h':.0889}),('厚介质',{'h':.11}),('少侧铜',{'side':None}),('侧铜接近',{'side':.117}),('微蚀刻',{'etch':.001}),('外铜35',{'th':.035}),('线窄',{'w':.14}),('线宽',{'w':.16})]
 # Keep the original centrelines fixed for +/-10 um changes of finished bottom width.
 for title,x in tests:
  for g,size in sorted(gaps.items()):
   w=x.get('w',.15);b=g+(.15-w);d=x.get('side',.1405)
   if d:d+=.5*(.15-w)
   v={'gap':b,'h':x.get('h',.0994),'side':d,'th':x.get('th',.04064),'etch':x.get('etch',.0254),'w':w}
   z=solve(**v)
   rows.append(dict(test=title,nominal_gap_mm=g,total_length_mm=round(size,6),**{k:round(vv,8)if vv is not None else ''for k,vv in v.items()},**z))
  print(title,[s['ohm']for s in rows[-len(gaps):]],flush=True)
 with (folder/'impedance.csv').open('w',encoding='utf-8-sig',newline='')as f:
  table=csv.DictWriter(f,fieldnames=list(rows[0]));table.writeheader();table.writerows(rows)
 (folder/'convergence.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
if __name__=='__main__':calc(*sys.argv[1:])

