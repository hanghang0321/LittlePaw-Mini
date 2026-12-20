from pathlib import Path as P
from playwright.sync_api import sync_playwright
import sys,os,time,json
here=P(__file__).resolve().parent
def stage(final=False,small=False,nowebgl=False,w=1400,h=877,edge=False):
 path=(here/('小爪Mini-M13-装配动画.html' if final else 'pilot-view.html')).as_uri()
 chrome='C:/Program Files/Google/Chrome/Application/chrome.exe'if not edge else 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
 args=['--no-first-run','--disable-background-networking','--disable-component-update','--disable-extensions','--disable-sync','--disable-features=Translate','--enable-unsafe-swiftshader','--use-angle=swiftshader']
 if nowebgl:args.append('--disable-webgl')
 pw=sync_playwright().start()
 b=pw.chromium.launch(executable_path=chrome,headless=True,args=args)
 p=b.new_page(viewport={'width':390 if small else w,'height':844 if small else h},has_touch=small,is_mobile=small,device_scale_factor=1,locale='zh-CN',offline=True)
 events=[];external=[]
 def report(e):events.append(str(e));print('page',str(e)[:220],flush=True)
 p.on('pageerror',report)
 p.on('console',lambda m:report(m.text)if m.type in ['warning','error']else None)
 p.on('request',lambda r:external.append(r.url[:150])if not r.url.startswith(('data:','blob:','file:'))else None)
 p.goto(path,wait_until="load",timeout=85000)
 p.locator('html[data-ready]').wait_for(state='attached',timeout=60000)
 print('loaded',p.evaluate('()=>[document.documentElement.dataset.ready,document.body.scrollWidth,document.body.scrollHeight,document.querySelector("canvas").dataset.triangles]'),flush=True)
 return pw,b,p,events,external
def ending(a):
 pw,b,p,events,external=a;b.close();pw.stop()
 print('end',len(events),external[:3],flush=True)
def snap(p,name,full=False,ms=130):
 p.wait_for_timeout(ms)
 p.screenshot(path=str(here/f'{name}.png'),full_page=full,timeout=60000)
if __name__=='__main__':
 a=stage('final'in sys.argv,'small'in sys.argv,'nowebgl'in sys.argv)
 p=a[2]
 snap(p,'test-start',True)
 if p.evaluate('document.documentElement.dataset.ready')=='3d':
  for name in ('explode','pcb','steps'):
   p.locator('[data-m='+name+']').click();snap(p,'test-'+name)
  p.locator('#play').click();p.wait_for_timeout(700);snap(p,'test-move')
  p.evaluate('document.getElementById("play").click()')
  p.set_viewport_size({'width':390,'height':844});p.locator('[data-m=whole]').click();snap(p,'test-small',True)
 ending(a)

