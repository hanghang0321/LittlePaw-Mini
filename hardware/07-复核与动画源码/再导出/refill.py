"""Offline validation of the as-supplied Mini M1, using KiCad CLI on an isolated copy.
Run python -B refill.py <kicad-cli> <KiCad folder> <order folder> <new output>.
Only the release's three original supplier files are production inputs.
"""
from pathlib import Path as P
import sys,os,zipfile,shutil,json,hashlib,subprocess,re,collections
import xml.etree.ElementTree as ET
from frame80 import generate,zipname
from auditpack import audit
if not __debug__:raise RuntimeError('Assertions required')
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def summary(path):return {k:len(v)for k,v in read(path).items()if k in ('violations','schematic_parity','ignored_checks','unconnected_items')}
def normalize(blob):
 return [s for s in blob.decode('ascii').splitlines()if not s.startswith(('G04',';'))]
def main(cli,cad,order,workspace):
 cli=P(cli).resolve();cad=P(cad).resolve();order=P(order).resolve();w=P(workspace).resolve()
 if any(w.is_relative_to(q)for q in (cad,order)):raise RuntimeError('Output must be separate')
 w.mkdir(parents=True,exist_ok=False)
 env=os.environ.copy()
 env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
 if os.name=='nt':
  f=w/'fonts.conf';f.write_text('<fontconfig><dir>C:/Windows/Fonts</dir><cachedir>'+str((w/'font_cache').as_posix()).replace('&','&amp;')+'</cachedir></fontconfig>',encoding='utf-8')
  env['FONTCONFIG_FILE']=str(f);env['FONTCONFIG_PATH']=str(w)
 target=w/'KiCad'
 shutil.copytree(cad,target,ignore=shutil.ignore_patterns('*.kicad_prl','*.lck','*.bak','*backups*'))
 def call(*a):
  x=subprocess.run([str(cli),*map(str,a)],cwd=target,env=env,capture_output=True)
  s=(x.stdout+x.stderr).decode('utf-8','replace')
  if x.returncode:print(s[-420:])
  x.check_returncode()
  return s
 m='LittlePaw-Mini-M1';pcb=m+'.kicad_pcb';sch=m+'.kicad_sch'
 src=P(__file__).resolve().parent;data=read(src/'land.json')
 assert sha(target/pcb)==sha(cad/pcb)==data['board']
 report={'board':sha(cad/pcb),'cli':call('version').splitlines()[0],'drc':{}}
 for name,args in [('as_received',[]),('refilled',['--refill-zones','--save-board']),('reopened',[])]:
  call('pcb','drc',*args,'--schematic-parity','--all-track-errors','--severity-all','--format','json','-o','../'+name+'.json',pcb)
  z=summary(w/(name+'.json'))
  print(name,z,flush=True);assert set(z)=={'ignored_checks','violations','unconnected_items','schematic_parity'}and not any(z.values())
  report['drc'][name]=z
 def erc():
  call('sch','erc','--format','json','--severity-all','-o','../erc.json',sch)
  a=read(w/'erc.json')
  return [u for h in a['sheets']for u in h['violations']],a['ignored_checks'],len(a['sheets'])
 e,ign,c=erc()
 report['erc']=dict(sheets=c,violations=len(e),builtin_disabled=[v['key']for v in ign])
 assert not e and c==9
 print('erc',report['erc'],flush=True)
 call('sch','export','netlist','--format','kicadxml','-o','../ordered.xml',sch)
 a=ET.parse(w/'ordered.xml')
 nets={(x.get('ref'),x.get('pin')):v.get('name')for v in a.findall('nets/net')for x in v.findall('node')}
 want={(p['ref'],p['pin']):p['net']for p in data['pads']if p['pin']}
 assert nets==want and len(nets)==403
 for comp in a.findall('components/comp'):
  ref=comp.get('ref');value=comp.findtext(".//field[@name='LCSC']")
  assert value==data['smt'][ref]['code'],(ref,value)
 report['symbols']=len(a.findall('components/comp'))
 report['symbol_pins']=len(nets)
 assert report['symbols']==131
 export=['pcb','export'];op=['-o','../fresh/',pcb]
 call(*export,'ipcd356','-o','../Mini-D356.net',pcb)
 assert (w/'Mini-D356.net').read_bytes()==(src/'Mini-D356.net').read_bytes()
 layers='F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts,F.Paste,B.Paste'
 call(*export,'gerbers','--layers',layers,'--precision','6','--no-x2','--no-netlist','--disable-aperture-macros','--subtract-soldermask',*op)
 call(*export,'drill','--excellon-separate-th','--excellon-zeros-format','decimal','--excellon-oval-format','alternate','--excellon-units','mm','--drill-origin','absolute',*op)
 cam=w/'fresh'
 files,*_=generate(cam)
 with zipfile.ZipFile(order/zipname)as f:
  assert set(files)==set(f.namelist())
  different=[k for k,v in files.items()if normalize(f.read(k))!=normalize(v)]
  assert set(different).issubset({'M1-F_Cu.gtl','M1-In1_Cu.g1','M1-In2_Cu.g2','M1-B_Cu.gbl'}),different
 print('serialization changes ignoring headers',different,flush=True)
 report['non_header_sequence_changes']=different
 report['IPC_D356A_reexport_matches']=True
 result=audit(order,src/'land.json',w/'cam.json',cam)
 report.update(cam=result)
 # Evaluate additionally disabled-by-default schematic checks in this scratch copy only.
 pr=target/(m+'.kicad_pro')
 extra=read(pr)
 extra['erc']={'rule_severities':{t['key']:'warning'for t in ign}}
 pr.write_text(json.dumps(extra,indent=2,ensure_ascii=False),encoding='utf8')
 shutil.copy2(w/'erc.json',w/'erc-default.json')
 e,ign,c=erc()
 report['erc_additional']={'ignored':[t['key']for t in ign],'types':dict(collections.Counter(t['type']for t in e))}
 print('extra checks',report['erc_additional'],flush=True)
 (w/'replot.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main(*sys.argv[1:])

