from pathlib import Path
import sexpdata as sex,json,hashlib,xml.etree.ElementTree as ET
pcb=Path(__file__).resolve().parents[2]/Path('04-主板工程/KiCad/LittlePaw-Mini-M1.kicad_pcb')
qa=Path(__file__).resolve().parents[2]/Path('05-工程复核/原理图复核')
M=json.loads((qa/'manifest.json').read_text('utf8'))
content=pcb.read_bytes()
p=sex.loads(content.decode('utf8'))
def pick(s,tag):
 return [x for x in s if isinstance(x,list) and str(x[0])==tag]
mapped={};refs=set();pads=0;bare=0
for fp in pick(p,'footprint'):
 ref=next(x[2] for x in pick(fp,'property') if x[1]=='Reference')
 assert ref not in refs
 refs.add(ref)
 assert M[ref]['footprint']==fp[1]
 for k in ('path','sheetname','sheetfile'):
  assert pick(fp,k)[0][1]==M[ref][k],(ref,k)
 for pd in pick(fp,'pad'):
  if not pd[1]:
   assert not pick(pd,'net')
   bare+=1
   continue
  net=pick(pd,'net')[0][1]
  pads+=1
  assert mapped.setdefault((ref,pd[1]),net)==net
xml=ET.parse(qa/'nets.xml')
target={(x.get('ref'),x.get('pin')):n.get('name') for n in xml.findall('nets/net')for x in n.findall('node')}
print('pcb sha',hashlib.sha256(content).hexdigest())
print('refs',len(refs),'pads total with nets',pads,'mech',bare,'symbols',len(M),'pins',len(mapped),'different sets',len(mapped.keys()^target.keys()),'mismatch',len(set(mapped.items())^set(target.items())))
assert refs==set(M) and mapped==target and len(mapped)==403 and len(refs)==131
print('Board vs XML exact including names, paths, sheets and footprints.')
