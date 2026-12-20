"""Recompute all independent clearances and installation envelopes from actual geometry."""
from generate import *
from functools import lru_cache
from pathlib import Path
from math import pi
import sys, time
allmodels,parts=read_board(sys.argv[1] if len(sys.argv)>1 else scratch/'board_m1.json',sys.argv[2]if len(sys.argv)>2 else scratch)
for n in ('01_UI','02_Thin','04_Carrier','05_VentDeck','06_Bay','07_EdgeStand','Seal_SPK','Seal_MIC1','Seal_MIC2','SPK_HR','SPK_membrane','SPK_dustcap','PHR3','51021','Cell','Strip1','Strip2','SPK_P','SPK_N','BAT_P','BAT_T','BAT_N','KeyL','03_Key'):
    parts[n]=get(n)
parts['KeyR']=parts.pop('03_Key')
parts['USB_overmold']=box(4.60,18.8,31.95,43,-1.82,5.18)
parts['Cell_EOL']=box(*battery_bounds[:5],battery_bounds[4]+12.10)
u3=allmodels['U3'];ux=u3['x'];uy=u3['y']
parts['U3_max']=box(ux-1.50,ux+1.50,uy-1.525,uy+1.525,-2.65,-1.20)
parts['Speaker_max']=rect(sx,sy,20.80,16.20,spfront,spfront+10.80)
bb={k:bounds(o)for k,o in parts.items()}
qa_folder=qa
def boundsep(a,b):
    return math.sqrt(sum(max(0,a[i]-b[i+1],b[i]-a[i+1])**2 for i in (0,2,4)))
scenarios=[]
def scenario(n,keys):
    combos=[(a,b)for a,b in combinations(keys,2)]
    scenarios.append((n,combos))
thin=['02_Thin','07_EdgeStand'];portable=['04_Carrier','05_VentDeck','06_Bay']
shared=['01_UI','KeyL','KeyR','Seal_MIC1','Seal_MIC2','Seal_SPK','51021','SPK_HR','SPK_membrane','SPK_dustcap','SPK_P','SPK_N']
portable_extra=['Cell','Strip1','Strip2','BAT_P','BAT_T','BAT_N','PHR3']
pc=list(allmodels)+['PCB']
scenario('PCBA',pc)
scenario('Desk',pc+shared+thin)
scenario('Battery',pc+shared+portable+portable_extra)
scenario('Envelopes',shared[:3]+thin+['Speaker_max','USB_overmold','U3_max'])
scenario('MaxCell',portable+['Cell_EOL','Strip1','Strip2'])
seen={}; cl=[]; report={'assembly_local_axes':'X right, Y down, Z toward controls from F.Cu, mm','groups':{},'note':'Every cross-part pair in each group is inspected by bounding-box separation before exact CAD intersection. Soft seals intentionally contact the top MEMS cap and the plastic seating surfaces.'}
@lru_cache(None)
def probe(a,b):
    av,bv=parts[a],parts[b]
    d=av.distance(bv);q=0;vols=[]
    if d<1e-6:
        sec=av.intersect(bv)
        q=max(0,sec.Volume());vols=[bounds(t)for t in sec.Solids()]
    intended=(q>.000001 and (a.startswith('MIC') and b=='Seal_'+a or b.startswith('MIC')and a=='Seal_'+b) and q<.002)
    if q>.000001 and not intended:
        print('INTERFERENCE',a,b,round(q,7),vols[:2],flush=True);cl.append([a,b,round(q,7),vols])
    return [round(d,5),round(q,8),intended]
for title,comb in scenarios:
    tag={'pairs':len(comb),'bbox_skipped':0,'BRep':0,'soft_contact':[],'touches':[],'pairs_checked':[]}
    for a,b in comb:
        if boundsep(bb[a],bb[b])>1e-6:
            tag['bbox_skipped']+=1;continue
        d,v,soft=probe(a,b)
        tag['BRep']+=1;tag['pairs_checked'].append([a,b,d,v])
        if soft:tag['soft_contact'].append([a,b,v])
        if d<.00001:tag['touches'].append([a,b])
    report['groups'][title]=tag
    print(title,tag['pairs'],tag['BRep'],len(tag['soft_contact']),'clashes',len(cl),flush=True)
    save(qa_folder/'Assembly_check.json',report)
def gap(a,b):return probe(a,b)[0]
focus=[('KeyL','Key5'),('KeyR','Key4'),('KeyL','01_UI'),('KeyR','02_Thin'),('KeyL','04_Carrier'),
       ('U4','01_UI'),('J2','01_UI'),('USB_overmold','02_Thin'),('USB_overmold','04_Carrier'),('USB_overmold','01_UI'),
       ('SPK_HR','U3'),('SPK_HR','U7'),('Speaker_max','U3_max'),('Speaker_max','U5'),
       ('Speaker_max','02_Thin'),('Speaker_max','04_Carrier'),('SPK_HR','02_Thin'),('SPK_HR','04_Carrier'),
       ('Cell','05_VentDeck'),('Cell','06_Bay'),('Cell_EOL','05_VentDeck'),('Cell_EOL','06_Bay'),
       ('Cell_EOL','U4'),('Cell_EOL','J1'),('Cell_EOL','SPK_HR'),('PHR3','Cell'),('51021','02_Thin'),('51021','04_Carrier'),('H3','02_Thin'),('J1','02_Thin'),
       ('SPK_P','02_Thin'),('SPK_N','02_Thin'),('BAT_N','05_VentDeck'),('BAT_N','04_Carrier'),('BAT_T','06_Bay'),
       ('SPK_P','BAT_N'),('SPK_N','BAT_N')]
report['clearance_mm']={a+' / '+b:gap(a,b) for a,b in focus}
for k,v in report['clearance_mm'].items():print('gap',k,v,flush=True)
report['keys']=[]
for key,sw,sg in [('KeyL','Key5',1),('KeyR','Key4',-1)]:
    caseitems=['01_UI','02_Thin','04_Carrier','07_EdgeStand','05_VentDeck','PCB']
    # Standardised 0.25 mm trial travel of the plunger. Actual travel is not stated on the switch drawing.
    plunger,= [s for s in parts[sw].Solids()if bounds(s)[4]>.47 and bounds(s)[5]<1.5]
    base_switch=compound([s for s in parts[sw].Solids()if not s.isSame(plunger)])
    for shift in (.0,.14,.215,.365,.465,.565):
        model=parts[key].translate((sg*shift,0,0))
        trial=plunger.translate((sg*max(shift-.215,0),0,0))
        record={'side':key,'inward_mm':shift,'shell_min_mm':round(min(model.distance(parts[k])for k in caseitems),5),
                'switch_body_mm':round(model.distance(base_switch),5),'stem_gap_mm':round(model.distance(trial),5)}
        report['keys'].append(record)
        assert min(record['shell_min_mm'],record['switch_body_mm'])>.04
report['speaker_wire_lengths']=[]
# Sweep sampled paths across supplier cable lengths at 0.25 mm steps. No unsupported manufacturer bend guarantee.
for L0 in np.arange(22,28.01,.25):
    curves=[eval_path(matching(i,L0),250)for i in range(2)]
    radius=min(t[1]for t in curves);sep=minimum(curves[0][2],curves[1][2])-.630
    rec={'mm':round(float(L0),3),'min_centerline_bend':round(radius,4),'conductor_gap':round(sep,4)}
    if L0 in (22.,25.,28.):
        for i in (0,1):
            h=cable(matching(i,L0),.315)
            rec['pn'[i]+'_shell_min']=round(min(h.distance(parts[k])for k in ['04_Carrier','02_Thin','05_VentDeck']),4)
    report['speaker_wire_lengths'].append(rec)
    assert sep>0.01
report['battery_wire_lengths']=[]
for length in [26.2,27.2,28.2]:
    a=battery_matching(1,length);q,r,p=eval_path(a,250);wire=cable(a,.50)
    report['battery_wire_lengths'].append({'length_mm':round(q,4),'min_centerline_bend':round(r,4),'wall_gap':round(min(wire.distance(parts[k])for k in portable),4),'most_northerly':round(p[:,1].min(),3)})
open_area=sum((h-w)*w+pi*w**2/4 for x,y,w,h in grille_geometry())
report['front_acoustics']={'slot_count':len(grille_geometry()),'open_mm2':round(open_area,3),'diaphragm_rectangle_mm2':16.2*11.6,'open_percent_of_rectangle':round(open_area/16.2/11.6*100,2),
                           'diaphragm_reference_to_grille_mm':1.30,'rear_box_to_vent_floor':round(spfront-deck_top,3),'vent_clear_height':round(carrier-deck_top,3)}
report['conflicts']=cl;report['parts_bounds']=bb
save(qa_folder/'Assembly_check.json',report)
print('RESULT',len(cl),'interferences',flush=True)
if cl:raise RuntimeError('Review assembly collisions')

