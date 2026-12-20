from pwtest import *
import hashlib
fn=here/'小爪Mini-M13-装配动画.html'
def checkFit(narrow=False):
 a=stage(True,nowebgl=True,edge=narrow,small=narrow,w=1366,h=844)
 p,log,net=a[2:]
 def go(path):
  p.goto(fn.as_uri()+'#'+path,wait_until='load')
  p.wait_for_timeout(160)
 def click(x):p.locator(x).click()
 def summary():return p.evaluate("""()=>[document.documentElement.dataset.variant,document.documentElement.dataset.mode,document.getElementById('gl').dataset.step]""")
 def read(n):return p.inner_text(n)
 try:
  assert summary()==['battery','whole','whole']
  snap(p,'landing'+str(narrow),True)
  click('#fitopen')
  assert p.locator('dialog').is_visible()and p.locator('dialog img').evaluate('e=>e.naturalWidth===1240')
  assert all(k in read('#readfit') for k in ['1.22','2.38','1.28','6.95'])
  snap(p,'fit'+str(narrow))
  for i,v,k in [(2,'12','停止装配'),(3,'11','正数'),(3,'12.11','停止装配'),(2,'','正数'),(2,'10','停止装配'),(3,'12.10','尺寸在设计'),(1,'42','停止装配'),(0,'40','−2.78')]:
   p.locator('#mm'+str(i)).fill(v);assert k in read('#readfit'),(i,read('#readfit'))
  click('#close');click('#fitopen');assert '停止装配' in read('#readfit')
  click('#refit');assert '尺寸在设计' in read('#readfit');click('#close')
  go('battery/j1');assert summary()==['battery','steps','j1'],summary()
  go('thin/whole');assert summary()==['thin','whole','whole']
  go('fit');assert p.locator('dialog').is_visible()and summary()[-1]=='gauge'
  go('thin/gasket');assert not p.locator('dialog').is_visible()and summary()[-1]=='gasket'
  assert '10.80' in read('#details')
  go('battery');click('#hold');assert p.locator('#hold').get_attribute('aria-pressed')=='true'
  click('#speed');click('#speed');click('#play')
  for k in ['inspect','gauge','cradle']:
   p.locator('html[data-playing="0"]').wait_for(state="attached", timeout=25000)
   assert summary()[-1]==k and read('#play')=='继续播放', (summary(),read('#play'))
   if k=='gauge':snap(p,'pause'+str(narrow),True)
   if k!='cradle':click('#play')
  click('#hold');click('#play');p.wait_for_timeout(100);click('#play');assert summary()[-1]=='gasket'
  go('thin/done');click('#hold');click('#play');p.locator('html[data-playing="0"]').wait_for(state="attached",timeout=23000)
  assert read('#play')=='重新播放'
  for w in [320,336,360,390,428,640,800,960,961,1000,1030,1160,1210,1281,1440,1920]:
   p.set_viewport_size({'width':w,'height':840});p.wait_for_timeout(50)
   dims=p.evaluate("""()=>['body','aside','.sectionrow','.playrow','header'].map(s=>{let e=document.querySelector(s);return [s,e.scrollWidth-e.clientWidth]})""")
   assert max(v for k,v in dims)<=1,(w,dims)
  assert not log and not net
  rec=dict(sha256=hashlib.sha256(fn.read_bytes()).hexdigest(),browser='edge'if narrow else'chrome',screen='mobile'if narrow else'desktop',features=['hold 3 and resume','hold end and replay prompt','fit calculator and 8 transitions','deep links','320 to 1920 layout'],errors=log,external=net)
  (here/('qa-fit-'+rec['screen']+'.json')).write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
  print('passed',rec,flush=True)
 finally:ending(a)
if __name__=='__main__':
 for sm in [False,True]:checkFit(sm)

