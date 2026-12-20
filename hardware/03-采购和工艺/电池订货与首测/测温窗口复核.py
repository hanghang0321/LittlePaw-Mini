"""按同目录铜降模型复核三线温感。仅做灵敏度计算，不接设备，不能替代工装或真实电芯验收。"""
from itertools import product
from math import log
from pathlib import Path
import json
from hashlib import sha256
if not __debug__: raise RuntimeError('必须开启断言')
here=Path(__file__).resolve().parent
p=here/'板内铜降计算.json'
report=json.loads(p.read_text('utf-8-sig'))
assert report['Gerber']=='09bffa35ecf9c54e83f2d2b8fb674592982ac98d93225d9b8262c3a71b5bcc1f'
def transition(rail15,rail19,sgn=(0,)*9,dg=(0.,0.,0.)):
    # R15→R18 参考串，R19 上拉，R20 下拉，温感电阻与 R20 并联但引出端地可能有偏移。
    a,b,c,d,e,f,r25,beta=(x*(1+.01*s) for x,s in zip([10000,2200,2200,499,20000,20000,10000,3435],sgn))
    off=.006*sgn[-1]
    g18,g20,gt=dg
    def evaluate(k):
        z=g18+(rail15-g18)*k+off
        rt=(z-gt)/((rail19-z)/e+(g20-z)/f)
        temp=1/(1/298.15+log(rt/r25)/beta)-273.15
        return round(temp,5),round(rt,2)
    tc,rc=evaluate((b+c+d)/(a+b+c+d))
    th,rh=evaluate((c+d)/(a+b+c+d))
    assert 0<rh<rc and tc<th
    return dict(cold_C=tc, hot_C=th, cold_ohm=rc, hot_ohm=rh)
def bounds(values):
    rows=list(values)
    return {'cases':len(rows),**{k:[min(q[k]for q in rows),max(q[k]for q in rows)]for k in rows[0]}}
def scan(split):
    # 4.75 V 取 R19 上端的局部电压。偏差只作为扰动，无器件容差保证。
    for s in product([-1,1],repeat=9):
        if not split:
            yield transition(4.75,4.75,s)
            continue
        for d,g18,g20,gt in product([-.020,.020],[-.010,.010],[-.010,.010],[-.020,.020]):
            yield transition(4.75+d,4.75,s,(g18,g20,gt))
uniform=bounds(scan(False)); extended=bounds(scan(True))
nominal=transition(5,5)
assert uniform['cases']==512 and extended['cases']==8192
assert uniform['cold_C'][0]>0 and uniform['hot_C'][1]<45
supply=[]
for run in report['runs']:
    d=run['results']['VBUS'][0]['drop_mV']
    v15=5-d['R15.1']/1000
    v19=5-d['R19.1']/1000
    supply.append(dict(grid_mm=run['pitch_mm'], R15_minus_R19_mV=round((v15-v19)*1000,5),**transition(v15,v19)))
obj={'scope':'Sensitivity estimates only. No physical test.', 'copper_report_sha256':sha256(p.read_bytes()).hexdigest(),
     'nominal':nominal,'unequal_feeds_nominal_parts_equal_return':supply,'uniform_rail_4p75V':uniform,
     'offset_case_local_R19_4p75V':extended,
     'offset_assumptions_mV_plus_minus':dict(R15_minus_R19=20, GND_R18=10, GND_R20=10, NTC_return=20, comparator=6)}
print(json.dumps(obj,indent=2,ensure_ascii=False))
