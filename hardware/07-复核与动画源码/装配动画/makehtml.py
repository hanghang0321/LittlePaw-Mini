from pathlib import Path as P
import subprocess,sys,os,json,gzip,base64,re,hashlib
here=P(__file__).resolve().parent
web=here/'web'
def read(p):return p.read_text('utf-8-sig')
def pack(obj):
 return base64.b64encode(gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode('utf8'),compresslevel=9,mtime=0)).decode('ascii')
def build(usepics):
 p=web/'index.template.html';s=read(p)
 meta=json.loads(read(web/'index.json'))
 anim=here.parent/'mech/animation' if not (here/'animation').exists() else here/'animation'
 meta['paths']=json.loads(read(anim/'Trajectories.json'))
 meta['notices']='\n\n'.join(k+'\n'+read(web/'node_modules'/k/'LICENSE')for k in ['three','fflate'])
 subprocess.run(['node','node_modules/esbuild/bin/esbuild','app.js','--bundle','--format=iife','--minify','--target=es2020','--charset=utf8','--legal-comments=none','--outfile=bundle.js'],cwd=web,check=True)
 js=read(web/'bundle.js')
 table={'/*STYLES*/':read(web/'base.css'),'__DATA__':pack(meta),'__MODELS__':read(web/'models.b64'),'__IMAGES__':pack(json.loads(read(web/'previews.json'))) if usepics else '-','/*CODE*/':js.replace('</script','<\\/script')}
 for k,v in table.items():
  assert s.count(k)==1,k
  s=s.replace(k,v)
 assert not re.search('<script[^>]+src|<img[^>]+src=.{1}http|@import ',s)
 path=here/('小爪Mini-M13-装配动画.html'if usepics else'pilot-view.html')
 path.write_text(s,encoding='utf-8',newline='\n')
 print(path.name,round(path.stat().st_size/1e6,2),'MB',hashlib.sha256(path.read_bytes()).hexdigest())
 return path
if __name__=='__main__':build('pics'in sys.argv)
