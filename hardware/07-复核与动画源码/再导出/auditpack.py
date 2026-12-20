"""Check the actual M1 order files and optionally compare to unframed plot files.
Example: python auditpack.py ../01-JLC ../QA/land.json result.json [raw]
"""
from pathlib import Path as P
from primitives import *
from frame80 import zipname,marks,bad,tool
from shapely.affinity import translate
import tempfile,csv,hashlib,zipfile,re
if not __debug__:raise RuntimeError('Checks require assertions')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tab(p):return list(csv.reader(p.read_text(encoding='utf-8-sig').splitlines()))
def getg(g):return [x for x in sh.get_parts(g) if x.area>1e-8]
def frames(g,b):
 lines=[LineString([(p.x1,p.y1),(p.x2,p.y2)])for p in get(g,'*.gm1')]
 shapes=sh.get_parts(sh.polygonize(lines))
 f=max(shapes,key=lambda g:g.area)
 assert f.is_valid and len(f.interiors)==4 and f.bounds==(0.,0.,80.,80.) and abs(f.length-sum(e.length for e in lines))<2e-5
 assert b.difference(f).area<.00001
 cuts=[Polygon(k)for k in f.interiors]
 assert min(c.distance(q)for c,q in itertools.combinations(cuts,2))>=4.9999
 return f
def checkorder(d,t):
 b=d/'BOM.csv';c=d/'CPL.csv'
 smt=t['smt']
 m=tab(b);cf=tab(c)
 assert m[0]==['Comment','Designator','Footprint','LCSC Part #']and cf[0]==['Designator','Mid X','Mid Y','Layer','Rotation']
 assert len(m)==48 and len(cf)==132
 bom={}
 for pn,k,pk,code in m[1:]:
  assert re.fullmatch('C[0-9]+',code)
  for r in k.split(','):
   assert r not in bom and (pn,pk,code)==tuple(smt[r][a]for a in ('mpn','pkg','code'))
   bom[r]=code
 assert len(set(bom.values()))==47
 cp={}
 for r,x,y,s,r0 in cf[1:]:
  assert r not in cp and r in bom and s=={'F':'Top','B':'Bottom'}[smt[r]['face']]
  assert math.dist([float(x),float(y)],smt[r]['pick'])<=.00001 and float(r0)==smt[r]['angle']
  cp[r]=s
 assert set(cp)==set(bom)==set(smt)
 return {'unique_codes':47,'placements':len(cp),'layers':dict(collections.Counter(cp.values())),'BOM':sha(b),'CPL':sha(c)}
def audit(d,land,dest,bare=None):
 d=P(d);f=d/zipname;t=json.loads(P(land).read_text('utf-8-sig'))
 result={'zip':sha(f),'board':t['board'],'order':checkorder(d,t)}
 print(result['order'],flush=True)
 with tempfile.TemporaryDirectory()as a:
  g=P(a)
  with zipfile.ZipFile(f)as z:
   assert z.testzip()is None and len(z.namelist())==13 and all(re.fullmatch('[a-zA-Z0-9_.-]+',k)for k in z.namelist())
   assert len(set(z.namelist()))==13
   z.extractall(g)
   result['members']={q.name:sha(q)for q in sorted(g.iterdir())}
  unit=box(28.3+1.4,25+1.4,51.7-1.4,55-1.4).buffer(1.4,quad_segs=24)
  panel=frames(g,unit)
  result['outline']=dict(bounds=panel.bounds,area_mm2=round(panel.area,5),windows=len(panel.interiors),web_mm=5)
  p=read(g,'*-PTH.drl');np=read(g,'*-NPTH.drl')
  assert len(p)==119 and len(np)==10 and all('1,4,'in s.read_text() for s in g.glob('*.drl'))
  assert minspace(p+np)>=.2499
  def expected(hs,x,y,w,h):
   pt=Point(x,y)
   v=min(hs,key=lambda a:a.centroid.distance(pt));z=v.bounds
   assert max(pt.distance(v.centroid),abs(z[2]-z[0]-w),abs(z[3]-z[1]-h))<.0008,(x,y,w,h,z)
   return v
  vias=[expected(p,x,y,.2,.2) for x,y,n in t['via']]
  other=[expected(np if not r['pin']else p,r['x'],r['y'],*r['drill'])for r in t['pads'] if r['drill']]
  tools=[expected(np,x,y,2,2)for x,y in tool]
  assert len(set(vias+tools+other))==len(p+np)==129
  result['drills']=dict(plated=len(p),via=len(vias),NPTH=len(np),min_gap=minspace(p+np))
  metals=[];trees=[];face=[]
  changed={}
  for pat in ('*.gtl','*.g1','*.g2','*.gbl','*.gts','*.gbs','*.gtp','*.gbp','*.gto','*.gbo'):
   x=assemble(g,pat)
   if bare:
    src=translate(assemble(bare,pat),xoff=-60,yoff=140)
    error=x.intersection(unit).symmetric_difference(src).area
    changed[pat]=round(error,8)
    assert error<.002,(pat,error)
   if pat in ('*.gtl','*.g1','*.g2','*.gbl'):
    assert panel.covers(x) and x.distance(panel.boundary)>.2998
    c=getg(x.intersection(unit))
    assert minspace(c)>=.0998 and minspace(np,c)>=.1998
    disposition=[]
    for z in getg(x):
     if not z.intersects(unit):disposition.append(z)
    nf=5 if pat in ('*.gtl','*.gbl')else 1
    assert len(disposition)==nf,(pat,len(disposition),[round(j.area,3)for j in disposition])
    if nf==5:
     for u,v in marks+bad:expected(disposition,u,v,1,1)
    result[pat]=dict(area=round(x.area,4),board_only_mm2=round(sum(z.area for z in c),4),to_edge=round(x.distance(panel.boundary),6),min_gap=minspace(c),npth_gap=minspace(np,c),frame_copper=nf)
    face.append(len(metals));metals+=c;trees.append(STRtree(c))
   else:
    assert x.difference(panel).area<.000001
    if pat in ('*.gts','*.gbs'):
     for u,v in marks+bad:expected(getg(x),u,v,2,2)
     assert minspace(vias,getg(x))>.221
     assert minspace(getg(x))>.09
     result[pat]=dict(web=minspace(getg(x)),via_edge=minspace(vias,getg(x)),windows=len(getg(x)))
    if pat in ('*.gtp','*.gbp'):
     mask=assemble(g,pat[:-1]+'s')
     assert x.difference(mask.buffer(.0025)).area<.0001
     result[pat]=dict(apertures=len(getg(x)),area=round(x.area,5))
    if pat in ('*.gto','*.gbo'):
     mask=assemble(g,pat[:-1]+'s')
     dd=x.distance(mask)
     assert dd>=.149,(pat,dd)
     result[pat]=dict(to_opening=round(dd,5))
   print(pat,result.get(pat),flush=True)
  if changed:result['different_from_board_mm2']=changed
  parent=list(range(len(metals)))
  def idx(i,x):
   kk=trees[i].query(x,predicate='intersects')
   assert len(kk)==1,(i,x,kk)
   return face[i]+int(kk[0])
  def root(k):
   while k!=parent[k]:parent[k]=parent[parent[k]];k=parent[k]
   return k
  ring=[]
  for v in p:
   ids=[idx(i,v.centroid)for i in range(4)]
   for k in ids[1:]:parent[root(k)]=root(ids[0])
   for k in ids:
    assert metals[k].covers(v)
    ring.append(metals[k].boundary.distance(v))
  assert min(ring)>.1198
  connected=collections.defaultdict(set);names=collections.defaultdict(set)
  for r in t['pads']:
   if not r['pin']:continue
   k=root(idx(0 if r['side']=='F'else 3,Point(r['x'],r['y'])))
   connected[r['net']].add(k);names[k].add(r['net'])
  for x,y,n in t['via']:assert names[root(idx(0,Point(x,y)))]=={n}
  assert all(len(c)==1 for c in connected.values()) and all(len(c)==1 for c in names.values())
  assert len(names)==len(connected)==121 and not set(map(root,parent))-set(names)
  result['nets']={'net_count':len(names),'physical_pads':sum(bool(r['pin']) for r in t['pads']),'opens':0,'shorts':0,'floating':0,'via_in_exposed_land':0,'min_annulus':round(min(ring),6)}
  print(result['nets'])
  P(dest).write_text(json.dumps(result,indent=2),encoding='utf8')
 return result
if __name__=='__main__':audit(*sys.argv[1:])

