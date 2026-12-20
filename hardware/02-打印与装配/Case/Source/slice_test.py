"""Headless slicing smoke test. G-code is temporary, never a delivery for an unspecified printer."""
from pathlib import Path
import sys,os,re,subprocess,json,hashlib,math
import numpy as np
import cv2
cv2.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
sl=Path(sys.argv[1]).resolve()if len(sys.argv)>1 else root.parents[2]/'work/pslice/PrusaSlicer-2.9.8/prusa-slicer-console.exe'
work=root.parent/'scratch/slicing';work.mkdir(exist_ok=True,parents=True)
out=root/'QA'/'Slice_check.json'
args=['--no-binary-gcode','--export-gcode','--threads','2','--center','100,100','--nozzle-diameter','0.4','--filament-diameter','1.75','--layer-height','0.12','--first-layer-height','0.20','--perimeter-generator','arachne','--perimeters','3','--top-solid-layers','7','--bottom-solid-layers','7','--skirts','0','--fill-density','30%','--fill-pattern','rectilinear','--no-support-material','--use-relative-e-distances']
def read_gcode(txt):
 # Relative E. Model-only, no brim or support; centerline raster check at 0.0625 mm.
 x=y=0.
 k=16;lb=72;size=56*k
 def pt(x,y):return int(round((x-lb)*k)),int(round((y-lb)*k))
 def fresh():return np.zeros((size,size),dtype=np.uint8)
 def starts(prev,cur):
  a,b,c,d=cv2.connectedComponentsWithStats(cur,connectivity=8)
  # Radius 3.5 pixels approximates the 0.4 mm nozzle. Allow additional 0.0625 mm for quantisation.
  touch=cv2.dilate(prev,np.ones((3,3),np.uint8))
  over=np.unique(b[(touch>0)&(cur>0)])
  return [int(c[i,4]) for i in range(1,a)if i not in over]
 prev=None;h=[];nseg=[];suspended=[];bridge=0;maxrad=0
 for i,v in enumerate(re.split(r';LAYER_CHANGE\s*',txt)[1:]):
  z=float(re.search(r';Z:([.\d]+)',v)[1]);h.append(z);cur=fresh();segs=0
  if ';TYPE:Bridge infill' in v:bridge+=1
  for line in re.findall(r'^(?:G0|G1|G92) [^;\n]+',v,flags=re.M):
   if not('X'in line or 'Y'in line):continue
   coords={a:float(b) for a,b in re.findall(r'([XYE])([-.\d]+)',line)}
   x2=coords.get('X',x);y2=coords.get('Y',y)
   if coords.get('E',0)>0:
    segs+=1
    assert lb<x<size/k+lb and lb<y<size/k+lb,(x,y)
    cv2.line(cur,pt(x,y),pt(x2,y2),255,6)
   x=x2;y=y2
  nseg.append(segs)
  if prev is not None:
   new=starts(prev,cur)
   if new:suspended.append([z,new])
  prev=cur
 return {'layer_count':len(h),'min_extrusion_moves':min(nseg),'final_z_mm':h[-1],
  'bridge_infill_layers':bridge,'island_screen':suspended,'filament_mm':float(re.search(r'^; filament used \[mm\] = ([\d.]+)',txt,re.M)[1])}
result={'engine':'PrusaSlicer 2.9.8','check':'0.0625 mm raster of extruded centerlines. Radius 3 px with one pixel connection tolerance, whole-layer islands only. No printer-specific gcode is supplied.','arguments':args,'parts':{}}
for p in sorted((root/'Print').glob('*.stl'))+sorted((root/'Optional').glob('*.stl'))+sorted((root/'Tools').glob('*.stl')):
 g=work/(p.stem+'.gcode');log=work/(p.stem+'.log')
 cmd=[str(sl),'--datadir',str(work/'user'),*args,'--output',str(g),str(p)]
 proc=subprocess.run(cmd,capture_output=True,cwd=work)
 log.write_bytes(proc.stdout+proc.stderr)
 msg=log.read_text('utf8',errors='replace')
 if proc.returncode:print(msg[-430:]);proc.check_returncode()
 txt=g.read_text('utf8',errors='replace');assert 'M83'in txt
 rep=read_gcode(txt)
 rep['stl_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 rep['warnings']=[s for s in msg.splitlines()if re.search(r'warn|error|floating|repair|non-manifold|empty|fail',s,re.I)]
 result['parts'][p.stem]=rep;out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 print(p.name,rep['layer_count'],rep['final_z_mm'],rep['min_extrusion_moves'],'islands',len(rep['island_screen']),rep['warnings'][:1],flush=True)
 assert rep['min_extrusion_moves']>0
assert len(result['parts'])==8

