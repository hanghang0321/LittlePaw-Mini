"""Check polarity artwork, fixed-width IPC-D-356A test points and symbol direction."""
from mini_io import *
def markings(h,board,unit,chips,draw,offset):
    raw=board.read_text('utf8'); x0,y0,x1,y1=unit.bounds
    def native(pt):return gcoord(pt[0]+offset[0],-pt[1]+offset[1])
    def local_xy(pt):return xy((pt[0]-x0,y1-pt[1]))
    silks={f:expose(draw[SILK[i]])for f,i in [('F',0),('B',3)]}
    def copper_point(r,n):
        return unique(x['p'] for x in chips[r]['pads']if x['pin']==str(n))
    dots=[];signs=[];other=[]
    for o in extract('gr_circle',raw,1):
        if token('layer',o) not in ['F.SilkS','B.SilkS'] or token('fill',o)!='yes':continue
        f=token('layer',o)[0]
        center,end=[native(num(k,o))for k in ('center','end')]
        width=float(token('width',o));d=2*math.dist(center,end)+width
        if .24<=d<=.38:
            missing=circle(center,d).difference(silks[f]).area
            if width<.15-EPS or missing>.0001:issue(h,'pin dot uncovered',[f,local_xy(center),d,width,missing])
            dots.append((center,f,d))
    for o in extract('gr_line',raw,1):
        if token('layer',o)!='B.SilkS':continue
        a,b=[native(num(k,o))for k in ('start','end')]
        if abs(a[0]-b[0])>EPS and abs(a[1]-b[1])>EPS:continue
        c=gcoord((a[0]+b[0])/2,(a[1]+b[1])/2)
        width=float(token('width',o))
        if not .5<=math.dist(a,b)<=1: continue
        if width<.15-EPS or capsule(a,b,width).difference(silks['B']).area>.0001:issue(h,'sign exposure',[local_xy(c),width])
        signs.append((c,'H'if abs(a[1]-b[1])<EPS else'V'))
    for o in extract('gr_text',raw,1):
        if token('layer',o)not in ['F.SilkS','B.SilkS']:continue
        title=re.search(r'\(gr_text "([^"]+)"',o)[1]
        f=token('layer',o)[0];q=native(num('at',o))
        if float(token('thickness',o))<.15-EPS or min(num('size',o)[:1])<1-EPS:issue(h,'review silk text sizing',[title,token('size',o)],True)
        if not silks[f].intersects(circle(q,.60)):issue(h,'silk text missing',[title,local_xy(q)])
        other.append((title,f,q))
    refs=('U1','U2','U3','U4','U5','U6','U7','U8','D1','Q1','MIC1','MIC2')
    reports={};used=set()
    for ref in refs:
        face=chips[ref]['face'][0];pads=[p for p in chips[ref]['pads']if p['kind']=='smd']
        pin1=copper_point(ref,1)
        dot=min((p for p,f,d in dots if f==face),key=lambda p:math.dist(pin1,p))
        dist1=math.dist(pin1,dot)
        if dot in used or dist1>1.45:issue(h,'dot assignment',[ref,dot,dist1])
        used.add(dot)
        nearest=min((expected_pad(p).distance(Point(dot)),p['pin'])for p in pads)
        if nearest[1]!='1':issue(h,'dot does not designate nearest pin 1',[ref,nearest])
        reports[ref]={'side':face,'number':'1','dot_xy_top_mm':local_xy(dot),'pin_xy_top_mm':local_xy(pin1),
            'pin_land_edge_to_dot_center_mm':round(nearest[0],6)}
    for ref,positive,negative in [('J1','1','3'),('H3','2','1')]:
        for symbol,number in [('+',positive),('-',negative)]:
            pt=copper_point(ref,number)
            target=min((c for c,k in signs if k=='H'),key=lambda p:math.dist(pt,p))
            cross=any(c==target and k=='V'for c,k in signs)
            otherp=copper_point(ref,negative if symbol=='+'else positive)
            if cross!=(symbol=='+') or math.dist(target,pt)>=math.dist(target,otherp)or math.dist(target,pt)>3:issue(h,'connector polarity',[ref,symbol,number,target])
            reports[ref+symbol]={'side':'B','number':number,'mark_xy_top_mm':local_xy(target),'pin_xy_top_mm':local_xy(pt)}
    k=unique(p for name,f,p in other if name=='K'and f==chips['LED1']['face'][0])
    pin=copper_point('LED1',2)
    assert math.dist(k,pin)<math.dist(k,copper_point('LED1',1)) and math.dist(k,pin)<2.0
    reports['LED1.K']={'number':'2','mark_xy_top_mm':local_xy(k),'pin_xy_top_mm':local_xy(pin)}
    for ref in ('U6','U8'):
        pp=chips[ref]['pads'];perimeter=[m for m in pp if m['pin']!=str(len(pp))]
        assert all(abs(min(p['wh'])-.20)<EPS for p in perimeter)
        gap=closest([expected_pad(p)for p in perimeter],labels=[p['pin']for p in perimeter])
        assert gap['mm']>=.20-EPS
        reports[ref]['perimeter_count']=len(perimeter);reports[ref]['perimeter_width_mm']=.2;reports[ref]['perimeter_gap_mm']=gap['mm']
    h['polarity']={'marked':reports,'dots':len(dots),'silk_texts':[(k,f,local_xy(p))for k,f,p in other]}
def d356(h,ip,unit,chips,vias):
    if not ip:return
    x0,y0,x1,y1=unit.bounds
    def loc(p):return gcoord(p[0]-x0,p[1]-y0)
    entries=[];idx={}
    for r,c in chips.items():
        for p in c['pads']:
            kind=p['kind'];ref=p['ref'];pin=p['pin'][:4]
            layer='00' if kind!='smd'else'01'if not p['i']else'04'
            typ={'smd':'327','np_thru_hole':'367','thru_hole':'317'}[kind]
            w,hg=p['wh'];hg=0 if p['shape']=='circle'else hg
            entries.append((ref,pin,loc(p['p']),p['net']or'N/C',layer,typ,w,hg,(-p['angle'])%360))
    entries.extend(('VIA','',loc(p),net,'00','317',.45,0,0)for p,net in vias)
    pts=STRtree([Point(e[2])for e in entries]);raw=ip.read_text('utf8').splitlines()
    mapping={};used=set();limits=[];cases=Counter();angle_issues=[]
    for row in raw:
        if row.startswith('P  NNAME'):
            a,b=row[8:].split(None,1);mapping[a]=b.strip()
        if not row.startswith(('317','327','367')):continue
        net=row[3:17].strip();net=mapping.get(net,net)
        ref=row[20:26].strip();pin=row[27:31].strip()
        layer=row[39:41];x,y=[int(row[s:s+7])*.00254 for s in (42,50)]
        w,hg=[int(row[s:s+4])*.00254 for s in (58,63)];angle=int(row[68:71])
        j=unique(pts.query(Point(x,y),predicate='dwithin',distance=.00181))
        assert j not in used;used.add(j);cases[row[:3]]+=1
        e=entries[j];limits.append(math.dist((x,y),e[2]))
        if (ref,pin,net,layer,row[:3])!=(e[0],e[1],*e[3:6]):issue(h,'D356A point mismatch',[(ref,pin,net,layer,row[:3]),e])
        if max(abs(w-e[6]),abs(hg-e[7]))>.00128:issue(h,'D356A pad dimensions',[(w,hg),e])
        if angle_err(e[8],angle)>EPS:angle_issues.append([ref,pin,angle,e[8]])
    if angle_issues:issue(h,'D356A pad rotation',angle_issues)
    assert len(used)==len(entries) and raw[-1].startswith('999')
    h['D356A']={'file':ip.name,'sha256':sha(ip.read_bytes()),'records':len(used),'types':cases,
        'coordinates_units_mm':.00254,'long_net_aliases':len(mapping),'max_xy_error_mm':round(max(limits),8)}
