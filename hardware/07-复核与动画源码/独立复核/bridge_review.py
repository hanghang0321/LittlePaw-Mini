"""Evaluate actual framed Mini Gerber cuts using nominal Gerber, Fab and STEP envelopes.
All calculations are metric. This utility cannot drive a machine.
"""
from mini_detail import *
from itertools import combinations
from xml.sax.saxutils import escape as xml
def objects_from_step(h,path,chips,models):
    data=json.loads(models.read_text('utf8'))
    raw=path.read_text('utf8')
    checked={};mapping={};boxes={};heights={}
    for fp in extract('footprint',raw,1):
        ref=re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
        m=unique(extract('model',fp,2))
        name=Path(re.search(r'\(model "([^"]+)"',m)[1]).name
        assert name in data and re.findall(r'\(xyz ([\d .-]+)\)',m)==['0 0 0','1 1 1','0 0 0'],ref
        f=path.parent/'3D'/name
        if f.is_file():
            checked.setdefault(name,sha(f.read_bytes())if name not in checked else checked[name])
            assert checked[name]==data[name]['sha256'],name
        mapping[ref]=name
        x0,y0,z0,x1,y1,z1=data[name]['bounds'];c=chips[ref];g=box(x0,y0,x1,y1)
        if c['face'][0]=='B':g=affinity.scale(g,1,-1,origin=(0,0))
        g=affinity.rotate(g,c['a'],origin=(0,0))
        boxes[ref]=affinity.translate(g,*c['center']);heights[ref]=z1
    assert set(chips)==set(mapping)
    h['step']={'assembly_count':len(mapping),'model_count':len(set(mapping.values())),'checked_native_hashes':checked,
           'projection_sha256':sha(models.read_bytes()),'tallest':{q:max([(heights[r],r)for r,c in chips.items()if c['face'][0]==q])for q in ['F','B']}}
    if set(mapping.values())!=set(checked):issue(h,'missing 3D source hashes',sorted(set(mapping.values())-set(checked)),True)
    return boxes,heights
def bridge_check(h,unit,panel,draw,dr,chips,path,offset,cu,models):
    fp=h['panel']
    if not fp['framed']:return
    ob=fp['routing']={};u0,v0,u1,v1=unit.bounds;x0,y0,x1,y1=panel.bounds
    def datum(g):
        return affinity.scale(affinity.translate(g,-u0,-v1),1,-1,origin=(0,0))
    def xy0(p):return xy((p[0]-u0,v1-p[1]))
    def mm(v):return round(float(v),6)
    w=x1-x0;hg=y1-y0
    if min(w,hg)<70-EPS or max(w,hg)>510+EPS or min(w,hg)>460+EPS:issue(h,'Standard SMT envelope',panel.bounds)
    marks=fp['fiducial_centers'];frameholes=fp['frame_holes']
    md=[Point(p)for p in marks];hf=[circle(p,d)for p,d in frameholes]
    ob['fiducial_edge_mm']=min(m.distance(panel.boundary)for m in md)
    ob['fiducial_to_tooling_drill_mm']=min((m.distance(p)for m in md for p in hf),default=0)
    ob['fiducial_pair_mm']=min(m.distance(q)for m,q in combinations(md,2))
    ob['fiducial_hull_mm2']=s.MultiPoint(md).convex_hull.area
    def symmetric(pts):
        s0={tuple(xy(t))for t in pts}
        return s0=={tuple(xy((x0+x1-a,y0+y1-b)))for a,b in pts}
    ob['marks_centrally_symmetric']=symmetric(marks);ob['holes_centrally_symmetric']=symmetric([p for p,d in frameholes])
    if ob['fiducial_edge_mm']<3.85-EPS or ob['fiducial_to_tooling_drill_mm']<3-EPS or ob['fiducial_pair_mm']<4-EPS or ob['fiducial_hull_mm2']<1:issue(h,'fiducial room',ob)
    if ob['marks_centrally_symmetric']:issue(h,'fiducial symmetry')
    if ob['holes_centrally_symmetric']or len(frameholes)!=4 or any(abs(d-2)>EPS for p,d in frameholes):issue(h,'review tooling hole pattern',frameholes,True)
    bodies=body_shapes(path,offset)
    if models and models.is_file():steps,heights=objects_from_step(h,path,chips,models)
    else:steps={};heights={}
    residual=panel.difference(unit)
    projected=[]
    for r,c in chips.items():
        face=c['face'][0]
        if r in steps:
            g=steps[r];projected.append((r,face,'STEP',g))
            if residual.intersection(g).area>1e-5:issue(h,'STEP projection overlaps panel',[r,g.bounds])
        projected.append((r,face,'Fab',bodies[r]))
        for q in c['pads']:
            if q['kind']=='np_thru_hole':continue
            for f in ('FB'if q['kind']=='thru_hole'else face):projected.append((r,f,'pad '+q['pin'],expected_pad(q)))
    ob['projected_objects']=len(projected)
    ob['body_to_frame_mm']={r:mm(min(g.distance(residual)for ref,f,t,g in projected if ref==r and t in ('Fab','STEP')))for r in ['U4','Key4','Key5','J2','MIC1','MIC2','H3','J1']}
    ob['board_edge_overhang_mm']={}
    for ref in ['U4','Key4','Key5','J2']:
        g=s.union_all([q for r,f,t,q in projected if r==ref and t in ('Fab','STEP')]);a,b,c,d=g.bounds
        ob['board_edge_overhang_mm'][ref]=mm(max(u0-a,v0-b,c-u1,d-v1))
    diameters=(1.6,2.0);lead=0.;drift=.15
    cutters={d:[]for d in diameters};rows=[];tabinfo=[]
    for tab in fp['tabs']:
        x,y=tab['p0'];xx,yy=tab['p1']
        if abs(x-xx)>1e-4 or min(abs(x-u0),abs(x-u1))>1e-4:issue(h,'non-side tab requires separate analysis',tab);continue
        sign=-1 if abs(x-u0)<.001 else 1
        side='L'if sign==-1 else'R'
        a,b=sorted((y,yy))
        spine=LineString([(x+sign*1.3,a),(x+sign*1.3,b)])
        tab['measured_waist_mm']=mm(spine.intersection(residual).length)
        tab['start_y_mm']=mm(v1-b);tab['end_y_mm']=mm(v1-a)
        tabinfo.append((side,mm(v1-b),mm(v1-a),sign,x))
    tabinfo.sort()
    for i,(side,ystart,ystop,sign,x)in enumerate(tabinfo):
        for diam in diameters:
            bx=x+sign*diam/2;yr=v1-ystart+lead;yl=v1-ystop-lead
            ray=LineString([(bx,yr),(bx,yl)]);sweep=capsule((bx,yr),(bx,yl),diam)
            cutters[diam].append(sweep)
            row={'bridge':side+str(i+1),'start_y':ystart,'end_y':ystop,'width':mm(ystop-ystart),'cutter':diam,
                 'axis_x':mm(bx-u0),'axis_start_y':mm(ystart-lead),'axis_end_y':mm(ystop+lead)}
            for f in ('F','B'):
                q=min((ray.distance(g)-diam/2,r,t)for r,face,t,g in projected if f==face)
                row[f+'_min']=mm(q[0]);row[f+'_ref']=q[1];row[f+'_feature']=q[2]
                c=min((ray.distance(g)-3.175/2,r,t)for r,face,t,g in projected if f==face)
                row[f+'_shank']=mm(c[0]);row[f+'_shank_ref']=c[1]
                clashes={r for r,face,t,g in projected if f==face and ray.distance(g)<3.175/2+drift}
                row[f+'_shank_clearance_height']=max((heights.get(r,0)for r in clashes),default=0)
            row['placement_margin']=mm(min(row['F_min'],row['B_min'])-drift)
            row['copper_edge']=mm(min(g.distance(sweep)for g in cu))
            row['hole_edge']=mm(min(d.shape.distance(sweep)for d in dr))
            row['entry_sweep_area']=mm(sum(circle((bx,y),diam).intersection(panel).area for y in (yr,yl)))
            row['lost_board_area']=mm(sweep.intersection(unit).area)
            row['nominal_cut_area']=mm(sweep.intersection(panel).area)
            rows.append(row)
    cases={}
    for d,tools in cutters.items():
        g=s.union_all(tools);after=panel.difference(g)
        pieces=parts(after);active=[q for q in pieces if q.covers(unit.centroid)]
        rem=active[0].symmetric_difference(unit).area if len(active)==1 else -1
        subset=[q for q in rows if q['cutter']==d]
        if not subset:continue
        cases[d]={'nominal_pieces':len(pieces),'board_error_mm2':mm(rem),
            'min_tool_to_parts':min(min(z['F_min'],z['B_min'])for z in subset),'min_after_0.15mm_allowance':min(z['placement_margin']for z in subset),
            'min_copper_to_tool_mm':min(z['copper_edge']for z in subset),'min_hole_to_tool_mm':min(z['hole_edge']for z in subset),
            'max_entry_occupancy_mm2':max(z['entry_sweep_area']for z in subset),
            'shank_3p175_would_collide':any(min(z['F_shank'],z['B_shank'])<drift for z in subset)}
        c=cases[d];c['reference_ok']=len(pieces)==2 and 0<=rem<.0001 and c['min_after_0.15mm_allowance']>.05 and c['min_copper_to_tool_mm']>=.2-EPS and c['max_entry_occupancy_mm2']<.0001
    ob['cutters']=cases
    if not any(c['reference_ok']for c in cases.values()):issue(h,'no usable reference cutter',cases)
    if rows:
        with (core.BASE/'bridge_clearances.csv').open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    if not cases:return
    use=next((k for k,c in cases.items()if c['reference_ok']),next(iter(cases)))
    ob['drawn_diameter']=use
    draw_figure(unit,panel,projected,cutters[use],[r for r in rows if r['cutter']==use],use,datum,fp)
def draw_figure(unit,panel,objects,swath,rows,diameter,datum,fp):
    scale=15.0
    def aspath(g):
        out=[]
        for p in parts(g):
            for q in [p.exterior,*p.interiors]:
                out.append('M'+' L'.join('%.5f,%.5f'%(x,y)for x,y in q.coords)+' Z')
        return ' '.join(out)
    def shape(g,fill,line='none',lw=.025,op=1):
        return f'<path d="{aspath(datum(g).intersection(box(-4.4,-8.4,27.8,33.4)))}" fill="{fill}" stroke="{line}" stroke-width="{lw}" fill-rule="evenodd" opacity="{op}"/>'
    def text0(x,y,t,size=.59,color='#163755',anchor='middle',wt=500):
        return f'<text transform="translate({x},{y}) scale(0.01)" x="0" y="0" text-anchor="{anchor}" fill="{color}" font-size="{round(size*100)}" font-weight="{wt}">{xml(str(t))}</text>'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1260" height="904" viewBox="0 0 84 60.267" font-family="Microsoft YaHei"><rect width="84" height="61" fill="#f7f8fa"/>',
         text0(3,3.30,'Mini M1  ·  贴装后分板投影复核',1.53,anchor='start',wt=700),
         text0(3,5.30,'两幅图均按正面透视，单板左上为原点。X 向右，Y 向下。单位 mm。',.80,anchor='start'),
         '<defs><clipPath id="clip"><rect x="-4.4" y="-8.4" width="32.2" height="41.8" rx=".4"/></clipPath></defs>']
    for f,tx,title in [('F',9,'正面'),('B',49,'底面透视')]:
        svg.append(text0(tx-4,8.1,title,1.1,anchor='start',wt=700))
        svg.append(f'<g transform="translate({tx},17.4)">')
        svg.extend([shape(panel,'#dce1e6','#657888',.045),shape(unit,'#ebf6f4','#186554',.078)])
        selected=sorted([z for z in objects if z[1]==f],key=lambda q:0 if q[2]=='Fab'else 1 if q[2]=='STEP'else 2)
        for r,face,t,g in selected:
            color='#325875'if t=='STEP'else'#b6cadd'if t=='Fab'else'#b48221'
            svg.append(shape(g,color,op=.52 if not t.startswith('pad')else .70))
        for r,face,t,g in selected:
            if t!='Fab'or g.area<2:continue
            p=datum(g).centroid
            svg.append(text0(p.x,p.y+.17,r,.53,'#162f43',wt=700))
        for q,g in zip(rows,swath):
            x=q['axis_x'];a=q['axis_start_y'];b=q['axis_end_y']
            svg.extend([shape(g,'#ffb869','#c65116',.06,.69),f'<line x1="{x}" x2="{x}" y1="{a}" y2="{b}" stroke="#b44018" stroke-width=".085" stroke-dasharray=".25,.12"/>'])
            hei=(q['start_y']+q['end_y'])/2;xt=-2.95 if q['bridge'].startswith('L')else 26.35
            svg.append(text0(xt,hei-.12,q['bridge'],.68,'#803d21',wt=700))
            svg.append(text0(xt,hei+.72,'%.3f'%q[f+'_min'],.59,'#803d21'))
        svg.append('</g>')
    svg.append(text0(3,53.1,f'橙色为 Ø{diameter:.2f} 铣刀名义扫掠区，虚线为轴线。桥位旁数字表示铣刀外缘到本面本体或焊盘的最小名义距离。',.78,anchor='start'))
    svg.append(text0(3,55.2,'深蓝为 STEP 投影包围框，金色为焊盘。灰色为工艺框局部。下刀前须检查刀柄、吸尘嘴、压脚及托具。',.78,anchor='start'))
    svg.append(text0(3,57.3,'图仅供审查，无机床原点、刀补或加工参数。不能作为数控刀路。',.78,'#824421',anchor='start',wt=700))
    svg.append('</svg>')
    (core.BASE/'bridge_reference.svg').write_text('\n'.join(svg),encoding='utf8')
