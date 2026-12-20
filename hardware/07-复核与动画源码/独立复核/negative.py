"""Mutation tests. No edited production inputs or mutated fabrication package are retained."""
from mini_review import *
from mini_detail import proof
import copy,tempfile
def run_tests(a,h):
    pads,routes,vias,unit,chips,zones=read_kicad(h,a.pcb)
    gg,draw,dr,panel=read_cam(h,a.cam)
    unit,offset=shift_source(pads,routes,vias,unit,chips,zones,draw)
    draw=isolate_balancing(h,draw,unit,panel,dr)
    drills=frame(h,panel,unit,draw,dr,a.cam.parent)
    match_sources(gg,draw,drills,pads,routes,vias)
    verify_capsules(h,pads,drills);exact_regions(h,draw,zones)
    paste_mask_proof(h,draw,pads,chips,unit,a.pcb,offset)
    orientation(h,unit,panel,chips,a.reference,a.bom,a.cpl)
    cu=[expose(draw[k])for k in CU]
    physical(h,cu,dr,pads,routes,write_network=False)
    graph_sanity(h,0,unit)
    assert not h['failures'],str(h['failures'])[:320]
    report={'input_sha256':h['inputs'],'members_sha256':{f:q['sha256']for f,q in h['gerber_members'].items()},'detected':[],'failed_to_detect':[]}
    def isolated():return {'failures':[],'notes':[]}
    def expect(name,fn,keys=(),pred=None):
        bad=isolated();ok=False;sign=''
        try:
            fn(bad)
            found=[item['check']for item in bad['failures']]
            ok=any(v in found for v in keys)or bool(pred and pred(bad))
            sign=found[:3] if not pred else 'electrical graph'
        except AssertionError as exc:
            if not keys and pred is None:ok=True;sign='assertion'
            else:raise
        report['detected'if ok else'failed_to_detect'].append({'case':name,'method':sign})
        say('detected'if ok else'MISSED',name)
    def pad(name):return unique(p for p in pads if p['name']==name)
    # Copper defects deliberately bypass the CAD-vs-CAM feature comparison.
    dn=pad('D1-3');dp=pad('D1-2');assert dn['net']=='D_N'and dp['net']=='D_P'and dp['i']==dn['i']==0
    short=[*cu];short[0]=short[0].union(capsule(dp['p'],dn['p'],.08))
    expect('D1-2 to D1-3 copper bridge',lambda t:physical(t,short,dr,pads,routes,write_network=False),
       pred=lambda t:any({'D_P','D_N'}<=set(q)for q in t['connectivity']['shorts'].values()))
    src=expected_pad(pad('D1-5'));island=src.buffer(.060).difference(src.buffer(.015))
    opened=[*cu];opened[0]=opened[0].difference(island)
    expect('D1-5 copper island',lambda t:physical(t,opened,dr,pads,routes,write_network=False),
       pred=lambda t:'D_P'in t['connectivity']['opens'])
    def compare(geo,holes=drills):match_sources(gg,geo,holes,pads,routes,vias)
    vv=next(d for d in drills if d.role=='via')
    expect('PTH drill missing',lambda t:compare(draw,[d for d in drills if d is not vv]))
    shift=copy.copy(vv);shift.p=(shift.p[0]+.003,shift.p[1])
    expect('PTH drill displaced 3um',lambda t:compare(draw,[shift if d is vv else d for d in drills]))
    lost=next(o for o in draw[CU[1]]if o.apt=='ViaPad')
    expect('L2 annulus flash missing',lambda t:compare({**draw,CU[1]:[v for v in draw[CU[1]]if v is not lost]}))
    expect('internal copper pair swapped',lambda t:compare({**draw,CU[1]:draw[CU[2]],CU[2]:draw[CU[1]]}))
    wrong=next(d for d in drills if d.role=='slot');rep=copy.copy(wrong)
    rep.shape=affinity.rotate(wrong.shape,90,origin=wrong.p)
    expect('slot axis rotated',lambda t:verify_capsules(t,pads,[rep if d is wrong else d for d in drills]))
    relocated=copy.copy(vv);relocated.p=relocated.a=relocated.b=dn['p'];relocated.shape=circle(dn['p'],vv.dia)
    expect('via drill centered in D1 land',lambda t:proof(t,draw,pads,vias,[relocated if d is vv else d for d in dr]))
    def stencil(change,t):paste_mask_proof(t,{**draw,**change},pads,chips,unit,a.pcb,offset)
    mask=Draw(capsule(dp['p'],dn['p'],.08),'line',None,dp['p'],dn['p'],.08,True)
    expect('merged D1 mask windows',lambda t:stencil({MASK[0]:draw[MASK[0]]+[mask]},t))
    paste=next(g for g in draw[PASTE[0]]if g.g.contains(Point(dp['p'])))
    expect('D1-2 paste missing',lambda t:stencil({PASTE[0]:[g for g in draw[PASTE[0]]if g is not paste]},t))
    f=next(o for o in draw[CU[0]] if o.kind=='line')
    expect('track missing from top Gerber',lambda t:compare({**draw,CU[0]:[o for o in draw[CU[0]] if o is not f]}))
    poly=next(g for g in draw[CU[1]]if g.kind=='region'and g.apt=='Conductor')
    expect('filled ground polygon omitted',lambda t:exact_regions(t,{**draw,CU[1]:[o for o in draw[CU[1]]if o is not poly]},zones))
    # Temporary single files are kept only for the duration of this call.
    with tempfile.TemporaryDirectory(dir=core.BASE)as scratch:
        dst=Path(scratch)/'in.kicad_pcb'
        raw=a.pcb.read_text('utf8')
        for label,find,sub in [('1.6 mm core','(thickness 1.2)','(thickness 1.6)'),
                              ('filled via setting','(filling no)','(filling yes)'),
                              ('internal via endpoint','(layers "F.Cu" "B.Cu")','(layers "F.Cu" "In2.Cu")')]:
            assert find in raw,label
            dst.write_text(raw.replace(find,sub,1),encoding='utf8')
            expect(label,lambda t:read_kicad(t,dst))
        if a.bom and a.cpl:
            cf=Path(scratch)/'cpl.csv';bf=Path(scratch)/'bom.csv'
            def emit(dst,rows):
                with dst.open('w',encoding='utf-8-sig',newline='')as f:csv.writer(f).writerows(rows)
            ori=lambda t:orientation(t,unit,panel,chips,a.reference,bf,cf)
            br=table(a.bom);cr=table(a.cpl)
            emit(bf,br)
            for label,ref,index,action in [('H3 reversed','H3',4,lambda a:(float(a)+180)%360),
               ('J1 placement offset','J1',2,lambda a:float(a.removesuffix('mm'))+1.75),('LED1 on wrong side','LED1',3,lambda a:'Bottom'if a=='Top'else'Top')]:
                altered=copy.deepcopy(cr)
                target=unique(q for q in altered if q[0]==ref)
                target[index]=str(action(target[index]));emit(cf,altered)
                expect(label,ori,['CPL position or angle'])
            altered=copy.deepcopy(cr);altered.append(cr[1]);emit(cf,altered);expect('duplicate CPL placement',ori)
            emit(cf,cr);altered=copy.deepcopy(br)
            unique(q for q in altered if 'R2'in re.split(r'\s*,\s*',q[1]))[3]='C9999999999';emit(bf,altered)
            expect('R2 SKU changed',ori,['BOM MPN or SKU'])
    report['cases']=len(report['detected'])+len(report['failed_to_detect'])
    report['assembly_tests']=bool(a.bom and a.cpl);report['status']='FAIL' if report['failed_to_detect']else'CHECKED'
    save('negative.json',report)
    assert report['status']=='CHECKED'
    say('mutations detected',len(report['detected']))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pcb',type=Path,required=True);p.add_argument('--cam',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--bom',type=Path);p.add_argument('--cpl',type=Path)
    p.add_argument('--reference',type=Path,default=Path(__file__).resolve().parent.parent/'components'/'mini_orientation.json')
    a=p.parse_args();run_tests(a,get(a))
if __name__=='__main__':main()
