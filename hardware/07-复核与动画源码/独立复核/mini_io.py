"""Mini native KiCad and CAM, metric coordinates x right, y up."""
import argparse, os, traceback, math
from shapely import affinity
import mini_geom as core
from mini_geom import *

TITLE='LittlePaw independent geometry and assembly audit'
if not __debug__:
    raise RuntimeError("Runtime assertions must be enabled")
EPS=.000005
FUNC=['Copper,L1,Top','Copper,L2,Inr','Copper,L3,Inr','Copper,L4,Bot',
      'Soldermask,Top','Soldermask,Bot','Paste,Top','Paste,Bot','Legend,Top','Legend,Bot',
      'Plated,1,4,PTH','NonPlated,1,4,NPTH','Profile,NP']
LABELS=CU+[MASK[0],MASK[3],PASTE[0],PASTE[3],SILK[0],SILK[3],'PTH.drl','NPTH.drl','Edge_Cuts.gm1']
CODES=dict(zip(FUNC,LABELS))
def issue(h,what,detail=True,warning=False):
    h['notes' if warning else 'failures'].append({'check':what,'data':detail})

def read_cam(h,path):
    if path.is_dir():
        data={x.name:x.read_bytes()for x in sorted(path.iterdir()) if x.is_file() and x.suffix.lower() in {Path(k).suffix for k in LABELS}.union({'.gbr'})}
    else:
        with ZipFile(path) as z:
            assert not z.testzip(),'CRC'
            assert len(z.namelist())==len(set(z.namelist())),'ZIP duplicates'
            data={x.filename:z.read(x)for x in z.infolist()if not x.is_dir()}
    h['gerber_members']={}
    gg={}
    for file,b in data.items():
        text=b.decode('utf-8-sig')
        function=unique(re.findall(r'TF\.FileFunction,([^*\r\n]+)',text))
        key=CODES[function]
        assert key not in gg and Path(file).suffix.lower() in (Path(key).suffix,'.gbr'),(key,file)
        gg[key]=text
        h['gerber_members'][file]={'function':function,'sha256':sha(b),'size':len(b)}
        if key in MASK:assert 'TF.FilePolarity,Negative' in text
        if key in PASTE or key in SILK:assert 'TF.FilePolarity,Positive' in text
    assert set(gg)==set(LABELS),sorted(set(gg)^set(LABELS))
    draw={k:gerber(gg[k])for k in LABELS[:-3]}
    assert all(o.dark for key in [PASTE[0],PASTE[3],MASK[0],MASK[3]]for o in draw[key])
    drill=holes(gg['PTH.drl'],True)+holes(gg['NPTH.drl'],False)
    assert all(d.dia>=.199999 and d.dia<8 for d in drill)
    return gg,draw,drill,profile(gg['Edge_Cuts.gm1'])

def extract(key,txt,depth):
    ind='\t'*depth
    return re.findall(r'\n'+ind+r'\('+key+r'\b.*?\n'+ind+r'\)',txt,re.S)
def token(key,txt,default=None):
    m=re.search(r'\('+key+r' ((?:"[^"]*"|[^)"])*)\)',txt)
    return m[1].strip('"')if m else default
def num(key,txt):
    return tuple(map(float,token(key,txt).split()))
def local(p,x,y,a):
    u,v=p;return kcoord(x+u*cos(a)+v*sin(a),y+v*cos(a)-u*sin(a))
def angle(p,q,side):
    return math.degrees(atan2(q[1]-p[1],(q[0]-p[0])*(-1 if side=='Bottom'else 1)))%360
def angle_err(a,b):return abs((a-b+180)%360-180)

def read_kicad(h,path):
    cadpads,routes,vias=cad(path)
    src=path.read_text(encoding='utf-8-sig')
    layers=unique(extract('layers',src,1))
    assert tuple(re.findall(r'\(\d+ "([^"]+\.Cu)"',layers))==names
    assert float(token('thickness',unique(extract('general',src,1))))==1.2
    for name,actual in [('via',len(vias)),('segment',len(routes)),('pad',len(cadpads))]:
        assert actual==len(re.findall(r'\n\t+\('+name+r'\b',src)),name
    assert not re.search(r'\n\t\(via (?:micro|blind|buried)|\((?:filling|capping) yes\)',src)
    units=[(kcoord(*num('start',q)),kcoord(*num('end',q)))for q in extract('gr_line',src,1)if token('layer',q)=='Edge.Cuts']
    g=s.line_merge(s.MultiLineString(units))
    assert g.geom_type=='LineString' and g.is_ring and g.is_simple
    board=Polygon(g)
    chips={}
    for fp in extract('footprint',src,1):
        props=dict(re.findall(r'\(property "([^"]+)" "([^"]*)"',fp))
        ref=props['Reference'];assert ref not in chips,ref
        x,y,*r=num('at',fp);attr=token('attr',fp,'').split()
        face=token('layer',fp);assert face in ('F.Cu','B.Cu')
        chips[ref]=dict(ref=ref,center=kcoord(x,y),a=r[0]if r else 0,face=face,
            side='Top'if face=='F.Cu'else'Bottom',attr=attr,props=props,
            fp=re.search(r'\(footprint "([^"]+)"',fp)[1],pads=[])
    for p in cadpads:
        chip=chips[p['ref']];chip['pads'].append(p)
        if p['kind']=='smd':assert chip['face']==names[p['i']],p
        if p['kind']!='np_thru_hole':assert p['net'],p
    for c in chips.values():
        c['active']='dnp'not in c['attr'] and 'exclude_from_bom'not in c['attr'] and any(p['kind']=='smd'for p in c['pads'])
    assert len(chips)==len(re.findall(r'\n\t\(footprint ',src))
    zones=[]
    for z in extract('zone',src,1):
        net=token('net',z)
        for pol in extract('filled_polygon',z,2):
            i=names.index(token('layer',pol))
            pts=[kcoord(float(x),float(y))for x,y in re.findall(r'\(xy ([\d.-]+) ([\d.-]+)\)',pol)]
            shape=Polygon(pts)
            if not shape.is_valid:shape=s.union_all(parts(s.make_valid(shape)))
            assert shape.is_valid and not shape.is_empty and net
            zones.append((i,net,shape))
    h['board']={'revision':token('rev',src),'kicad':token('generator_version',src),'layers':names,'thickness_mm':1.2,
        'outline_segments':len(units),'bounds':board.bounds,'area':board.area,'footprints':len(chips),'filled_polygons':len(zones),
        'active_smd':sum(c['active']for c in chips.values()),'DNP':sorted(c['ref']for c in chips.values() if 'dnp'in c['attr'])}
    assert len(zones)==len(re.findall(r'\n\t+\(filled_polygon\b',src)) and zones
    return cadpads,routes,vias,board,chips,zones

def expected_pad(p):
    x,y=p['p'];w,t=p['wh']
    if p['shape']=='rect':g=box(x-w/2,y-t/2,x+w/2,y+t/2)
    elif p['shape']=='circle':
        assert abs(w-t)<EPS
        return circle((x,y),w)
    elif p['shape']=='roundrect':
        rr=min(w,t)*p['rr']
        assert 0<rr<min(w,t)/2
        g=box(x-w/2+rr,y-t/2+rr,x+w/2-rr,y+t/2-rr).buffer(rr,quad_segs=Q)
    elif p['shape']=='oval':
        dx=max(0,(w-t)/2);dy=max(0,(t-w)/2);g=capsule((x-dx,y-dy),(x+dx,y+dy),min(w,t))
    else:raise ValueError(p)
    return affinity.rotate(g,p['angle'],origin=(x,y))

def parse_dxf(path):
    txt=path.read_text(encoding='utf8').split('ENTITIES\n')[1].split('ENDSEC')[0]
    ents=re.split(r'(?m)^\s*0\s*\n(?=LWPOLYLINE|CIRCLE)',txt)
    polys=[];circles=[]
    for q in ents:
        if not q.strip():continue
        fields=q.strip().splitlines()
        kind=fields.pop(0)
        props=defaultdict(list)
        for key,val in zip(fields[::2],fields[1::2]):
            props[int(key)].append(val.strip())
        if kind=='LWPOLYLINE':
            assert props[70]==['1'] and len(props[10])==len(props[20])==int(props[90][0]) and 42 not in props
            p=Polygon([(float(x),float(y)) for x,y in zip(props[10],props[20])]);assert p.is_valid
            polys.append(p)
        else:
            assert kind=='CIRCLE'
            circles.append(tuple(float(props[h][0])for h in [10,20,40]))
    polys=sorted(polys,key=lambda q:-q.area)
    return polys[0].difference(s.union_all(polys[1:])),sorted(circles)


def split_windows(path,offset):
    """Read native thermal paste partitions, including the filled rectangle strokes."""
    rr=defaultdict(list);txt=path.read_text('utf8')
    for fp in extract('footprint',txt,1):
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        x,y,*r=num('at',fp);theta=radians(r[0]if r else 0)
        for q in extract('fp_rect',fp,2):
            layer=token('layer',q)
            if layer not in ('F.Paste','B.Paste'):continue
            p0=num('start',q);p1=num('end',q)
            pts=[local((u,v),x,y,theta)for u,v in [(p0[0],p0[1]),(p1[0],p0[1]),(p1[0],p1[1]),(p0[0],p1[1])]]
            g=affinity.translate(Polygon(pts),*offset);assert token('fill',q)=='yes'
            w=float(token('width',q))
            if w:g=g.buffer(w/2,quad_segs=Q)
            rr[0 if layer=='F.Paste'else 3].append((ref,g))
    return rr

def exact_regions(h,draw,zones):
    results={}
    for i,k in enumerate(CU):
        ger=[o.g for o in draw[k]if o.apt=='Conductor'and o.kind=='region']
        src=[(n,g)for j,n,g in zones if j==i]
        assert len(ger)==len(src),(k,len(ger),len(src))
        trees=Index(ger);seen=set();err=[]
        for net,g in src:
            candidates=[j for j in trees.cover(g.representative_point()) if j not in seen]
            assert candidates,(i,net,g.bounds)
            j=min(candidates,key=lambda j:g.symmetric_difference(ger[j]).area)
            d=g.symmetric_difference(ger[j]).area;err.append(d)
            assert d<1e-6,(i,net,d,g.bounds)
            seen.add(j)
        results[k]={'regions':len(ger),'net_zones':Counter(n for n,g in src),'max_diff_area_mm2':max(err,default=0)}
    h['zones']=results

def verify_capsules(h,pads,dr):
    for p in [q for q in pads if q['drill']]:
        d=unique(x for x in dr if x.name==p['name']and math.dist(x.p,p['p'])<.00072)
        w,t=p['drill']
        if abs(w-t)<EPS:assert d.a==d.b
        else:
            a=radians(p['angle']+(90 if t>w else 0));u=abs(w-t)*.5
            x,y=p['p'];ideal=capsule((x-u*cos(a),y-u*sin(a)),(x+u*cos(a),y+u*sin(a)),min(t,w))
            assert d.shape.hausdorff_distance(ideal)<.00072,p
    h['slot_axis_and_size_verified']=sum(d.a!=d.b for d in dr)

def paste_mask_proof(h,draw,pads,chips,unit,pcb,offset):
    windows=split_windows(pcb,offset);out=h['artwork']={}
    for i,k in enumerate(CU):
        objs=[o for o in draw[k] if o.apt in ('SMDPad','ComponentPad')]
        boardpads=[p for p in pads if p['kind']=='thru_hole' or p['kind']=='smd' and p['i']==i]
        assert len(objs)==len(boardpads),(k,len(objs),len(boardpads))
        for o in draw[k]:
            assert (o.kind,o.apt) in {('line','Conductor'),('region','Conductor'),('region','SMDPad'),('flash','SMDPad'),('flash','ComponentPad'),('flash','ViaPad'),('flash',None)},(k,o.kind,o.apt)
            if o.apt is None:assert i in (0,3) and not unit.covers(Point(o.a))
        idx=Index([o.g for o in objs]);matched=set();errs=[]
        for p in boardpads:
            j=unique(idx.cover(p['p']));assert j not in matched
            matched.add(j)
            expected=expected_pad(p);obj=objs[j]
            assert obj.apt==('SMDPad'if p['kind']=='smd'else'ComponentPad')
            err=expected.symmetric_difference(obj.g).area;errs.append(err)
            assert err<.00003 and expected.hausdorff_distance(obj.g)<.000005,(k,p,err,expected.bounds,obj.g.bounds)
        out[k]=dict(component_pads=len(boardpads),max_pad_difference_mm2=max(errs))
        if i not in (0,3):continue
        md=expose(draw[MASK[i]]);pt=expose(draw[PASTE[i]])
        masks=[expected_pad(p)for p in boardpads if 'Mask'in p['layers']]
        masks.extend(expected_pad(p)for p in pads if p['kind']=='np_thru_hole'and'Mask'in p['layers'])
        masks.extend(circle(o.a,2)for o in draw[k]if o.apt is None)
        pastes=[(p['ref'],expected_pad(p))for p in boardpads if 'Paste'in p['layers']]
        pastes.extend(windows[i])
        for ref,g in pastes:assert chips[ref]['active'],(ref,'DNP paste')
        raw=parts(pt);ix=Index(raw);used=set();deltas=[];per=Counter()
        for ref,g in pastes:
            j=unique(ix.cover(g.representative_point()));assert j not in used,(ref,j)
            err=g.symmetric_difference(raw[j]).area
            if err>.00003 or g.hausdorff_distance(raw[j])>.000005:issue(h,'stencil mismatch',[k,ref,err,g.bounds,raw[j].bounds])
            used.add(j);deltas.append(err);per[ref]+=1
        assert len(used)==len(raw),(k,'extra paste',len(used),len(raw))
        assert set(per)=={r for r,c in chips.items()if c['active'] and c['face']==names[i]}
        ix=Index(parts(md));used=set();merr=[]
        for g in masks:
            j=unique(ix.cover(g.representative_point()));assert j not in used,(k,'merged mask',j,g.bounds)
            err=g.symmetric_difference(ix.geom[j]).area
            if err>.00003 or g.hausdorff_distance(ix.geom[j])>.000005:issue(h,'mask mismatch',[k,err,g.bounds,ix.geom[j].bounds])
            used.add(j);merr.append(err)
        assert len(used)==len(ix.geom),(k,'extra mask',len(used),len(ix.geom))
        out[k].update({'mask_openings':len(masks),'max_mask_difference_mm2':max(merr,default=0),'paste_windows':len(raw),
            'max_paste_difference_mm2':max(deltas,default=0),'split_paste_footprints':Counter(r for r,g in windows[i]),'placed_parts':len(per)})

def graph_sanity(h,stress,unit):
    c=h['connectivity' if not stress else 'stress_'+str(stress)]
    for k in ('shorts','opens','broken_barrels','missing_pads','missing_traces'):
        if c[k]:issue(h,'copper '+k,{'inset':stress,'offenders':c[k]})
    if not(c['physical_nets']==c['input_nets']==c['assigned_nets']):issue(h,'net count mismatch',stress)
    unassigned=c['unassigned_copper_mm2_over_0.0005']
    unclaimed=[(i,a,p)for i,a,p in unassigned if unit.contains(Point(p))]
    c['unit_unassigned_over_0.0005']=unclaimed
    if unclaimed:issue(h,'unclaimed copper within board',(stress,unclaimed),bool(stress))
    if len(unassigned)-len(unclaimed)!=2*len(h['panel']['fiducial_centers']):issue(h,'unmatched frame copper',stress)

def zone_nets(h,indices,nets,zones):
    n=0
    for i,net,g in zones:
        ids=indices[i].overlap(g)
        if not ids or any(nets.get((i,a))!=net for a in ids):issue(h,'zone physical net mismatch',[names[i],net,g.bounds,[nets.get((i,a))for a in ids]])
        else:n+=1
    h['physically_verified_zones']=n


def isolate_balancing(h,draw,unit,panel,dr):
    """Perform an exact constructive proof. The auxiliary frame copper must be
    disjoint from all active unit copper even after 25 um isotropic widening.
    Its dark/clear draw order and the actual final extent on each layer are verified.
    """
    if panel.symmetric_difference(unit).area<1e-4:return draw
    gr={**draw};all_metal=[];actual={}
    extra={};mh=[d for d in dr if not unit.covers(Point(d.p))]
    md=[o.a for o in draw[MASK[0]] if o.dark and o.kind=='flash' and not unit.covers(Point(o.a))]
    main_marks=s.union_all([circle(p,1.)for p in md])
    antenna=box(unit.bounds[0]+2.7,unit.bounds[3],unit.bounds[2]-2.7,unit.bounds[3]+6.40)
    for i,k in enumerate(CU):
        inside=[];fiducials=[];balance=[]
        for o in draw[k]:
            if o.g.intersects(unit):
                assert o.dark and unit.buffer(EPS).covers(o.g),(k,'outside unit')
                inside.append(o)
            elif o.kind=='flash' and o.dark:fiducials.append(o)
            else:balance.append(o)
        assert all(o.apt is None and ((o.kind=='region'and o.dark)or(o.kind=='flash'and not o.dark))for o in balance)
        gr[k]=inside+fiducials;aux=expose(balance);raw=expose(draw[k]);main=expose(gr[k])
        assert all(o.dark for o in gr[k])
        assert aux.intersection(main).area<1e-8
        assert raw.symmetric_difference(main.union(aux)).area<1e-6
        if i in (0,3):
            assert expose(fiducials).symmetric_difference(main_marks).area<.00001
        else:assert not fiducials
        if aux.is_empty:continue
        assert panel.buffer(EPS).covers(aux)
        clearance=min(aux.distance(Point(p))for p in md)
        tooling=min(aux.distance(x.shape)for x in mh)
        info=extra[k]={'area_mm2':round(aux.area,6),'polygons':len(parts(aux)),'inner_to_mark_center_min_mm':round(clearance,5),
             'tooling_hole_to_fill_min_mm':round(tooling,5),'outer_to_cut_edge_min_mm':round(aux.distance(panel.boundary),6),
             'active_copper_to_fill_min_mm':round(aux.distance(expose(inside)),6),'fill_to_antenna_min_mm':round(aux.distance(antenna),6),
             'full_final_artwork_xor_mm2':round(raw.symmetric_difference(main.union(aux)).area,9)}
        if min(clearance-3.5,tooling-.5,aux.distance(panel.boundary)-.30,aux.distance(expose(inside))-.30)<-EPS:issue(h,k+' frame spacing',info)
        if min(aux.distance(antenna),main_marks.distance(antenna))<15-EPS:issue(h,k+' antenna to frame copper',[aux.distance(antenna),main_marks.distance(antenna)],True)
        all_metal.append(aux)
        actual[k]=raw
    if extra:
        assert len(extra)==4
        assert all(g.symmetric_difference(all_metal[0]).area<1e-6 for g in all_metal)
        h['balance_copper']=extra
        h['balance_description']='Auxiliary carrier fill proven disjoint from unit before net tracing. Fiducials retained in copper graph.'
    return gr
