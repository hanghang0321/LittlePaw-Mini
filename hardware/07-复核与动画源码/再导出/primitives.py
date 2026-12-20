"""Read RS-274X and Excellon back into copper geometry. Independent of KiCad and of the router.
Shared CAM primitives, metric lower-left coordinates.
Requires Python 3.12, shapely, numpy, gerbonara. Positive copper, metric, no aperture macros.
"""
from pathlib import Path
import sys,json,warnings,math,itertools,collections
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box
from shapely import STRtree
from gerbonara import GerberFile,ExcellonFile
from gerbonara.utils import MM
warnings.filterwarnings('ignore',message='.*G90 header statement found after end of header.*',category=SyntaxWarning)
def xy(x,y):return x,y
def prim(p):
 k=type(p).__name__
 if k=='Circle':return Point(xy(p.x,p.y)).buffer(p.r,quad_segs=48)
 if k=='Rectangle':
  assert not p.rotation;x,y=xy(p.x,p.y)
  return box(x-p.w/2,y-p.h/2,x+p.w/2,y+p.h/2)
 if k=='ArcPoly':
  if any(p.arc_centers):p=p.approximate_arcs(.00001)
  g=Polygon([xy(x,y) for x,y in p.outline])
  return g if g.is_valid else g.buffer(0)
 if k=='Arc':
  a=math.atan2(p.y1-p.cy,p.x1-p.cx);b=math.atan2(p.y2-p.cy,p.x2-p.cx)
  r=math.hypot(p.y1-p.cy,p.x1-p.cx)
  sign=-1 if p.clockwise else 1
  sweep=(sign*(b-a))%(2*math.pi) or 2*math.pi
  count=max(48,round(sweep*math.sqrt(r/.00002)))
  return LineString([xy(p.cx+r*math.cos(a+sign*sweep*i/count),p.cy+r*math.sin(a+sign*sweep*i/count))for i in range(count+1)]).buffer(p.width/2,quad_segs=48)
 if k=='Line':return LineString([xy(p.x1,p.y1),xy(p.x2,p.y2)]).buffer(p.width/2,quad_segs=48)
 raise ValueError(k)
def get(folder,pat):
 paths=list(Path(folder).glob(pat))
 assert len(paths)==1,paths
 path=paths[0]
 f=(ExcellonFile if path.suffix=='.drl' else GerberFile).open(path)
 return [p for x in f.objects for p in x.to_primitives(unit=MM)]
def read(folder,pat):
 prims=get(folder,pat)
 assert all(p.polarity_dark for p in prims)
 return [prim(p) for p in prims]
def assemble(folder,pat):
 q=get(folder,pat)
 g=Polygon()
 for dark,group in itertools.groupby(q,key=lambda p:p.polarity_dark):
  r=sh.union_all([prim(p) for p in group])
  if dark:g=g.union(r)
  elif not g.is_empty:g=g.difference(r)
 return g
def minspace(a,b=None):
 bt=STRtree(b if b is not None else a);m=999.
 if not a:return None
 if b is None:
  for i,g in enumerate(a):
   for j in bt.query(g,predicate='dwithin',distance=min(.50,m+.00001)):
    if i<j:m=min(m,g.distance(a[j]))
 else:
  for g in a:
   j=bt.nearest(g);m=min(m,g.distance(b[j]))
 return round(m,6)
