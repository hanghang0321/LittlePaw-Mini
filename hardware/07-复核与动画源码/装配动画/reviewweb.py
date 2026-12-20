from pwtest import *
import re
def slots(big):
 text=(here/'web/guide.js').read_text('utf-8-sig')
 sec=dict((k,float(t))for k,t in re.findall(r'(\w+):\{title:[^,]*,sec:([\d.]+),',text))
 ks=['inspect',*(['gauge','cradle']if big else['thin']),'gasket','h3','seat','mics','keys','cover']+(['batt','j1','shut']if big else ['stand'])+['done']
 total=sum(sec[k]for k in ks)
 out={};start=0
 for k in ks:
  out[k]=(start,sec[k],total);start+=sec[k]
 return out
def seek(p,tt,k,t):
 start,duration,total=tt[k];x=int(round((start+t*duration)/total*1000))
 p.evaluate('(v)=>{let r=document.getElementById("scrub");r.value=v;r.dispatchEvent(new Event("input",{bubbles:true}))}',x)
 p.wait_for_function('k=>document.querySelector("canvas").dataset.step===k',arg=k,timeout=6000)
def capture():
 a=stage(w=1336,h=790)
 p=a[2];tt=slots(True);pics=[];base=here/'shot';base.mkdir(exist_ok=True)
 samples=[('whole',0),('gauge',.47),('cradle',.27),('gasket',.43),('h3',.12),('h3',.84),('seat',.27),('seat',.58),('mics',.33),('keys',.33),('cover',.38),('batt',.24),('j1',.21),('j1',.65),('shut',.42),('done',.78)]
 try:
  for k,t in samples:
   if k!='whole':seek(p,tt,k,t)
   p.wait_for_timeout(190)
   im=base/(k+str(int(t*100))+'.png')
   p.locator('#viewport').screenshot(path=str(im))
   s=p.evaluate('()=>[document.querySelector("aside").scrollHeight-document.querySelector("aside").clientHeight,document.querySelector("#viewport").clientHeight]')
   print(k,t,s,flush=True);pics.append(im.name)
  (base/'index.html').write_text('<style>body{background:#eee;display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin:0}img{width:100%}</style>'+''.join('<img src="'+x+'">'for x in pics),'utf8')
  p.goto((base/'index.html').as_uri())
  p.set_viewport_size({'width':1200,'height':610})
  snap(p,'review1',True)
 finally:ending(a)
if __name__=='__main__':capture()

