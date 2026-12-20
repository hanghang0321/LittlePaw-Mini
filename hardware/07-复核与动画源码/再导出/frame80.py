"""LittlePaw Mini M1, 80 x 80 single-up SMT carrier. Python 3.12 + Shapely 2.
Converts metric 4.6 absolute KiCad Gerbers and decimal drill to one lower-left datum.
No network. No machine code. Feed only the M1 board; do not rescale the exports.
"""
from pathlib import Path
import sys,os,zipfile,re,json,hashlib,math,itertools
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box
if not __debug__:raise RuntimeError('Assertions are required')
prefix='LittlePaw-Mini-M1-'
zipname=prefix+'Gerber.zip'
# All numbers in this file are mm, +X right, +Y up for top view.
marks=[(11,75),(69,75),(16,5)]
bad=[(14.0,62.50)]
tool=[(4.5,75),(75.5,75),(75.5,5),(4.5,10)]
tabs=[(x,55-y)for x in (28.3,51.7) for y in (7.2,14.7)]
def decimal(t):return round(float(t),6)
def xy(p):return tuple(map(decimal,p))
def ring(poly):return [xy(a)for a in poly.exterior.coords]
def gxy(p):return 'X%dY%d'%(round(p[0]*1e6),round(p[1]*1e6))
def path(points):
 return ''.join(gxy(p)+('D02*\n'if i==0 else'D01*\n')for i,p in enumerate(points))
def fill(poly):
 assert poly.is_valid and not poly.interiors
 return 'G36*\n'+path(ring(poly))+'G37*\n'
def flash(points):return ''.join(gxy(p)+'D03*\n'for p in points)
def contours(unit):
 outer=box(2,2,78,78).buffer(2,quad_segs=32)
 blank=box(25.70,21.35,54.30,64.40)
 ties=[box(x-3.6,y-2.50,x+3.6,y+2.50)for x,y in tabs]
 parts=sh.get_parts(blank.difference(sh.union_all([unit,*ties])))
 assert len(parts)==4
 cut=[]
 for f in parts:
  # 1.0 mm end fillets. Preserve the exact single-board outline.
  g=f.buffer(-1,quad_segs=32).buffer(1,quad_segs=32).intersection(f)
  k=g.simplify(.0005).difference(unit)
  assert k.geom_type=='Polygon'and not k.interiors
  q=Polygon(ring(k))
  assert q.is_valid
  cut.append(q)
 result=Polygon(ring(outer),[ring(k)for k in cut])
 assert result.is_valid and unit.difference(result).area<.00001
 assert min(t.distance(v) for t,v in itertools.combinations(cut,2))>4.999
 assert min(k.distance(outer.exterior) for k in cut)>=15.59
 return outer,cut
def shift(s,drill=False):
 def step(m):
  if not drill:return 'X%dY%d'%(int(m[1])-60000000,int(m[2])+140000000)
  return 'X%.3fY%.3f'%(float(m[1])-60,float(m[2])+140)
 result=[]
 for line in s.splitlines():
  if line.startswith('X'):
   t,n=re.subn(r'X(-?[0-9.]+)Y(-?[0-9.]+)',step,line)
   assert n==line.count('X')==line.count('Y') and n in [1,2]
   assert 'X-'not in t and 'Y-'not in t
   line=t
  elif not line.startswith(('G04','%',';')):assert not re.search('[XY]-?[0-9]',line),line
  result.append(line)
 return '\n'.join(result)+'\n'
def outline(s):
 lines=[];k=None
 for x,y,d in re.findall(r'^X(\d+)Y(\d+)D0([12])\*',s,re.M):
  pt=int(x)*1e-6,int(y)*1e-6
  if d=='1':lines.append(LineString([k,pt]))
  k=pt
 p=sh.get_parts(sh.polygonize(lines))
 assert len(p)==1 and p[0].is_valid and abs(p[0].length-sum(t.length for t in lines))<.00001
 unit=p[0]
 assert xy(unit.bounds[:2])==(28.3,25) and xy(unit.bounds[2:])==(51.7,55)
 return unit
def aperture(s,diams):
 assert 'G04 APERTURE END LIST*'in s and s.rstrip().endswith('M02*')
 additive=''
 for d,a in diams:
  assert f'%ADD{d}'not in s
  additive+=f'%ADD{d}C,{a:.6f}*%\n'
 return s.replace('G04 APERTURE END LIST*',additive+'G04 APERTURE END LIST*').split('M02*')[0]+'%LPD*%\nG01*\n'
def balance(outer):
 a=outer.buffer(-.70)
 # RF relief covers the projected antenna plus >15 mm, even if powered in frame.
 relief=sh.union_all([box(15.35,39.20,64.65,76.98),box(24.7,20.35,55.3,43)])
 outerpieces=[box(0,0,80,20.35),box(0,20.35,40,76.98),box(40,20.35,80,76.98),box(0,76.98,80,80)]
 polys=[]
 for q in outerpieces:
  el=a.intersection(q).difference(relief)
  for p in sh.get_parts(el):
   if p.area>.01:polys.append(p)
 assert len(polys)==4
 assert sh.union_all(polys).symmetric_difference(a.difference(relief)).area<1e-5
 return ''.join(fill(p)for p in polys)
def generate(bare):
 f={p.name:p for p in Path(bare).glob(prefix+'*')if p.suffix not in ('.gbrjob',)}
 assert len(f)==13,f
 def wrap(fn):
  p=f[fn];return shift(p.read_text(encoding='ascii'),p.suffix=='.drl')
 unit=outline(wrap(prefix+'Edge_Cuts.gm1'))
 outer,cuts=contours(unit)
 out={}
 for file in sorted(f):
  src=f[file];ext=src.suffix
  s=wrap(file)
  if ext=='.gm1':
   assert '\nD10*\n'in s
   s=s.split('\nD10*\n')[0]+'\nD10*\nG04 R2 80MM FRAME. FOUR SOLID 5MM BRIDGES. ROUTE AFTER SMT.*\n'
   s+=''.join(path(ring(z))for z in [outer,*cuts])+'M02*\n'
  if file.endswith('-NPTH.drl'):
   assert 'T3'not in s and '\n%\n'in s
   s=s.replace('\n%\n','\n; #@! TA.AperFunction,NonPlated,NPTH,ToolingDrill\nT3C2.000\n%\n').split('M30')[0]+'T3\n'
   s+=''.join('X%.3fY%.3f\n'%k for k in tool)+'M30\n'
  if ext in ('.gtl','.gbl','.g1','.g2'):
   s=aperture(s,[(201,1.),(202,7.2),(203,3.8)])
   s+='G04 ISOLATED BALANCE ON THE CARRIER ONLY*\nD201*\n'+balance(outer)
   s+='%LPC*%\nD202*\n'+flash(marks+bad)+'D203*\n'+flash(tool)+'%LPD*%\n'
   if ext in ('.gtl','.gbl'):s+='G04 THREE FIDUCIALS AND ONE UNIT REJECT MARK*\nD201*\n'+flash(marks+bad)
   s+='M02*\n'
  if ext in ('.gts','.gbs'):
   s=aperture(s,[(201,2.0)])+'D201*\n'+flash(marks+bad)+'M02*\n'
  if ext in ('.gto','.gbo'):
   from panel_letters import artwork
   s=aperture(s,[(204,.228),(205,.32)])+artwork(ext=='.gbo',path)+'M02*\n'
  nm=file.replace(prefix,'M1-')
  out[nm]=s.encode('ascii')
 return out,unit,outer,cuts
def make(bare,dest):
 out,unit,outer,cuts=generate(bare)
 dest=Path(dest)
 dest.mkdir(exist_ok=True,parents=True)
 file=dest/zipname
 with zipfile.ZipFile(file,'w')as f:
  for name,body in sorted(out.items()):
   info=zipfile.ZipInfo(name,date_time=(2026,12,19,0,0,0))
   info.compress_type=zipfile.ZIP_DEFLATED
   f.writestr(info,body)
 with zipfile.ZipFile(file)as f:
  assert f.testzip()is None and len(f.namelist())==13
  assert out=={n:f.read(n)for n in f.namelist()}
 print(file.name,hashlib.sha256(file.read_bytes()).hexdigest())
 return file
if __name__=='__main__':make(*sys.argv[1:])

