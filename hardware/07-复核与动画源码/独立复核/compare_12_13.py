from pathlib import Path
import sys,json
import argparse
from mini_review import *
from itertools import combinations
from contextlib import redirect_stdout
from io import StringIO
def snapshot(root,bare=False):
    h={'notes':[],'failures':[]}
    pcb=root/'04-主板工程/KiCad/LittlePaw-Mini-M1.kicad_pcb'
    cam=(bare if bare else root/'01-JLC/LittlePaw-Mini-M1-Gerber.zip')
    pads,routes,vias,unit,chips,zones=read_kicad(h,pcb)
    gg,full,dr,panel=read_cam(h,cam)
    unit,offset=shift_source(pads,routes,vias,unit,chips,zones,full)
    draw=isolate_balancing(h,full,unit,panel,dr)
    drills=frame(h,panel,unit,draw,dr,cam.parent)
    h['registration']=match_sources(gg,draw,drills,pads,routes,vias)
    cu=[expose(draw[k])for k in CU]
    with redirect_stdout(StringIO()):
        indices,nets=physical(h,cu,dr,pads,routes,write_network=False)
    graph_sanity(h,0,unit)
    assert not h['failures'],h['failures']
    def geo(g):return affinity.translate(g,-unit.bounds[0],-unit.bounds[1])
    mapping=defaultdict(list)
    for (layer,k),net in nets.items():
        mapping[(names[layer],net)].append(geo(indices[layer].geom[k]))
    shapes={key:s.union_all(val)for key,val in mapping.items()}
    paths=Counter((names[q['i']],q['net'],q['w'],*sorted((q['a'],q['b'])))for q in routes)
    measure={}
    for pair in [('D_P','D_N'),('D_P','MCLK'),('USB_P','USB_N'),('COLD','VBUS'),('COLD','HOT'),('MCLK','SCL'),('HOT','NTC'),('AW_N','AC_N')]:
        f=next(iter(pair));g=pair[-1]
        for layer in names:
            if (layer,f)not in shapes or(layer,g)not in shapes:continue
            a,b=shapes[layer,f],shapes[layer,g]
            q,r=nearest_points(a,b)
            measure[layer+' '+f+' '+g]={'mm':round(a.distance(b),8),'unit_top_left':[xy((o.x,30-o.y))for o in(q,r)]}
    metadata={
        'pcb':sha(pcb.read_bytes()),'zip':sha(cam.read_bytes())if not bare else None,
        'gerber_sha256':{f:info['sha256']for f,info in h['gerber_members'].items()},
        'segments':len(routes),'vias':len(vias),'physical_nets':h['connectivity']['physical_nets'],
        'distances':measure}
    others={}
    for layer,arr in draw.items():
        if layer in CU:continue
        others[layer]=geo(expose([o for o in arr if unit.covers(Point(o.a))]))
    x0,_,_,y0=unit.bounds
    vh={(n,round(p[0]-x0,6),round(y0-p[1],6))for p,n in vias}
    assert len(vh)==115
    return metadata,paths,shapes,others,vh,sorted(extract('footprint',pcb.read_text(encoding='utf8'),1)),geo(panel)
def delta(a,b):
    assert set(a)==set(b)
    result={}
    for k in a:
        change=a[k].symmetric_difference(b[k])
        if change.area>1e-7:result[' '.join(k) if type(k)==tuple else k]={'xor_mm2':round(change.area,8)}
    return result
def main():
    ap=argparse.ArgumentParser(description='Optional comparison with the unchanged M12 release. Input folders must be exact originals.')
    for k in ['m12','m13','bare','out']:ap.add_argument('--'+k,required=True,type=Path)
    args=ap.parse_args()
    assert not args.out.exists()
    def prove(root,brd,gerber):
        assert sha((root/'04-主板工程/KiCad/LittlePaw-Mini-M1.kicad_pcb').read_bytes())==brd
        assert sha((root/'01-JLC/LittlePaw-Mini-M1-Gerber.zip').read_bytes())==gerber
    prove(args.m12,'80f6d9225658e96906b6d7f967531709c4facb7b57496e5fc75c9279b643a04a','530be33274b1b04079ad4c72567beb29259e5032da09ab603f4fda0c16ffebf2')
    prove(args.m13,'a79ca7c45cdb80312a83e788a384092269561d61bfc4dbe52b914517bef1db4a','09bffa35ecf9c54e83f2d2b8fb674592982ac98d93225d9b8262c3a71b5bcc1f')
    old,r1,s1,u1,v1,f1,p1=snapshot(args.m12)
    new,r2,s2,u2,v2,f2,p2=snapshot(args.m13)
    bare,_,s3,u3,v3,_,_=snapshot(args.m13,args.bare)
    d={'M12':old,'M13':new,'M13_bare':bare}
    n=sorted(set(x[1] for x in list(r1-r2)+list(r2-r1)))
    d['changed_track_nets']=n;d['removed_segments']=(r1-r2).total();d['new_segments']=(r2-r1).total()
    d['changed_copper']=delta(s1,s2)
    d['changed_silk_mask_stencil']=delta(u1,u2)
    d['bare_to_panel_changed_copper']=delta(s2,s3)
    d['bare_to_panel_changed_silk_mask_stencil']=delta(u2,u3)
    d['removed_vias_top_left_mm']=sorted(v1-v2)
    d['added_vias_top_left_mm']=sorted(v2-v1)
    d['panel_outline_xor_mm2']=p1.symmetric_difference(p2).area
    d['footprints_equal']=f1==f2
    print(n,d['removed_segments'],d['new_segments'],d['changed_copper'],d['changed_silk_mask_stencil'],d['bare_to_panel_changed_copper'],d['bare_to_panel_changed_silk_mask_stencil'])
    print('vias',v1-v2,v2-v1,'panel',d['panel_outline_xor_mm2'],'footprints',f1==f2)
    assert n==['COLD','D_P','USB_P','VBUS']
    assert d['panel_outline_xor_mm2']<1e-7 and f1==f2 and len(f1)==131
    assert v2==v3 and v1-v2=={('VBUS',2.825,18.4)} and v2-v1=={('VBUS',6.32,17.56)}
    assert all(key.split(' ')[-1]in set(n)|{'GND'}for key in d['changed_copper'])
    assert not d['changed_silk_mask_stencil'] and not d['bare_to_panel_changed_copper'] and not d['bare_to_panel_changed_silk_mask_stencil']
    for fn in ['BOM.csv','CPL.csv']:
        x,y=[(v/'01-JLC'/fn).read_bytes()for v in (args.m12,args.m13)]
        assert x==y
        d[fn+'_sha256']=sha(x)
    d['status']='CHECKED'
    args.out.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8',newline='\n')
if __name__=='__main__':main()
