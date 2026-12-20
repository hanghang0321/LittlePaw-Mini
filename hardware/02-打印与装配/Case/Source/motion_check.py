"""Re-run mechanical path checks from the supplied lead data. No load simulation."""
from motion import *
from functools import lru_cache
results={'battery':{},'speaker':{},'scope':'2D section in each PH lead plane and 3D sampled speaker centerlines. No elastic deformation model. Positions are nominal. Only identified obstacles are screened. The pack is held upright until the PH plug seats.'}
for L in (26.2,27.2,28.2):
    a=[checkstate(deg,L) for deg in np.arange(0.,90.01,.5)]
    b=[checkstate(90.,L,st)for st in np.arange(0.,17.601,.2)]
    rec=results['battery'][str(L)]={'degrees_sampled':len(a),'stroke_samples':len(b)}
    for k in ('error','cable_tray','cable_deck','plug_tray','plug_cell','tool_tray','tool_cell','cell_deck','tray_deck','bend','u','w'):
        t=(max if k=='error'else min)(p[k] for p in (b if k.startswith('tool')else a+b))
        rec[k]=round(float(t),5)
        assert t>=0 and (k!='error' or t<.005),[L,k,t]
    rec['first_clip_axial_error_max_mm']=round(max(abs(p['clip_n']) for p in a if p['clip_above_deck']>-.18),5)
    print('PH',L,rec,flush=True)
def barrier(obj,v):
    p,v=np.asarray(obj),np.asarray(v)
    d=np.maximum(np.maximum(0,p[::2]-v),v-p[1::2])
    return float(np.linalg.norm(d,axis=1).min()-.315)
obs={'right_shoulder':(22.94,25.95,15.37,17.23,-4.05,-1.24),
    'right_wall':(23.64,25.95,-4.,31.,-15.30,-1.70),
    'north_speaker_post':(8.95,13.45,13.345,14.395,-15.48,-11.1),
    'right_switch_lip':(23.72,25.95,19.32,25.18,-2.,-.83)}
@lru_cache(None)
def path_pair(L,lift,neck):
    return [eval_path(matching(i,L,lift,neck),225) for i in (0,1)]
for L in [22.,25.,28.]:
    allrows=[]
    for stage,d,lift,neck,stroke in motion_h():
        f=path_pair(L,lift,neck)
        q=[w[2]+np.array([0,0,d])for w in f]
        seps={name:min(barrier(a,v)for v in q)for name,a in obs.items()}
        seps['box_after_exit']=min(barrier((.77,21.37,14.82,30.82,-14.30+d,-3.80+d),v[180:])for v in q)
        seps['conductor_gap']=minimum(*q)-.63
        seps['bend']=min(w[1]for w in f)
        seps['error']=max(abs(L-w[0])for w in f)
        allrows.append(seps)
    rec={k:round(float((max if k=='error'else min)(row[k]for row in allrows)),5)for k in allrows[0]}
    print('H3',L,rec,flush=True)
    results['speaker'][str(L)]={'poses':len(allrows),**rec}
write(base/'QA'/'Motion_check.json',results)
assert all(min(d.values())>=0 for d in results['speaker'].values())

