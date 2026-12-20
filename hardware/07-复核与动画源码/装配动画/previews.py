from reviewweb import *
import base64
def capture_previews():
 a=stage(w=1190,h=750)
 p=a[2]
 previews={};report={}
 try:
  for big in (True,False):
   initial='B'if big else'T'
   p.locator('[data-v='+('battery'if big else'thin')+']').click()
   tt=slots(big)
   for name in ['whole','explode','pcb',*tt]:
    s=initial+name
    if name not in tt:
     p.locator('[data-m='+name+']').click()
     samples=[0]
    elif name in ['h3','seat','j1','shut','gauge','inspect','done']:samples=[.04,.31,.59,.80,.96]
    else:samples=[.09,.46,.93]
    if name=='pcb':samples=[0,1]
    previews[s]=[]
    for t in samples:
     if name in tt:seek(p,tt,name,t)
     if name=='pcb'and t==1:p.locator('[data-c=front]').click()
     p.wait_for_timeout(55)
     image=p.evaluate("""()=>document.getElementById('gl').toDataURL('image/webp',.87).split(',')[1]""")
     size=len(base64.b64decode(image))
     assert size>2300,(s,t,size)
     previews[s].append(image)
    report[s]=p.evaluate("""()=>{const v=document.getElementById('viewport'),aside=document.querySelector('aside');return {tags:[...v.querySelectorAll('.tag')].map(t=>t.innerText),sidetrack:aside.scrollHeight-aside.clientHeight,parts:+document.querySelector('canvas').dataset.parts}}""")
    print(s,report[s]['parts'],report[s]['sidetrack'],flush=True)
    if name in ['whole','gauge','h3','seat','j1','shut']:snap(p,'view-'+s,False,280)
  (here/'web/previews.json').write_text(json.dumps(previews),encoding='utf-8')
  (here/'web/frames-info.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
  print(len(previews),sum(len(a)for a in previews.values()),sum(len(z)for a in previews.values()for z in a))
 finally:ending(a)
if __name__=='__main__':capture_previews()
