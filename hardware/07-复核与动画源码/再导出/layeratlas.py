"""Reconstruct an interactive layer and assembly reference from the submitted files.
Run this file from the extracted package, pass an output .html file.
Optional --json writes the intermediate data instead. Python 3.12, Shapely and Gerbonara.
"""
from auditpack import *
from pathlib import Path
import html,sys,json,hashlib,collections,math,re
if not __debug__:raise RuntimeError('Assertions required')
src=Path(__file__).resolve().parent
base=src.parents[1]
order=base/'01-JLC'
qa=base/'05-工程复核'
stock=base/'03-采购和工艺/板上备料'
def number(x):
 s=('%.4f'%x).rstrip('0').rstrip('.')
 return s if s!='-0'else'0'
def svg(g):
 if g.is_empty:return ''
 a=g.simplify(.0018,preserve_topology=True)
 return ''.join('M'+' '.join(number(x-28.3)+','+number(55-y)for x,y in list(r.coords)[:-1])+'Z' for u in sh.get_parts(a) if isinstance(u,Polygon) for r in [u.exterior,*u.interiors])
def load(f):return json.loads(f.read_text('utf-8-sig'))
def build():
 land=load(src/'land.json')
 frame=load(base/'02-打印与装配/Case/QA/BoardFrame.json')
 assert land['board']==sha(base/'04-主板工程/KiCad/LittlePaw-Mini-M1.kicad_pcb')
 assert checkorder(order,land)['placements']==131 and len(frame)==131
 f=order/zipname
 assert sha(f)=='09bffa35ecf9c54e83f2d2b8fb674592982ac98d93225d9b8262c3a71b5bcc1f'
 inp={v.name:sha(v) for v in order.iterdir()}
 orient={a[0]:a for a in tab(stock/'贴装方向与中心.csv')[1:]}
 supplier={a[0]:[a[8],a[22],a[31],a[17]]for a in tab(stock/'贴片备料与单价.csv')[1:]}
 pins={(a[1],a[2]):a for a in tab(qa/'原理图复核/M1-pins.csv')[1:]}
 netnames=sorted({v['net']for v in land['pads']if v['pin']})
 articles=[]
 for name,k in frame.items():
  d=land['smt'][name];g=orient[name]
  x,y=d['pick']
  assert d['code']==k['code']==g[1] and d['face']==k['side'] and int(g[4])==d['angle'] and max(abs(x-28.3-float(g[5])),abs(55-y-float(g[6])))<.0001,name
  s={'r':name,'m':d['mpn'],'code':d['code'],'pkg':d['pkg'],'l':0 if d['face']=='F'else 3,'a':d['angle'],'pick':[x,y],'rect':k['fab'],'pin':g[8],'direction':g[9],'info':supplier[d['code']],'pads':[]}
  for a in land['pads']:
   if a['ref']!=name or not a['pin']:continue
   t=pins[name,a['pin']]
   assert d['code']==t[7]and a['net']==t[5]
   s['sheet']=int(t[0])+1
   s['pads'].append([a['pin'],t[3],netnames.index(a['net']),round(a['x']-28.3,5),round(55-a['y'],5),a['w'],a['h'],a['r'],a['drill']])
  assert any(p[0]==g[8]and math.dist(p[3:5],list(map(float,g[10:12])))<.001 for p in s['pads']),(name,g[8],s['pads'])
  articles.append(s)
 assert sum(len(a['pads'])for a in articles)==420 and len({(a['r'],v[0])for a in articles for v in a['pads']})==len(pins)==403
 with tempfile.TemporaryDirectory()as d:
  g=P(d)
  with zipfile.ZipFile(f)as z:
   assert z.testzip()is None and len(z.namelist())==13 and all(re.fullmatch('[a-zA-Z0-9_.-]+',k)for k in z.namelist())
   z.extractall(g)
  unit=box(28.3+1.4,25+1.4,51.7-1.4,55-1.4).buffer(1.4,quad_segs=24)
  panel=frames(g,unit)
  holes=read(g,'*-PTH.drl')+read(g,'*-NPTH.drl')
  via=[(x,y,n)for x,y,n in land['via']]
  plated=[(v['x'],v['y'],v['net'])for v in land['pads']if v['drill']and v['pin']]
  assert len(via)==115 and len(plated)==4
  copper=[];combined=set();counts=[]
  for i,pattern in enumerate(('*.gtl','*.g1','*.g2','*.gbl')):
   m=assemble(g,pattern)
   pieces=getg(m.intersection(unit));tree=STRtree(pieces)
   groups=collections.defaultdict(set)
   def match(x,y,n):
    ki=tree.query(Point(x,y),predicate='intersects')
    assert len(ki)==1
    groups[int(ki[0])].add(n)
   for x,y,n in via+plated:match(x,y,n)
   for v in land['pads']:
    if v['pin']and i==(0 if v['side']=='F'else 3):match(v['x'],v['y'],v['net'])
   assert len(pieces)==len(groups) and all(len(w)==1 for w in groups.values())
   pats=collections.defaultdict(list)
   for k,z in enumerate(pieces):
    n=next(iter(groups[k]));combined.add(n)
    pats[netnames.index(n)].append(svg(z))
   body={k:''.join(v)for k,v in pats.items()}
   rec=dict(c=body,rail=svg(m.difference(unit)))
   if i in (0,3):
    for t,e in [('mask','s'),('paste','p'),('silk','o')]:
     raw=assemble(g,'*.g'+('t'if i==0 else'b')+e)
     rec[t]=svg(raw.intersection(unit));rec[t+'Rail']=svg(raw.difference(unit))
   counts.append([len(body),len(pieces)])
   copper.append(rec)
  assert combined==set(netnames) and len(combined)==121
  output=dict(parts=articles,nets=netnames,layers=copper,pcb=svg(unit),frame=svg(panel),holes=svg(sh.union_all(holes).intersection(unit)),tool=svg(sh.union_all(holes).difference(unit)),via=[[round(x-28.3,5),round(55-y,5),netnames.index(n)]for x,y,n in via],hash=inp,counts=counts)
  print('checked',counts,len(combined),len(articles))
 return output
def pack(data,dest):
 if dest.exists():raise FileExistsError(str(dest))
 msg=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
 raw=(src/'atlas.template.html').read_text('utf-8-sig')
 assert raw.count('__PAYLOAD__')==1
 dest.write_text(raw.replace('__PAYLOAD__',msg),encoding='utf8',newline='\n')
 print(dest.name,dest.stat().st_size,sha(dest))
if __name__=='__main__':
 out=Path(sys.argv[1])
 if '--json'in sys.argv:out.write_text(json.dumps(build(),ensure_ascii=False),encoding='utf8')
 else:pack(build(),out)

