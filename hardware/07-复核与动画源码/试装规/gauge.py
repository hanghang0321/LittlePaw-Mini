"""Mechanical fit gauge for the Mini M1 battery option; not a component to install.
Run with Python 3.12, cadquery 2.8 and trimesh. Dimensions in mm.
"""
from pathlib import Path as P
import cadquery as cq
import trimesh as tm
import numpy as np
import json,hashlib,sys,subprocess,tempfile,re
H=12.10
PAD=.42
def block(x,y,w,d,z,h,rd=0):
 s=cq.Workplane('XY').box(w,d,h,centered=(True,True,False)).translate((x,y,z))
 if rd:s=s.edges('|Z').fillet(rd)
 return s.val()
def base():
 s=block(16,19.5,32,39,0,H,.22)
 # Full-height rails match the actual two 6 x 28 adhesive locations.
 for x in (8.8,23.2):s=s.fuse(block(x,20.15,6,28,H,PAD))
 # Through windows keep the test piece light and make removal easy.
 for x,w in [(3.64,3.25),(16,7.52),(28.36,3.25)]:
  s=s.cut(block(x,19.5,w,30.4,-1,H+2,min(w/2-.05,1.9)))
 # Three tactile grooves mark the end facing the lead exit at the antenna.
 for x in (13.70,15.70,17.70):s=s.cut(block(x,.55,1.0,2.18,-1,H+2))
 s=s.clean()
 assert s.isValid()and len(s.Solids())==1
 return s
def analyze(out,case=None,sl=None):
 out=P(out);out.mkdir(parents=True,exist_ok=True)
 s=base()
 step=out/'09_Battery_Gauge.step';stl=out/'09_Battery_Gauge.stl'
 cq.exporters.export(s,str(step))
 s.exportStl(str(stl),tolerance=.01,angularTolerance=.08,relative=False)
 mesh=tm.load_mesh(stl)
 dims=[32.,39.,12.52]
 assert mesh.is_volume and mesh.is_watertight and len(mesh.split())==1
 assert np.allclose(dims,mesh.extents,atol=.0001)
 rd=cq.importers.importStep(str(step)).val()
 assert rd.isValid()and abs(rd.Volume()-s.Volume())<1e-3
 result={'dimensions_mm':dims,'solid_volume_mm3':round(s.Volume(),3),'triangles':len(mesh.faces),'closed_manifold':True,'step_roundtrip':True,'stl_sha256':hashlib.sha256(stl.read_bytes()).hexdigest()}
 if case:
  c=P(case)/'STEP';ss=s.rotate((0,0,0),(1,0,0),180).translate((-4.30,-.15,-20.68))
  g={}
  for part in ['04_Carrier','05_VentDeck','06_Bay']:
   body=cq.importers.importStep(str(c/(part+'.step'))).val()
   bb=body.BoundingBox()
   print(part,[round(z,3)for z in (bb.xmin,bb.ymin,bb.zmin,bb.xmax,bb.ymax,bb.zmax)],flush=True)
   v=sum(x.Volume()for x in ss.intersect(body).Solids());gap=round(ss.distance(body),5)
   g[part]=dict(intersection_mm3=v,distance_mm=gap)
   print(g[part],flush=True)
   assert abs(v)<1e-5
  assert abs(g['06_Bay']['distance_mm'])<.0001 and abs(g['05_VentDeck']['distance_mm']-1.28)<.01
  result['fitted']=g
 if sl:
  with tempfile.TemporaryDirectory()as td:
   d=P(td)
   gc=d/'dummy.gcode'
   args=['--no-binary-gcode','--export-gcode','--threads','2','--center','100,100','--nozzle-diameter','.4','--filament-diameter','1.75','--layer-height','.14','--first-layer-height','.20','--perimeter-generator','arachne','--perimeters','3','--top-solid-layers','5','--bottom-solid-layers','5','--skirts','0','--fill-density','18%','--fill-pattern','rectilinear','--no-support-material']
   pr=subprocess.run([str(sl),'--datadir',str(d/'user'),*args,'--output',str(gc),str(stl.resolve())],capture_output=True)
   print((pr.stdout+pr.stderr).decode('utf8','replace')[-190:])
   pr.check_returncode()
   text=gc.read_text('utf-8','replace')
   heights=list(map(float,re.findall(r'^;Z:(\d+(?:\.\d+)?)',text,re.M)))
   assert len(heights)==89 and abs(heights[-1]-12.52)<.001 and abs(heights[-4]-12.10)<.001
   result['slicer']={'layers':len(heights),'z_base_mm':heights[-4],'z_end_mm':heights[-1],'arguments':args}
 (out/'Fit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
 print(result,flush=True)
if __name__=='__main__':analyze(*sys.argv[1:])

