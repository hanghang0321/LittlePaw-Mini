"""Additional analytical hole separation and surface land tests, independent of facetted drill outlines."""
from mini_io import *
def proof(h,draw,pads,vias,dr):
    def axis(d):return Point(d.p)if d.a==d.b else LineString([d.a,d.b])
    ag=[axis(d)for d in dr];vlist=[(j,d)for j,d in enumerate(dr)if d.role=='via']
    g=defaultdict(list);shapes=[];labels=[]
    for i in (0,3):
        for p in pads:
            if p['kind']=='smd'and p['i']==i:
                shapes.append(expected_pad(p));labels.append((p['name'],names[i],p['p']))
    idxt=STRtree(shapes);rounding=[]
    for j,d in vlist:
        k=int(d.name[3:])-1
        ideal=Point(vias[k][0]);v=ag[j];rounding.append((v.distance(ideal),d.name,d.p))
        for index in idxt.query(v,predicate='dwithin',distance=.60):
            pad=shapes[index]
            g['hole_edge_to_SMD'].append((v.distance(pad)-d.dia/2,d.name,d.p,*labels[index]))
            g['via_land_to_SMD'].append((ideal.distance(pad)-.225,d.name,vias[k][0],*labels[index]))
        for m in sorted(set(idxt.nearest(pt) for pt in (v,ideal))):
            assert min(v.distance(shapes[m])-d.dia/2,ideal.distance(shapes[m])-.225)>0,(d.name,labels[m])
    # Vectorised GEOS line or point distances subtract exact radii of swept cutters.
    for j,d in enumerate(dr):
        if j+1==len(dr):continue
        for k,sep in enumerate(s.distance(ag[j],ag[j+1:]),j+1):
            e=dr[k]
            mm=float(sep)-(d.dia+e.dia)*.5
            group=['nonvia_to_nonvia','via_to_nonvia','via_to_via'][int(d.role=='via')+int(e.role=='via')]
            g[group].append((mm,d.name,d.p,e.name,e.p))
    out={k:min(v,key=lambda q:q[0])for k,v in g.items()}
    worst=max(rounding,key=lambda v:v[0])
    out.update({'max_via_drill_center_delta':worst,'min_analytic_annulus':.125-worst[0],
        'compared_hole_pairs':len(dr)*(len(dr)-1)//2,'holes_including_rails':len(dr),'SMD_lands':len(shapes),
        'vias':len(vlist),'SMD_intersected_by_via':0,'slot_or_drill_counts':Counter(d.role for d in dr)})
    for key,req in {'via_to_via':.25,'via_to_nonvia':.25,'nonvia_to_nonvia':.45,
                    'hole_edge_to_SMD':.2,'via_land_to_SMD':.09}.items():
        if out[key][0]<req-1e-6:issue(h,'exact hole gap '+key,[req,out[key]])
    if out['via_to_nonvia'][0]<.45-1e-6:issue(h,'inspect via to component hole gap',out['via_to_nonvia'],True)
    if out['min_analytic_annulus']<.12:issue(h,'exact annulus',out['min_analytic_annulus'])
    h['analytic_holes']=out

def body_shapes(path,offset):
    """Nominal body boxes from graphical Fab rectangles; actual tops checked separately."""
    rr={};txt=path.read_text('utf8')
    for fp in extract('footprint',txt,1):
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        x,y,*r=num('at',fp);theta=radians(r[0]if r else 0);sh=[]
        for q in extract('fp_rect',fp,2):
            layer=token('layer',q)
            if layer not in ('F.Fab','B.Fab'):continue
            p0=num('start',q);p1=num('end',q)
            pts=[local((u,v),x,y,theta)for u,v in [(p0[0],p0[1]),(p1[0],p0[1]),(p1[0],p1[1]),(p0[0],p1[1])]]
            sh.append(affinity.translate(Polygon(pts),*offset))
        assert sh,ref
        rr[ref]=s.union_all(sh)
    return rr

def detailed(h,draw,dr,pads,routes,vias,unit,panel,indices,nets,zones,chips,path,offset):
    proof(h,draw,pads,vias,dr)
    x0,y0,x1,y1=unit.bounds
    def local_xy(p):return xy((p[0]-x0,y1-p[1]))
    gnd=[];all_cu=[]
    for i in range(4):
        all_cu.append(s.union_all(indices[i].geom))
        gnd.append(s.union_all([g for j,g in enumerate(indices[i].geom)if nets.get((i,j))=='GND']))
    gndvias=[(d.net,d.p)for d in dr if d.net=='GND'and d.role in ('via','slot','pin')]
    def earth_distance(p):
        return round(min([math.dist(p,r)for n,r in gndvias]or[1e4]),6)
    tracks=['D_P','D_N','USB_P','USB_N','MCLK','MCLK_SRC','BCLK','BCLK_SRC','LRCK','I2S_RX','I2S_TX',
            'LX1','LX2','PA_OUT_N','PA_OUT_P','SPK_N','SPK_P','VBUS','SYS','V33','A30']
    report=h['return_plane']={}
    for n in tracks:
        nr=[q for q in routes if q['net']==n]
        if not nr:continue
        vv=[(local_xy(p),earth_distance(p))for p,t in vias if t==n]
        result=report[n]={'layer_details':{},'via_to_nearest_ground_mm':vv}
        for i in (0,1,2,3):
            ts=[q for q in nr if q['i']==i]
            if not ts:continue
            lengths=[LineString([q['a'],q['b']])for q in ts]
            width=s.union_all([capsule(t['a'],t['b'],t['w'])for t in ts])
            pathset=s.union_all(lengths)
            ref=1 if i in (0,2)else 2
            lost=pathset.difference(gnd[ref])
            missing=[{'mm':round(q.length,6),'from':local_xy(q.coords[0]),'to':local_xy(q.coords[-1])}for q in s.get_parts(lost)if q.length>EPS]
            result['layer_details'][names[i]]={'reference':names[ref],'segments':len(ts),'widths_mm':sorted({t['w']for t in ts}),
                'centerline_sum_mm':round(sum(t.length for t in lengths),6),'unique_projection_mm':round(pathset.length,6),
                'centerline_off_GND_mm':round(lost.length,6),'centerline_off_GND_segments':missing,
                'track_area_off_GND_mm2':round(width.difference(gnd[ref]).area,8),
                'min_centerline_ground_boundary_mm':round(pathset.distance(gnd[ref].boundary),6)}
        if n in ['D_P','D_N','USB_P','USB_N']:
            if vv or set(result['layer_details'])!={'F.Cu'}:issue(h,'USB vias or layer change',n)
            if result['layer_details'].get('F.Cu',{}).get('centerline_off_GND_mm',0)>.001:issue(h,'USB ground reference inspection',n,True)
    h['layer_areas_mm2']={names[i]:{'unit_copper':round(all_cu[i].intersection(unit).area,5),'unit_ground':round(gnd[i].intersection(unit).area,5),
        'unit_ground_percent_after_drill':round(100*gnd[i].intersection(unit).area/unit.area,3)} for i in range(4)}
    eps={};paste_by={i:parts(expose(draw[PASTE[i]]))for i in (0,3)}
    for r,pin in [('U1','11'),('U4','41'),('U6','21'),('U8','33')]:
        ps=[p for p in chips[r]['pads']if p['pin']==pin]
        assert ps and all(x['net']=='GND'for x in ps)
        lands=s.union_all([expected_pad(t)for t in ps]);side=ps[0]['i']
        paste=[p for p in paste_by[side] if p.intersects(lands)]
        nearby=[(local_xy(d.p),round(d.shape.distance(lands),5))for d in dr if d.role=='via'and d.net=='GND'and d.shape.distance(lands)<1]
        eps[r]={'pin':pin,'lands':len(ps),'side':names[side],'paste_windows':len(paste),'stencil_fraction':round(sum(t.area for t in paste)/lands.area,6),
                'GND_drills_within_1mm':nearby,'drills_touching_copper':[q.name for q in dr if lands.intersects(q.shape)],
                'non_GND_at_center':[p['name'] for p in ps if not gnd[side].covers(Point(p['p']))]}
        row=eps[r]
        if row['drills_touching_copper']or row['non_GND_at_center']:issue(h,'exposed pad',row)
        if not .5<row['stencil_fraction']<.95:issue(h,'inspect thermal stencil',r,True)
    h['EP']=eps
    bodies=body_shapes(path,offset);tables={}
    for r,c in chips.items():
        g=bodies[r];rs=[expected_pad(p)for p in c['pads']if p['kind']!='np_thru_hole']
        if not rs:continue
        pads1=s.union_all(rs)
        tables[r]={'body':g,'pad':pads1,'both':pads1.union(g),'side':c['face'],'kind':r}
    for r,g in bodies.items():
        residual=panel.difference(unit)
        if residual.intersection(g).area>.00001:issue(h,'frame hits nominal body',[r,g.bounds])
    zones_index={i:s.union_all([g for k,n,g in zones if i==k and n=='GND'])for i in (0,3)}
    thermals=[]
    for r,c in chips.items():
        if not r.startswith(('C','LED')):continue
        p=[p for p in c['pads'] if p['net']=='GND' and min(p['wh'])>=.75]
        for q in p:
            g=expected_pad(q);z=zones_index[q['i']]
            band=g.buffer(.08,join_style='mitre').boundary
            thermals.append([q['name'],round(g.intersection(z).area/g.area,5),round(band.intersection(z).length/band.length,5)])
    h['0603_or_larger_ground_pad_zone_fraction_band']=thermals
    cells=[]
    for k,i in enumerate((0,3)):
        refs=[r for r in tables if tables[r]['side']==names[i]]
        pads0=[p for p in pads if p['kind']=='smd' and p['i']==i]
        ge=[expected_pad(p)for p in pads0]
        widths=Counter((p['ref'],min(p['wh']))for p in pads0 if min(p['wh'])<.25-EPS)
        local=closest(ge,labels=[p['ref']for p in pads0],tolerance=1.5,different=True)
        gap=closest(ge,labels=[p['name']for p in pads0],tolerance=1.5)
        hs=h.setdefault('placement',{})[names[i]]={'placed':len(refs),'narrow_pad_widths_under_0p25':[[r,w,n]for (r,w),n in sorted(widths.items())],
                'minimum_different_SMD_footprint_lands':local,'minimum_SMD_land_gap':gap}
        if gap['mm']<.20-1e-5:issue(h,names[i]+' SMT gap below 0.20 recommendation',gap,True)
        for u,r in enumerate(refs):
            for v in refs[u+1:]:
                q=[tables[r][n].distance(tables[v][n])for n in ('body','pad','both')]
                if min(q)>3+EPS:continue
                if q[0]<EPS:issue(h,'nominal body contact',[r,v,q])
                cells.append([r,v,names[i],*[round(mm,5)for mm in q]])
    ordered=sorted(cells,key=lambda q:q[-1])
    with (core.BASE/'placement_gaps.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['A','B','side','Fab_body_mm','pad_to_pad_mm','body_and_lands_mm']);w.writerows(ordered)
    h['placement']['closest_body']=min(cells,key=lambda q:q[3])
    h['placement']['closest_combined']=ordered[0]
    h['placement']['qfn_neighbors_below_1mm']=[q for q in ordered if any(v in ('U1','U6','U8')for v in q[:2]) and q[-1]<1-EPS]
