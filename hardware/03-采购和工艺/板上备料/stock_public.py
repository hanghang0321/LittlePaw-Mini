"""Public product sheet audit. No uploads or login, never executes third-party JS.
Usage: python -B stock_public.py --bom BOM.csv --online --boards 5 --out report
       python -B stock_public.py --codes C19725033 C5219190 --online
Dependencies: requests and lxml. Browser product pages may be stale or blocked.
"""
import argparse,csv,hashlib,json,math,re,time,sys,os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from pathlib import Path
from collections import defaultdict
import requests
from lxml import html
ROOT=Path(__file__).resolve().parent
S=ROOT/'sources'
T=timezone(timedelta(hours=8))
def stamp(t=None):return datetime.fromtimestamp(time.time() if t is None else t,T).isoformat(timespec='seconds')
def flat(s):return re.sub(r'\s+',' ',s).strip()
def norm(s):return re.sub(r'[^0-9A-Z]','',str(s).upper())
def natural(s):return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)',s)]
def first(s,pattern):
 m=re.search(pattern,s)
 return m.group(1)if m else ''
def vals(s,pattern):return list(dict.fromkeys(re.findall(pattern,s)))
def uni(s,key,fmt=r'\d+'):
 v=vals(s,r'"'+re.escape(key)+r'"\s*:\s*"?('+fmt+r')(?=[\s,}"\]])')
 return v[0] if len(v)==1 else ''
def streamed(doc):
 # Reassemble public page text when publisher splits public price table across tags.
 pieces=[]
 for a in doc.xpath('//script[not(@src)]'):
  t=(a.text or '').strip()
  if 'self.__next_f.push(' in t:
   try:
    val,_=json.JSONDecoder().raw_decode(t.split('self.__next_f.push(',1)[1])
    if len(val)>1 and isinstance(val[1],str):pieces.append(val[1])
   except (ValueError,TypeError,IndexError):continue
 return ''.join(pieces)
def products(doc):
 for a in doc.xpath('//script[@type="application/ld+json"]'):
  try:o=json.loads(a.text or '')
  except (ValueError,TypeError):continue
  ls=o if isinstance(o,list)else o.get('@graph',[o]) if isinstance(o,dict)else []
  for q in ls:
   if isinstance(q,dict) and q.get('@type')=='Product':yield q
def picks(conf,code):
 idno=conf.get('cnid','')
 return {'jlc':(str(conf.get('jlc_url') or 'https://jlcpcb.com/partdetail/'+code),S/('jlc_C2913202.html' if code=='C2913202'else code+'.html')),
         'lcsc':('https://www.lcsc.com/product-detail/'+code+'.html',S/('lcsc_'+code+'.html')),
         'cn':('https://item.szlcsc.com/'+str(idno)+'.html' if idno else '',S/('catalog_cn.html'if code=='C2913202'else 'cn'+str(idno)+'.html'))}
def load(code,kind,conf,mode,ttl):
 if not re.fullmatch('C[0-9]+',code):return {},'待定货号'
 url,p=picks(conf,code)[kind]
 if not url:return {},'缺公开商品编号'
 err=''
 if mode and (not p.exists()or time.time()-p.stat().st_mtime>ttl*3600):
  try:
   for attempt in range(3):
    try:
     data=requests.get(url,timeout=(6,18),headers={'Accept-Language':'zh-CN,en;q=0.8'})
     break
    except (requests.ConnectionError,requests.Timeout):
     if attempt==2:raise
     time.sleep(1+attempt*2)
   data.raise_for_status()
   raw=data.content
   if b'<textarea id="re' in raw[:100] or len(raw)<5000 or code.encode('ascii')not in raw:err='未返回商品页'
   elif kind!='jlc' or b'application/ld+json' in raw:
    p.write_bytes(raw)
   else:err='页面结构变化'
  except requests.RequestException as exc:err=type(exc).__name__+(str(exc.response.status_code)if exc.response is not None else '')
  time.sleep(.45)
 if not p.exists():return {},err or '无本地快照'
 b=p.read_bytes()
 if b'<textarea id="re' in b[:100] or code.encode('ascii') not in b:return {},err or '未返回对应商品页'
 result={'url':url,'when':stamp(p.stat().st_mtime),'sha256':hashlib.sha256(b).hexdigest()}
 t=b.decode('utf-8','replace')
 d=html.fromstring(t); s=streamed(d) or t.replace('\\"','"')
 if kind=='lcsc':
  found=first(s,r'"productId":(\d+),"productCode":"'+code+'"') or first(t,r'"productId":(\d+),"productCode":"'+code+'"')
  if not found:return {},'货号无法绑定'
  result.update(cnid=found,qty=first(t,r'"inventoryLevel":(\d+)'))
 elif kind=='jlc':
  q=next((q for q in products(d)if q.get('sku')==code),None)
  if q is None:return {},'JLC货号不匹配'
  of=q.get('offers')or{}
  specs={}
  for tr in d.xpath('//tr'):
   cells=[flat(c.text_content())for c in tr.xpath('td')]
   if len(cells)>=2:specs[cells[-2]]=cells[-1]
  for dt in d.xpath('//dt'):
   key=flat(dt.text_content());dd=dt.getnext()
   if dd is not None and dd.tag=='dd':specs.setdefault(key,flat(dd.text_content()))
  # Do not use loose stockCount (related products). Only primary, unambiguous count.
  sk=uni(s,'overseasStockCount')
  lib=uni(s,'componentLibraryType','[a-zA-Z]+')
  price=[]
  for st,en,pp in re.findall(r'"componentCode":"'+code+r'","startNumber":(\d+),"endNumber":(\d+|null),"productPrice":([\d.]+)',s):
   el=[int(st),int(en)if en!='null'else 10**10,pp]
   if el not in price:price.append(el)
  price.sort()
  result.update(mpn=q.get('mpn',''),brand=(q.get('brand')or{}).get('name',''),qty=sk,availability=of.get('availability','').split('/')[-1],
   asm=specs.get('Assembly Type',''),kind=specs.get('PCBA Type',''),land=specs.get('Package',''),msl=specs.get('MSL Level',''),
   lib=lib,minnum=uni(s,'leastPatchNumber'),loss=uni(s,'lossNumber'),lossratio=uni(s,'largeUsageLossRatio',r'[\d.]+'),prices=price,usd=uni(s,'initialPrice',r'[\d.]+')if of.get('priceCurrency')=='USD'else'',
   material='')
  ds=[v for v in vals(t,r'(https://[^"<> ,\\]{1,220}\.pdf)')if 'iso-certificate' not in v]
  result['material']=next((v for v in ds if 'oss-eu-'not in v),ds[0]if ds else '')
 elif kind=='cn':
  q=next((q for q in products(d)if str(q.get('sku',''))==code or str(q.get('productID',''))==code),None)
  if q is None:
   ps=list(products(d))
   if len(ps)==1 and first(t,r'"productCode"\s*:\s*"(C\d+)"')==code:q=ps[0]
  if q is None:return {},'商城货号不匹配'
  of=q.get('offers')or{};inv=of.get('inventoryLevel',{})
  result.update(mpn=q.get('mpn',''),qty=str(inv.get('value','')) if isinstance(inv,dict)else str(inv),smt=uni(s,'smtStockNumber'),smttype=first(s,r'"smtLabel":"([^"]+)"'),
   cny=of.get('price','')if of.get('priceCurrency')=='CNY'else'',material=first(t,r'(https://atta\.szlcsc\.com/[^" ,<>\\]{1,230}\.pdf)'))
 return result,err
def readbom(path):
 rows=list(csv.reader(Path(path).read_text('utf-8-sig').splitlines()))
 head=[norm(s)for s in rows[0]]; out={}
 def idx(names,default):return next((i for i,x in enumerate(head)if x in names),default)
 mi=idx(('MPN','MFRPART','COMMENT','PARTNUMBER'),0);ri=idx(('DESIGNATOR','REF','REFERENCE','REFERENCES'),1)
 for line in rows[1:]:
  if not line:continue
  code=next((x.strip()for x in reversed(line)if re.fullmatch(r'C\d+',x.strip())and x.strip()!=line[ri]),None)
  if not code:raise ValueError('缺货号 '+repr(line)[:72])
  x=out.setdefault(code,dict(mpn=line[mi],refs=[],use='SMT'))
  if x['mpn']!=line[mi]:raise ValueError('同一货号绑定多个型号 '+code)
  x['refs'].extend(r for r in re.split('[，,\\s]+',line[ri])if r)
 return out
def prepare():
 qpath=ROOT/'supply_index.json'
 z=json.loads(qpath.read_text('utf8'))if qpath.exists()else {}
 for p in sorted(S.glob('C*-checked.json')):
  item=json.loads(p.read_text('utf8'))
  url=item.get('cn_link','')
  i=first(url,r'/(\d+)\.html')or item.get('cnid','')
  if i:z.setdefault(item['code'],{})['cnid']=i
 return z
def verify(code,x,z,mode,ttl,size):
 cfg=z.setdefault(code,{})
 j,je=load(code,'jlc',cfg,mode,ttl)
 l,le=load(code,'lcsc',cfg,mode and mode!='jlc' and not cfg.get('cnid'),ttl)
 if l.get('cnid'):cfg['cnid']=l['cnid']
 cn,ce=load(code,'cn',cfg,mode and mode!='jlc',ttl)
 if not cn:ce=ce or '未确认'
 n=len(x['refs'])*size
 price=next((p[2]for p in j.get('prices',[])if p[0]<=n<=p[1]),'')
 jqty=j.get('qty','');cqty=cn.get('smt','')
 problems=[]
 if x['use']!='SMT':problems.append('非贴片')
 else:
  if not j:problems.append('未取得JLC货号')
  if j and j.get('availability')!='InStock':problems.append('JLC非在库')
  if 'SMT'not in j.get('asm',''):problems.append('贴装方式需确认')
  if not jqty:problems.append('JLC余量未证')
  if jqty and int(jqty)<n:problems.append('JLC公开数不足')
  if cqty and int(cqty)<n:problems.append('国内SMT公开数不足')
  if cqty and jqty and int(cqty)!=int(jqty):problems.append('两站余量不同')
  if not cqty:problems.append('国内SMT余量未证')
  if j.get('minnum')and int(j['minnum'])>n:problems.append('需计最小上机备料')
  if not price:problems.append('阶梯价未证')
 for rec in (j,cn):
  if rec.get('mpn')and x.get('mpn')and norm(rec['mpn'])!=norm(x['mpn']):problems.append('型号差异')
  if rec.get('when')and (datetime.now(T)-datetime.fromisoformat(rec['when'])).total_seconds()>ttl*3600:problems.append('快照时间早')
 urls=picks(cfg,code)
 jlc=j.get('url',urls['jlc'][0]) if code.startswith('C') else '';cnd=cn.get('url',urls['cn'][0])
 out={'C码':code,'位号':','.join(sorted(x['refs'],key=natural)),'每板数量':len(x['refs']),'板数':size,'总用量不含损耗':n,'用途':x['use'],'设计型号':x['mpn'],'JLC公开型号':j.get('mpn',''),'厂家':j.get('brand',''),'封装':j.get('land',''),'JLC分类':j.get('lib',''),'贴装方式':j.get('asm',''),'订单类型':j.get('kind',''),'JLC状态':j.get('availability',''),'JLC公开库存':jqty,'商城公开SMT数':cqty,'国内商城零售数':cn.get('qty',''),'国际LCSC零售数':l.get('qty',''),'最低贴数原字段':j.get('minnum',''),'损耗数原字段':j.get('loss',''),'损耗率原字段':j.get('lossratio',''),'JLC起始单价USD':j.get('usd',''),'实际用量阶梯单价USD':price,'件用小计USD':str(Decimal(price)*n) if price else'','国内商城参考单价CNY':cn.get('cny',''),'结论':'、'.join(dict.fromkeys(problems))or '两站公开库存足量','JLC网页时间UTC+8':j.get('when',''),'商城网页时间UTC+8':cn.get('when',''),'JLC链接':jlc,'国内商城链接':cnd,'国际LCSC链接':l.get('url',''),'资料链接':cn.get('material')or j.get('material',''),'JLC网页状态':je or 'OK','商城网页状态':ce or 'OK','商城SMT标签':cn.get('smttype','')}
 return out,dict(code=code,project=x,jlc=j,cn=cn,lcsc=l,fetch=dict(jlc=je,cn=ce,lcsc=le))
def run():
 ap=argparse.ArgumentParser(description=__doc__)
 m=ap.add_mutually_exclusive_group(required=True)
 m.add_argument('--bom');m.add_argument('--codes',nargs='+')
 ap.add_argument('--boards',type=int,default=5);ap.add_argument('--online',action='store_true');ap.add_argument('--jlc-only',action='store_true')
 ap.add_argument('--ttl',type=float,default=4);ap.add_argument('--out',default='public_stock')
 a=ap.parse_args()
 if a.boards<1 or a.ttl<0:raise ValueError('板数需大于零并给出有效的缓存时限')
 S.mkdir(exist_ok=True)
 parts=readbom(a.bom)if a.bom else {q:dict(mpn='',refs=['candidate'],use=('WIRE' if q=='C51889623' else 'SMT'))for q in a.codes}
 if not all(re.fullmatch('[CP][0-9]+',x)for x in parts):raise ValueError('请使用C码')
 if not re.fullmatch(r'[\w.-]{1,75}',a.out):raise ValueError('仅可选当前目录下的输出文件名')
 z=prepare()
 result=[]; logs=[]
 def fetch(item):
  code,x=item
  try:return verify(code,x,z,('jlc'if a.jlc_only else True) if a.online else False,a.ttl,a.boards)
  except Exception as e:print(code,type(e).__name__,str(e)[:90],flush=True);raise
 with ThreadPoolExecutor(2)as pool:
  for row,detail in pool.map(fetch,sorted(parts.items(),key=lambda v:natural(v[0]))):
   result.append(row);logs.append(detail)
   print(row['C码'],row['JLC公开型号'],row['JLC公开库存'],row['实际用量阶梯单价USD'],row['结论'],flush=True)
 with (ROOT/(a.out+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
 for outfile,data in [(a.out+'.json',{'created':stamp(),'size':a.boards,'data':logs}),('supply_index.json',z)]:
  (ROOT/outfile).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':run()
