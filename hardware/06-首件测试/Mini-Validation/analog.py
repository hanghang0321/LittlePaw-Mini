"""Small-signal differential sensitivity check on the approved R28/R62=51k input stage.
The ideal source is ES8311. ES7210 6k is tested as a differential and as a per-pin value.
This script is not a guarantee for transducers, cavity response, AEC or component spread."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
import numpy as np,math,json
from pathlib import Path
DAC=3.0/3.3  # Vrms at full scale for A30. ADC full scale follows the same rail.
def transfer(f,rin,spread=None):
    jw=2j*np.pi*f
    vary={} if spread is None else spread
    def series_c(a,b,nom):
        return (1/vary.get(a,1)+1/vary.get(b,1))/(jw*nom)
    def two_r(a,b,nom):
        return nom*(vary.get(a,1)+vary.get(b,1))
    def bridge(z,c,n,rb=0):
        return 1/(1/z+jw*c*vary.get(n,1)+(1/(4300*vary.get('R40',1)) if rb else 0))
    inp=rin+series_c('C88','C89',1e-6)+series_c('C76','C83',220e-9)
    d=bridge(inp,100e-12,'C80',1)
    mid=two_r('R39','R46',20000)+d
    z=bridge(mid,2.2e-9,'C81')
    ac=two_r('R38','R45',10000)+series_c('C75','C82',470e-9)+z
    x=bridge(ac,10e-9,'C79')
    feed=x+two_r('R37','R75',2200)
    pa=series_c('C40','C45',100e-9)+20000+two_r('R28','R62',51000)
    zload=1/(1/pa+1/feed)
    line=zload/(zload+series_c('C44','C46',1e-6))
    return np.abs(line*300000/pa), np.abs(line*x/feed*z/ac*d/mid*rin/inp)
def gain_db(r):return 20*np.log10(np.maximum(r,1e-12))
freq=np.arange(20,8001,5)
def case(r):
    amp,ref=transfer(freq,r)
    k=np.argmax(ref);p=196
    return {'max_Mic3':float(ref[k]),'peak_Hz':int(freq[k]), 'mic3_1kHz':float(ref[p]),'pa_1kHz':float(amp[p]),
            'default_max_ref_dBFS':float(gain_db(ref[k])+24-9),'ceiling_max_ref_dBFS':float(gain_db(ref[k])+24-5),
            'fixture_ref_1kHz_dBFS':float(gain_db(ref[p]/8)+24-15)}
def nominal(vol,frac=1.0):
    a=150000/(10000+51000)
    db=(vol-100)*0.5
    rms=DAC*10**(db/20)*a*frac
    return {'level_dB':db,'V_rms_sine':rms,'speaker_peak_sine_v':rms*math.sqrt(2),
            'sine_P_mW':1000*rms**2/8,'square_estimate_mW':2*1000*rms**2/8,
            'relative_dB_at_10cm':95+10*math.log10(rms**2/8)}
def sweep(n=512):
    rng=np.random.default_rng(20261219)
    ranges=[('R28 R62 R37 R75 R38 R45 R39 R46',.99,1.01),('R40',.999,1.001),('C40 C45 C75 C82 C76 C83',.6,1.1),
            ('C44 C46 C88 C89',.35,1.10),('C79 C80 C81',.90,1.10)]
    v={p:rng.uniform(a,b,(n,1))for parts,a,b in ranges for p in parts.split()}
    r=rng.uniform(6000,12000,(n,1))
    a,b=transfer(np.arange(20,8001,10),r,v)
    return {'cases':n,'Hz_step':10,'ref_peak_dBFS_24dBgain_v90':float(gain_db(b.max())+24-5),
            'pa_peak_gain':float(a.max()),'pa_peak_sine_mW_8ohm_v90':float((DAC*a.max()*10**(-5/20))**2*1000/8),
            'ranges':ranges}
results={'gain_ideal':150/61,'v82':nominal(82),'v90':nominal(90),'fixture':nominal(70,.125),
         'AEC':{str(k):case(k) for k in [6000,12000]},'sweep':sweep()}
assert results['sweep']['ref_peak_dBFS_24dBgain_v90']<-6
assert results['fixture']['sine_P_mW']<0.4
print(json.dumps(results,indent=1))
