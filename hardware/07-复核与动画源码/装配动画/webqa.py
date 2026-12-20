from reviewweb import *
import hashlib
file=here/'小爪Mini-M13-装配动画.html'
def run(edge=False,small=False,compat=False,through=True):
 title=('Edge'if edge else'Chrome')+('-touch'if small else'-desktop')+('-compat'if compat else'-webgl')
 print(title,flush=True)
 a=stage(final=True,small=small,nowebgl=compat,w=1280,h=797,edge=edge)
 _,b,p,notes,out=a
 err=[]
 p.on('pageerror',lambda e:err.append(str(e)))
 p.set_default_timeout(30000)
 def click(s):
  if small:p.locator(s).tap()
  else:p.locator(s).click()
 def view():return p.evaluate("""()=>{let d=document.documentElement,c=document.querySelector('#gl'),f=document.querySelector('#fallback img');return {...d.dataset,step:c.dataset.step,width:d.scrollWidth-innerWidth,parts:c.dataset.parts,tri:c.dataset.triangles,slider:document.getElementById("scrub").value, key:f.parentElement.dataset.key}}""")
 def check(k):
  u=view();assert u['step']==k and u['width']<=1 and u['playing']=='0',u
  if compat:p.wait_for_function('document.querySelector("#fallback img").naturalWidth>20 && document.querySelector("#fallback img").complete')
  else:assert int(u['parts'])>=1 and int(u['tri'])>400000,u
 result={'engine':b.version,'cases':[],'viewport':p.viewport_size}
 try:
  assert view()['ready']==('compat'if compat else'3d'),view()
  check('whole')
  snap(p,'verify-'+title,True)
  click('#about');assert p.locator('#notices').count()==1;click('#close')
  click('#parts');assert 'C51889623'in p.inner_text('#sheetcontent');click('#close')
  click('#expand');assert 'big'in p.locator("body").get_attribute('class');click('#expand')
  click('[data-m=explode]');check('explode')
  click('[data-m=pcb]');check('pcb')
  if compat:assert view()['key']=='Bpcb:0'
  click('[data-c=front]');check('pcb')
  if compat:assert view()['key']=='Bpcb:1'
  click('[data-c=rear]')
  click('[data-m=whole]')
  if not compat:
   for k in ['tags','xray','home','tags']:click('#'+k)
   if not small:
    for k in ['in','out','home']:click('#'+k)
    click('#play');p.wait_for_timeout(440)
    rect=p.locator('#gl').bounding_box();x,y=[int(rect[a]+rect[b]*.5)for a,b in [('x','width'),('y','height')]]
    p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+80,y-70,steps=4);p.mouse.up()
    assert view()['playing']=='0',view()
    p.mouse.wheel(0,-90);click('#home')
  if small:
   p.set_viewport_size({'width':325,'height':730});p.wait_for_timeout(130)
   assert view()['width']<=1,view();snap(p,'verify-325-'+title,True)
   p.set_viewport_size({'width':390,'height':844})
  click('#speed');click('#speed');assert p.inner_text('#speed')=='2×'
  for big in (True,False):
   mode='battery'if big else'thin'
   click('[data-v='+mode+']')
   tt=slots(big);check('whole')
   click('#directory');assert p.locator('button[data-step]').count()==len(tt)
   click('[data-step="1"]');check(list(tt)[1])
   click('#prev');check('inspect');click('#next');check(list(tt)[1])
   click('#play');p.wait_for_timeout(450);click('#play');assert view()['playing']=='0'
   for k in tt:
    seek(p,tt,k,.55);check(k)
   click('#restart');p.wait_for_timeout(180)
   r=p.locator('#scrub');r.scroll_into_view_if_needed();bb=r.bounding_box()
   x=bb['x']+bb['width']*.65;y=bb['y']+bb['height']/2
   if small:p.touchscreen.tap(x,y)
   else:p.mouse.click(x,y)
   u=view();assert u['playing']=='0'and 590<int(u['slider'])<705,u
   case={'model':mode,'seek':list(tt),'scrub':u['slider'],'steps':len(tt)}
   if through:
    p.evaluate("""()=>{window.moments=[];window.obs=new MutationObserver(()=>{let k=document.querySelector('#gl').dataset.step;if(k!==window.moments.at(-1))window.moments.push(k)});obs.observe(document.querySelector('#gl'),{attributes:true,attributeFilter:['data-step']})}""")
    start=time.time()
    click('#restart')
    p.locator('#play[data-play="重新播放"]').wait_for(state="visible",timeout=260000)
    case['played']=p.evaluate('()=>{obs.disconnect();return window.moments}')
    check('done');case['elapsed_s']=round(time.time()-start,2)
    assert case['played']==list(tt),case
    click('#play');assert view()['playing']=='1'
    click('#play');check('inspect')
   result['cases'].append(case)
   print('checked',case,flush=True)
  unexpected=[v for v in notes if not any(t in v for t in ['GPU stall due to ReadPixels','this message will no longer repeat'])]
  assert not err and not out and not unexpected,(err,out,unexpected)
  result.update({'network':out,'unexpected':unexpected,'diagnostics_software_gpu_readpixels':len(notes)})
  record={'file':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'test':title,**result}
  (here/('qa-'+title+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
 finally:ending(a)
if __name__=='__main__':
 for arg in sys.argv[1:]or['1','2','3']:
  run(*{'1':(False,False,False,True),'2':(True,True,False,False),'3':(True,False,True,True),'4':(False,True,True,False),'5':(True,False,False,True)}[arg])

