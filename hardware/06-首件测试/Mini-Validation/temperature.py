from itertools import product
from math import log
from pathlib import Path
import json
def sim(x):
    a,b,c,d,e,f,ntc,beta,ofs=x
    a*=10000;b*=2200;c*=2200;d*=499;e*=20000;f*=20000
    # Use 6 mV as a sensitivity study: 4 mV comparator offset at Vs>=5V,
    # plus 2 mV for NTC input bias, reference bias and leakage.
    vbus=4.75
    result=[]
    for k in [(b+c+d)/(a+b+c+d),(c+d)/(a+b+c+d)]:
        z=k+(ofs-1)*.6/vbus
        r=1/((1/z-1)/e-1/f)
        t=1/(1/298.15+log(r/(ntc*10000))/(beta*3435))-273.15
        result.extend((k*5,r,t))
    result.append(5*f/(e+f))
    result.append(5/(1+e/f+e/(ntc*10000)))
    return result
typ=sim([1]*9)
cases=[sim(z)for z in product([.99,1.01],repeat=9)]
rep={'cases':len(cases)}
for i,k in enumerate('cold_V5 cold_ohm cold_C hot_V5 hot_ohm hot_C disconnected_V5 nominal_NTC_V5'.split()):
    vals=[x[i]for x in cases]
    rep[k]=[round(x,5)for x in [min(vals),typ[i],max(vals)]]
assert rep['cold_C'][0]>0 and rep['hot_C'][2]<45
assert rep['disconnected_V5'][0] > rep['cold_V5'][2]+.006
assert rep['nominal_NTC_V5'][0]>rep['hot_V5'][2]+.006
assert rep['nominal_NTC_V5'][2]<rep['cold_V5'][0]-.006
print(json.dumps(rep,indent=1))
