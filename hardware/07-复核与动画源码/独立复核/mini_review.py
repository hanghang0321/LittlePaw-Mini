"""Independent physical audit for a four-layer Mini board with optional process frame.
No uploads. Call without -O. Coordinates in the result are absolute Gerber mm, y up.
"""
from mini_io import *
from mini_detail import detailed
from mini_marks import markings,d356
from bridge_review import bridge_check
if not __debug__:raise RuntimeError('Assertions required')
def shift_source(pads,routes,vias,unit,chips,zones,draw):
    measured=sorted(o.a for o in draw[CU[0]] if o.apt=='ViaPad')
    native=sorted(p for p,n in vias)
    assert len(measured)==len(native)>0
    delta=unique(sorted(set(gcoord(u-x,v-y)for (u,v),(x,y) in zip(measured,native))))
    def move(p):return gcoord(p[0]+delta[0],p[1]+delta[1])
    for p in pads:p['p']=move(p['p'])
    for q in routes:q.update(a=move(q['a']),b=move(q['b']))
    for c in chips.values():c['center']=move(c['center'])
    vias[:]=[(move(p),n)for p,n in vias]
    zones[:]=[(i,n,affinity.translate(g,*delta))for i,n,g in zones]
    return s.set_precision(affinity.translate(unit,*delta),1e-6),delta
def frame(h,panel,unit,draw,dr,base):
    a,b,c,d=unit.bounds
    assert abs(c-a-23.40)<EPS and abs(d-b-30.0)<EPS
    rounded=box(a+1.4,b+1.4,c-1.4,d-1.4).buffer(1.40,quad_segs=24)
    assert unit.symmetric_difference(rounded).area<.00001
    outside=unit.difference(panel).area
    framed=abs(panel.area-unit.area)>.0001
    assert outside<.0001,(outside,panel.bounds,unit.bounds)
    framepins=[f for f in dr if not unit.covers(Point(f.p))]
    marks={}
    for i in (0,3):
        for k in (CU[i],MASK[i]):
            ms=[o for o in draw[k]if o.kind=='flash' and not unit.covers(Point(o.a))]
            assert all(abs(m.d-(1.0 if k in CU else 2.0))<EPS and m.g.symmetric_difference(circle(m.a,m.d)).area<1e-9 and panel.contains(m.g) for m in ms)
            marks[k]=sorted(m.a for m in ms)
    assert all(marks[k]==marks[CU[0]] for k in marks)
    fp=h['panel']={'framed':framed,'bounds_mm':panel.bounds,'unit_mm':unit.bounds,'outside_area_mm2':outside,
        'frame_holes':[(q.p,q.dia)for q in framepins],'fiducial_centers':marks[CU[0]]}
    # Nominal body of WROOM-1 antenna, exposed USB mouth, and both actuator bands.
    antenna=box(a+2.70,d,c-2.70,d+6.40)
    usb=box(a+7.08,b-1.40,c-7.08,b)
    residue=panel.difference(unit)
    for label,shape in [('antenna',antenna),('usb',usb)]:
        overlap=residue.intersection(shape)
        fp[label+'_overlap_mm2']=overlap.area
        if overlap.area>.00001:issue(h,'frame overlaps '+label,overlap.area)
        if framed:fp[label+'_to_frame_mm']=shape.distance(residue)
    if not framed:
        assert not framepins and not marks[CU[0]] and panel.symmetric_difference(unit).area<.0001
        return dr
    assert all(g.role=='npth' and g.dia>=1.5 and panel.contains(g.shape) for g in framepins)
    for m in framepins:m.name='frame'
    assert len(marks[CU[0]])>=3 and len(framepins)>=3
    slots=[Polygon(x)for x in panel.interiors]
    segments=[g for g in s.get_parts(s.line_merge(unit.boundary.difference(panel.boundary))) if g.length>.001]
    tabs=[{'width_mm':g.length,'p0':xy(g.coords[0]),'p1':xy(g.coords[-1])} for g in segments]
    fp.update({'tabs':tabs,'slots':len(slots),'min_rail_mm':min(g.distance(panel.exterior)for g in slots)})
    if len(tabs)<3 or min((q['width_mm']for q in tabs),default=0)<3 or fp['min_rail_mm']<5:issue(h,'frame geometry',fp)
    return [d for d in dr if d.name!='frame']
def table(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return [[v.strip()for v in row]for row in csv.reader(f)if row]
def orientation(h,unit,panel,chips,reference,bom,cpl):
    data=json.loads(reference.read_text(encoding='utf8'));proof=data['proof']
    assert set(chips)==set(proof)
    a,b,c,d=unit.bounds;x0,y0=panel.bounds[:2]
    def top(p):return gcoord(a+p[0],d-p[1])
    def actual(p):
        x,y,u,v=expected_pad(p).bounds
        return p['pin'],*p['p'],round(u-x,6),round(v-y,6),p['net']or''
    def desired(t):return t['pin'],*top((t['x'],t['y'])),t['w'],t['h'],t['net']
    records={};counter=0
    for ref,m in proof.items():
        chip=chips[ref]
        # KiCad 10 reverse side uses the y-flipped local frame, face-view drawing x-flipped.
        face=chip['face'][0];ang=(180-chip['a'] if face=='B'else chip['a'])%360
        pick=top(m['pick']);refangle=m['angle']
        props=chip['props']
        if (props['MPN'],props['LCSC'])!=(m['mpn'],m['code']):issue(h,'native MPN or SKU',[ref,props,m['mpn'],m['code']])
        if face!=m['side']or angle_err(ang,refangle)>EPS or top(m['anchor'])!=chip['center']:issue(h,'placement anchor',[ref,ang,chip['center'],m['angle'],top(m['anchor'])])
        src=Counter(actual(p) for p in chip['pads'])
        exp=Counter(desired(t)for t in m['pads'])
        if src!=exp:issue(h,'native vs independent pad',[ref,list((src-exp).items()),list((exp-src).items())])
        counter+=len(chip['pads'])
        records[ref]=(pick[0]-x0,pick[1]-y0,chip['side'],ang,props['MPN'],props['LCSC'])
    info=h['orientation']={'independent_reference_lands':data['reference_lands'],'placement_frame_mm':panel.bounds,
        'native_pads_including_npth':counter,'parts':len(chips),'codes':len(set(t[-1]for t in records.values())),
        'sides':Counter(t[2]for t in records.values()),'sha256':sha(reference.read_bytes()),
        'engineering_pick_centers_sample':{r:records[r]for r in ('H3','J1','J2','U4','D1','Q1')}}
    if not bom and not cpl:
        issue(h,'BOM and CPL pending',True,True);return
    assert bom and cpl
    br=table(bom);cr=table(cpl)
    assert br[0]==['Comment','Designator','Footprint','LCSC Part #'],br[0]
    assert cr[0]==['Designator','Mid X','Mid Y','Layer','Rotation'],cr[0]
    assignments={};codes=defaultdict(set);placed={}
    for row in br[1:]:
        assert len(row)==4 and all(row)
        mpn,refs,fp,code=row
        assert re.fullmatch('C[0-9]+',code)
        codes[code].add((mpn,fp))
        for ref in re.split(r'\s*,\s*',refs):
            assert ref and ref not in assignments
            assignments[ref]=(mpn,code)
    assert all(len(q)==1 for q in codes.values())
    for row in cr[1:]:
        assert len(row)==5
        ref,x,y,side,ang=row
        assert ref and ref not in placed and side in ('Top','Bottom')
        placed[ref]=(float(x.removesuffix('mm')),float(y.removesuffix('mm')),side,float(ang))
    assert set(assignments)==set(placed)==set(chips)
    errors=[]
    for r,(x,y,side,ang,mpn,sku)in records.items():
        u,v,fs,fa=placed[r]
        err=hypot(u-x,v-y);errors.append(err)
        assert math.isfinite(fa+u+v)
        if err>.00072 or fs!=side or angle_err(fa,ang)>EPS:issue(h,'CPL position or angle',[r,records[r],placed[r]])
        if assignments[r]!=(mpn,sku):issue(h,'BOM MPN or SKU',[r,records[r],assignments[r]])
    info.update({'bom_items':len(assignments),'bom_skus':len(codes),'cpl_placements':len(placed),'max_cpl_mm':max(errors)})
def limits(h,dr):
    design={'min_distinct_net':.10,'npth_to_copper':.206,'edge_panel':.30,'edge_after_cut':.30,
       'via_ring':.12,'via_to_other_copper':.206,'component_ring':.20,'component_to_other_copper':.28,
       'via_drill_to_mask':.20,'via_annulus_to_mask':.09,'via_drill_to_smd':.20,'via_drill_to_paste':.20,
       'pad_to_pad':.15,'mask_to_mask':.10,'paste_to_paste':.10,'silk_to_mask':.15,'mask_gap_other_copper':.10}
    check={'min_clearance':.100,'via_annulus_to_mask':.10}
    holes={'via_to_via':.25,'via_to_other_hole':.25,'other_to_other_hole':.25}
    h['limits_mm']={**design,**holes,'track_width':.10,'silk_min_stroke':.15}
    h['conservative_review_mm']=check
    mm=h['geometry']
    for k,v in holes.items():
        if mm[k].get('mm',999)<v-1e-5:issue(h,k,[v,mm[k]])
    for d in dr:
        if d.role=='slot' and (d.dia<.5 or math.dist(d.a,d.b)+d.dia<2*d.dia-1e-6):issue(h,'PTH slot dimensions',d.name)
    for i,k in enumerate(CU):
        g=mm[k]
        for key,v in design.items():
            if key in g and g[key].get('mm',999)<v-.00001:issue(h,k+' '+key,[v,g[key]])
        for key,v in check.items():
            if key.endswith('to_other_copper') and i not in (1,2):continue
            if key in g and g[key].get('mm',999)<v-.00001:issue(h,k+' review '+key,[v,g[key]],True)
        if i in (1,2) and g['component_to_other_copper'].get('mm',999)<.30-1e-5:issue(h,'inner PTH hole clearance',g['component_to_other_copper'])
        if g['track_min'] and g['track_min']['w']<.10-EPS:issue(h,'track width',k)
        if not MASK[i]:continue
        if g['silk_min_stroke']is not None and g['silk_min_stroke']<.15-EPS:issue(h,'silk width',k)
        for key in ['pads_not_1to1_mask','apertures_crossing_two_copper_areas','paste_intersects_holes','nonplated_without_mask','paste_on_non_smd']:
            if g.get(key):issue(h,k+' '+key,g[key])
        if g['paste_outside_copper_area']>.00001 or g['paste_outside_mask_area']>.00001:issue(h,k+' uncovered stencil')
        if g['paste_area_min_ratio_at_0p10mm']<.66:issue(h,k+' stencil release at 0.10',g['paste_area_min_ratio_at_0p10mm'],True)
def get(a):
    assert (a.bom is None)==(a.cpl is None)
    out=a.out.resolve();out.mkdir(exist_ok=True,parents=True);core.BASE=out
    h={'failures':[],'notes':[],'inputs':{p.name:sha(p.read_bytes()) for p in (a.pcb,a.cam,a.bom,a.cpl,a.reference) if p and p.is_file()}}
    return h
def run(a,h):
    pads,routes,vias,unit,chips,zones=read_kicad(h,a.pcb)
    gg,draw,dr,panel=read_cam(h,a.cam)
    unit,offset=shift_source(pads,routes,vias,unit,chips,zones,draw)
    h['board']['cam_offset']=offset
    raw_draw=draw
    draw=isolate_balancing(h,raw_draw,unit,panel,dr)
    drills=frame(h,panel,unit,draw,dr,a.cam.parent)
    h['registration']=match_sources(gg,draw,drills,pads,routes,vias)
    verify_capsules(h,pads,drills)
    exact_regions(h,draw,zones)
    paste_mask_proof(h,draw,pads,chips,unit,a.pcb,offset)
    orientation(h,unit,panel,chips,a.reference,a.bom,a.cpl)
    markings(h,a.pcb,unit,chips,draw,offset)
    d356(h,getattr(a,'ipc',None),unit,chips,vias)
    say('verified traces, zones, component pads, mask and paste files',len(h['failures']))
    cu=[expose(draw[k])for k in CU];save('result.json',h)
    indices,nets=physical(h,cu,dr,pads,routes)
    graph_sanity(h,0,unit);zone_nets(h,indices,nets,zones);save('result.json',h)
    physical(h,cu,dr,pads,routes,erosion=.025,write_network=False);graph_sanity(h,.025,unit)
    save('result.json',h)
    measure(h,draw,dr,pads,routes,vias,panel,unit,cu,indices,nets)
    limits(h,dr)
    detailed(h,draw,dr,pads,routes,vias,unit,panel,indices,nets,zones,chips,a.pcb,offset)
    if h['panel']['framed']:bridge_check(h,unit,panel,draw,dr,chips,a.pcb,offset,cu,Path(__file__).resolve().parent/'expected_step.json')
    say('complete')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pcb',type=Path,required=True);p.add_argument('--cam',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--bom',type=Path);p.add_argument('--cpl',type=Path)
    p.add_argument('--ipc',type=Path)
    p.add_argument('--reference',type=Path,default=Path(__file__).resolve().parent.parent/'components'/'mini_orientation.json')
    a=p.parse_args();h=get(a)
    try:run(a,h)
    except Exception as exc:
        issue(h,'incomplete '+type(exc).__name__,str(exc));traceback.print_exc()
    h['result']='FAIL' if h['failures']else 'CHECKED'if a.cpl else 'GEOMETRY_ONLY'
    save('result.json',h)
    print(h['result'],len(h['failures']),'failures',len(h['notes']),'notes')
    for e in h['failures'][:6]+h['notes'][:4]:print(e['check'],str(e['data'])[:260])
    return int(bool(h['failures']))
if __name__=='__main__':raise SystemExit(main())
