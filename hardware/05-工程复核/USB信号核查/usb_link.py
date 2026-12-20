"""M1 M13 USB2 geometry. Read originals only. Only write a fresh --out directory.
Run with Python 3.12, Shapely 2.2 and the released independent audit modules.
"""
import argparse, csv, hashlib, io, json, math, sys
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path
from heapq import heappop,heappush
sys.dont_write_bytecode=True
if not __debug__: raise SystemExit('Python runtime assertions are required')
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--release',type=Path,required=True)
ap.add_argument('--out',type=Path,required=True)
args=ap.parse_args()
base=args.release.resolve()
dest=args.out.resolve()
assert not dest.exists(),'Select a new output directory'
engine=base/'07-复核与动画源码'/'独立复核'
pcb=base/'04-主板工程'/'KiCad'/'LittlePaw-Mini-M1.kicad_pcb'
cam=base/'01-JLC'/'LittlePaw-Mini-M1-Gerber.zip'
bom=cam.parent/'BOM.csv'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def confirm(p,expected):
    assert digest(p).upper()==expected.upper(),p.name+' differs from the M13 release'
confirm(pcb,'A79CA7C45CDB80312A83E788A384092269561D61BFC4DBE52B914517BEF1DB4A')
confirm(cam,'09BFFA35ECF9C54E83F2D2B8FB674592982AC98D93225D9B8262C3A71B5BCC1F')
confirm(bom,'FC101D7238156CFA7CBCDB7DF3B66AD407D13AE17FDA491FD60B62DC4784045F')
for name,code in {
'bridge_review':'A688230FE11D3EAAD6D939111F5C8E5D549F20BCA8D50A0F485C1BFAF3C7334F',
'mini_detail':'4841DC0C057DFAAD3FED3FE0514F7C0AA9101437DB5EE5E4444D430A0BF0710E',
'mini_geom':'E2AF38E4D1275AFA3BCD3F0E54D7489CDF85BB302686E381BA190DE3AEB61C4A',
'mini_io':'548459E306BD8AF9D4FF86B6AAEABFA8125991A87705FECE2C2C50B57281ECCF',
'mini_marks':'DCF0E08434524D6018D28DA4070164EA8FFB519615EFF1F5C0008D80B52B27DA',
'mini_review':'B42936D34F8C994AC4AA62FBA558FF02F83897AFF842D407D94591F94AA02D06'
}.items():confirm(engine/(name+'.py'),code)
sys.path.insert(0,str(engine))
import mini_review as m
import shapely as s
from shapely import Point,LineString
from shapely.ops import nearest_points
from shapely import affinity
def q(v): return round(float(v),8)
def xy(p):return tuple(q(v)for v in p)
def pp(g): return xy(g.coords[0])
def l(points):return sum(math.dist(a,b)for a,b in zip(points,points[1:]))
def nearest(g,v):
    a,b=nearest_points(g,v)
    return {'mm':q(a.distance(b)),'p1':pp(a),'p2':pp(b)}
def shortest(graph,a,b):
    queue=[(0,a,[a])]; seen=set()
    while queue:
        d,u,path=heappop(queue)
        if u==b:return path
        if u in seen:continue
        seen.add(u)
        for v in graph[u]:
            if v not in seen:heappush(queue,(d+math.dist(u,v),v,path+[v]))
    raise ValueError((a,b))
def write_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

# Rebuild the final copper, including holes and grounded metallized walls, before
# extracting named polygons. Each Gerber centerline and width is checked against CAD.
h={'notes':[],'failures':[]}
pads,routes,vias,unit,chips,zones=m.read_kicad(h,pcb)
gg,full,dr,panel=m.read_cam(h,cam)
unit,offset=m.shift_source(pads,routes,vias,unit,chips,zones,full)
draw=m.isolate_balancing(h,full,unit,panel,dr)
drills=m.frame(h,panel,unit,draw,dr,cam.parent)
registration=m.match_sources(gg,draw,drills,pads,routes,vias)
m.exact_regions(h,draw,zones)
m.paste_mask_proof(h,draw,pads,chips,unit,pcb,offset)
cu=[m.expose(draw[k])for k in m.CU]
with redirect_stdout(io.StringIO()):
    indices,nets=m.physical(h,cu,dr,pads,routes,write_network=False)
m.graph_sanity(h,0,unit)
assert not h['failures'] and not h['notes'],(h['failures'],h['notes'])
x0,_,_,y0=unit.bounds
def board(p):return xy((p[0]-x0,y0-p[1]))
def groundframe(g):return affinity.affine_transform(g,[1,0,0,-1,-x0,y0])
def metal(i,n):
    return groundframe(s.union_all([indices[layer].geom[j]for (layer,j),net in nets.items()if (layer,net)==(i,n)]))
g2=metal(1,'GND')
g1=metal(0,'GND')
nets4=('D_P','D_N','USB_P','USB_N')
lands={p['name']:board(p['p'])for p in pads if p['net'] in nets4 or p['name']=='D1-4'}
flashes={p['name']:groundframe(m.expected_pad(p))for p in pads if p['name']in lands}
lookup={p['name']:p['net']for p in pads if p['name']in lands}
assert lookup=={'D1-2':'D_P','D1-3':'D_N','D1-4':'GND','D1-5':'D_P','J2-A6':'D_P','J2-B6':'D_P','J2-A7':'D_N','J2-B7':'D_N','U4-13':'USB_N','U4-14':'USB_P','R24-1':'USB_N','R24-2':'D_N','R29-1':'USB_P','R29-2':'D_P'}
for n in ['R24','R29']:
    assert chips[n]['props']['Value']=='22R' and chips[n]['props']['MPN']=='RC0201FR-0722RL'
assert all(i==0 for (i,j),n in nets.items()if n in nets4)
assert not any(n in nets4 for a,n in vias)
cu1={n:metal(0,n)for n in nets4}
segments={n:[(LineString([board(r['a']),board(r['b'])]),r['w'])for r in routes if r['net']==n]for n in nets4}
summary={'status':'CHECKED','units':'mm; unit top left; +X right, +Y down','inputs':{p.name:digest(p)for p in [pcb,cam,bom]},
    'board_thickness':h['board']['thickness_mm'],'registration':registration,'physical_nets':h['connectivity']['physical_nets'],
    'parts':{r:chips[r]['props']['Value']for r in ['J2','D1','R24','R29','U4']},'land_centers':lands,
    'layer':'F.Cu','signal_vias':0,'net':{},'paths':{},'branches':{}}
graphs={}; edge_rows=[]; tracemetal={}; envelope=[]; pad_extension={}
for n,raw in segments.items():
    g=defaultdict(set); graphs[n]=g
    line=s.union_all([a for a,w in raw]);layers=s.get_parts(line)
    stroke=s.union_all([a.buffer(w/2,quad_segs=64)for a,w in raw]);tracemetal[n]=stroke
    for part in layers:
        for a,b in zip(part.coords,list(part.coords)[1:]):
            a=xy(a);b=xy(b);e=LineString([a,b])
            widths=sorted(w for orig,w in raw if orig.buffer(1e-7).covers(e))
            assert widths and a!=b
            g[a].add(b);g[b].add(a)
            bnd=e.buffer(max(widths)/2,quad_segs=64)
            edge_rows.append({'net':n,'x1':a[0],'y1':a[1],'x2':b[0],'y2':b[1],'centerline_mm':q(e.length),'width_mm':max(widths),'overlapping_segments':len(widths),
                'widths_mm':'+'.join(str(v) for v in widths),'uncovered_by_L2_GND_mm2':q(bnd.difference(g2).area),'L2_center_edge_mm':q(e.distance(g2.boundary)),
                'L2_trace_edge_mm':q(bnd.distance(g2.boundary)),'L1_coplanar_ground_gap_mm':q(bnd.distance(g1))})
    assert sum(len(v)for v in g.values())==2*(len(g)-1)
    for name,p in lands.items():
        if lookup[name]!=n:continue
        if p not in g:
            a=min(g,key=lambda u:math.dist(p,u))
            assert name=='R29-1' and flashes[name].covers(LineString([a,p]))
            g[p].add(a);g[a].add(p)
            pad_extension[name]={'landing':a,'pad_center':p,'mm':q(math.dist(a,p))}
    for p,v in g.items():
        if len(v)==1:assert p in lands.values(),p
    assert cu1[n].geom_type=='Polygon'
    ref=g2.boundary
    unbacked=stroke.difference(g2)
    assert unbacked.area<1e-8
    summary['net'][n]={'segments':len(raw),'raw_sum':q(sum(a.length for a,w in raw)),'unique_centerline':q(line.length),'widths':sorted(set(w for a,w in raw)),
        'trace_area_without_L2_GND':q(unbacked.area),'full_signal_copper_area_without_L2_GND':q(cu1[n].difference(g2).area),
        'centerline_to_L2_boundary':nearest(line,ref),'trace_edge_to_L2_boundary':nearest(stroke,ref),'full_signal_copper_to_L2_boundary':nearest(cu1[n],ref),
        'trace_edge_to_L1_ground':nearest(stroke,g1),'full_signal_copper_to_L1_ground':nearest(cu1[n],g1)}
    envelope.append(cu1[n])
summary['land_extension']=pad_extension
summary['pads_L2_GND_area_uncovered']={r:q(v.difference(g2).area)for r,v in flashes.items()}
summary['L2_connected_ground_polygons']=len(m.parts(g2))
summary['L2_trace_projection_is_single_ground_polygon']=any(p.covers(s.union_all(list(tracemetal.values()))) for p in m.parts(g2))
assert summary['L2_trace_projection_is_single_ground_polygon']
# Center-to-center path through an explicit resistor model. No assumed electrical
# equivalence between the body and a physical transmission-line segment.
polarmap=[('P','6','D1-5','R29','U4-14'),('N','7','D1-3','R24','U4-13')]
routeset={}; ends={};row_paths=[]
for sign,pin,esd,r,mod in polarmap:
    g=graphs['D_'+sign];p1=lands[r+'-1'];p2=lands[r+'-2']
    device_leg=shortest(graphs['USB_'+sign],p1,lands[mod])
    bra=shortest(g,p2,lands['J2-A'+pin]);brb=shortest(g,p2,lands['J2-B'+pin])
    common=[]
    for a,b in zip(bra,brb):
        if a!=b:break
        common.append(a)
    assert lands[esd]in common
    if sign=='P':assert lands['D1-2']in common
    split=common[-1];ends[sign]=split
    summary['branches'][sign]={'common_junction':split,'junction_to_resistor':q(l(common)),
            'junction_to_active_D1':q(l(common[common.index(lands[esd]):])),
            'junction_to_A':q(l(bra[len(common)-1:])),'junction_to_B':q(l(brb[len(common)-1:])),
            'A_to_B':q(l(shortest(g,lands['J2-A'+pin],lands['J2-B'+pin])))}
    for letter,branch in [('A',bra),('B',brb)]:
        path=list(reversed(branch));active=path.index(lands[esd])
        connector='J2-'+letter+pin
        total=l(path)+math.dist(p1,p2)+l(device_leg)
        row={'contact':connector,'polarity':sign,'module_pad':mod,'esd':esd,
             'contact_to_D1':q(l(path[:active+1])),'D1_to_resistor':q(l(path[active:])),
             'connector_to_resistor':q(l(path)),'resistor_pitch':q(math.dist(p1,p2)),
             'resistor_to_module_including_landing':q(l(device_leg)),
             'full_center_to_center_estimate':q(total),'inactive_contact_branch':q(l((brb if letter=='A'else bra)[len(common)-1:]))}
        row_paths.append(row)
        summary['paths'][letter+sign]={**row,'centerline_before_R':path,'centerline_after_R':device_leg}
    routeset[sign]=list(reversed(common))
summary['imbalance_N_minus_P']={letter:q(summary['paths'][letter+'N']['full_center_to_center_estimate']-summary['paths'][letter+'P']['full_center_to_center_estimate'])for letter in ['A','B']}
summary['diff_pair_copper_gap_before_R']=nearest(cu1['D_P'],cu1['D_N'])
summary['diff_pair_copper_gap_after_R']=nearest(cu1['USB_P'],cu1['USB_N'])
summary['diff_pair_stroke_gap_before_R']=nearest(tracemetal['D_P'],tracemetal['D_N'])
summary['diff_pair_stroke_gap_after_R']=nearest(tracemetal['USB_P'],tracemetal['USB_N'])
# Match only co-directional, truly parallel overlaps along the shared primary
# paths. Distances are normal to the two lines, never along x or y by default.
def tangent(a,b):
    d=math.dist(a,b);return((b[0]-a[0])/d,(b[1]-a[1])/d)
def along(p,e):return p[0]*e[0]+p[1]*e[1]
def width(a,b,sign):
    return max(w for edge,w in segments['D_'+sign]if edge.buffer(1e-7).covers(LineString([a,b])))
def projected(p,v,t):
    return xy((p[0]+(t-along(p,v))*v[0],p[1]+(t-along(p,v))*v[1]))
paired=[]
for a,b in zip(routeset['P'],routeset['P'][1:]):
    e=tangent(a,b);normal=(-e[1],e[0]);wp=width(a,b,'P')
    for c,d in zip(routeset['N'],routeset['N'][1:]):
        if math.dist(tangent(c,d),e)>1e-7:continue
        wn=width(c,d,'N');start=max(along(a,e),along(c,e));stop=min(along(b,e),along(d,e))
        distance=abs(along(a,normal)-along(c,normal))
        if stop-start<.01 or distance>1.1:continue
        p0,p1=projected(a,e,start),projected(a,e,stop);v0,v1=projected(c,e,start),projected(c,e,stop)
        wall=LineString([p0,p1]).buffer(wp/2,quad_segs=64).union(LineString([v0,v1]).buffer(wn/2,quad_segs=64))
        paired.append({'plus_from':p0,'plus_to':p1,'minus_from':v0,'minus_to':v1,'length':q(stop-start),
          'plus_width':wp,'minus_width':wn,'center_spacing':q(distance),'gap_without_pads':q(distance-(wp+wn)/2),
          'L1_ground_gap_min':q(wall.distance(g1)),'L2_ground_edge_min':q(wall.distance(g2.boundary))})
summary['parallel_sections']=paired
clearance=defaultdict(float)
for p in paired:clearance[p['gap_without_pads']]+=p['length']
summary['parallel_gap_and_length_mm']={str(k):q(v)for k,v in sorted(clearance.items())}
u=lands['D1-4'];v=min((board(p)for p,n in vias if n=='GND'),key=lambda p:math.dist(p,u))
line=next(q0 for q0 in routes if q0['net']=='GND'and {board(q0['a']),board(q0['b'])}=={u,v})
assert line['i']==0
summary['D1_ground']={'pin4':u,'via':v,'width':line['w'],'center_distance':q(math.dist(u,v))}
# Locate the non-ground clearance or actual drill responsible for the minimum
# plane margin. A small-distance result indicates a local pinch, not a split.
features=[(d.name,d.net,board(d.p),q(d.dia))for d in drills]
for name,detail in summary['net'].items():
    x,y=detail['trace_edge_to_L2_boundary']['p2']
    f=min(features,key=lambda v:math.dist((x,y),v[2]))
    detail['nearest_L2_drill_candidate']={'id':f[0],'net':f[1],'center':f[2],'diameter':f[3],'boundary_to_center':q(math.dist((x,y),f[2]))}
# Hypothetical relative displacement of L2; this is not a factory tolerance.
scenario=[]
dpc=s.union_all([edge for edge,w in segments['D_P']])
for dy in (-.075,-.05,-.025,0,.025,.05,.075):
    move=affinity.translate(g2,0,dy)
    scenario.append({'L2_shift_y':dy,'D_P_centerline_not_over_ground_mm':q(dpc.difference(move).length),
        'D_P_copper_not_over_ground_mm2':q(tracemetal['D_P'].difference(move).area),
        'U4_14_pad_not_over_ground_mm2':q(flashes['U4-14'].difference(move).area)})
summary['hypothetical_vertical_registration_sensitivity']=scenario
summary['U4_14_uncovered_percentage']=q(100*flashes['U4-14'].difference(g2).area/flashes['U4-14'].area)
# Direct geometry bounds and deliberately shifted layer tests. This checks
# simulated XY registration only, not dielectric or transmission-line behavior.
assert len(indices)==4 and registration['cad_tracks_exact']==743 and registration['cad_vias_exact']==115
assert not pad_extension and len(nets4)==4
assert all(v['full_signal_copper_area_without_L2_GND']==0 for v in summary['net'].values())
assert all(v['full_signal_copper_to_L2_boundary']['mm']>=.242 for v in summary['net'].values())
assert max(v['A_to_B']for v in summary['branches'].values())<=3.5
assert max(abs(b)for b in summary['imbalance_N_minus_P'].values())<=.47
assert len(summary['pads_L2_GND_area_uncovered'])==14 and not any(summary['pads_L2_GND_area_uncovered'].values())
whole=s.union_all([cu1[n] for n in nets4])
refedge=whole.distance(g2.boundary)
summary['minimum_projected_margin_mm']=q(refedge)
sample=[]
for dx in (-.10,0,.10):
    for dy in (-.10,0,.10):
        move=affinity.translate(g2,dx,dy)
        missing=whole.difference(move).area
        assert missing<1e-8
        sample.append({'L2_shift_X_mm':dx,'L2_shift_Y_mm':dy,'uncovered_mm2':q(missing),'min_distance_to_edge_mm':q(whole.distance(move.boundary))})
summary['hypothetical_registration_grid']=sample
assert summary['net']['D_P']['nearest_L2_drill_candidate']['net']=='A30'
assert ('VBUS',(6.32,17.56)) in [(n,v)for _,n,v,_ in features]
def svg():
    from xml.sax.saxutils import escape
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="890" viewBox="0 0 1400 890">']
    ink='#16374a';green='#c2e5d5';blue='#2076b3';red='#c0502b';gold='#785096';shade='#496478'
    def rect(x,y,w,h,col,stroke='none',linewidth=1,dash='none',radius=0):
        attrs=(' stroke-dasharray="'+dash+'"')if dash!='none'else''
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{col}" stroke="{stroke}" stroke-width="{linewidth}"{attrs}/>')
    def text(x,y,txt,size=17,col=ink,bold=0,anchor='start'):
        parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{size}" text-anchor="{anchor}" fill="{col}" font-weight="{700 if bold else 400}">{escape(txt)}</text>')
    def line(points,col=ink,w=1.6):
        path=' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
        parts.append(f'<polyline points="{path}" stroke="{col}" stroke-width="{w}" fill="none"/>')
    def view(x,y,u,v,width,height,k):
        clip=s.box(u,v,u+width/k,v+height/k)
        X=lambda t:x+(t-u)*k
        Y=lambda t:y+(t-v)*k
        def shape(geom,color):
            pieces=[]
            for p in m.parts(geom.intersection(clip)):
                for ring in (p.exterior,*p.interiors):
                    pieces.append('M'+'L'.join(f'{X(a):.3f},{Y(b):.3f}'for a,b in ring.coords)+'Z')
            if pieces:parts.append(f'<path d="{" ".join(pieces)}" fill="{color}" fill-rule="evenodd"/>')
        rect(x,y,width,height,'#f8f5ea')
        shape(g2,green)
        for n in nets4:shape(cu1[n],red if n.endswith('P')else blue)
        shape(flashes['D1-4'],'#2d836f')
        src=summary['D1_ground']['pin4'];sink=summary['D1_ground']['via']
        shape(LineString([src,sink]).buffer(.1),'#2d836f')
        shape(Point(sink).buffer(.225),'#2d836f')
        shape(Point(sink).buffer(.10),'white')
        vbus=(6.32,17.56)
        shape(Point(vbus).buffer(.225),'#bf8112')
        shape(Point(vbus).buffer(.1),'white')
        vz=summary['net']['D_P']['nearest_L2_drill_candidate']['center']
        shape(Point(vz).buffer(.225),gold)
        shape(Point(vz).buffer(.10),'white')
        rect(x,y,width,height,'none','#8faba9')
        return X,Y
    rect(0,0,1400,890,'#f9fcfd')
    text(42,51,'小爪 Mini M1   /   USB 实铜与 L2 参考地',31,ink,1)
    text(1357,49,'M13    ·    09bffa35ecf9    ·    正面俯视',17,shade,0,'end')
    for x,color,name in [(43,red,'D+'),(148,blue,'D−'),(251,green,'L2 地铜'),(410,'#f8f5ea','L2 非地区'),(596,'#bf8112','VBUS 过孔'),(780,gold,'A30 过孔'),(946,'#2d836f','D1 接地')]:
        rect(x,78,24,16,color,shade,.45);text(x+34,93,name,16,shade)
    text(1355,93,'尺寸单位 mm',16,shade,0,'end')
    X,Y=view(42,122,.4,15.45,872,633,67)
    def label(name,msg,fg='white',size=13):
        a,b=lands[name]
        text(X(a),Y(b)+4.5,msg,size,fg,1,'middle')
    label('U4-13','U4.13',size=16);label('U4-14','U4.14',size=16)
    for pin in ['A6','A7','B6','B7']:label('J2-'+pin,pin,size=12)
    for pin in ['2','3','4','5']:label('D1-'+pin,pin,size=14)
    text(X(.50),Y(16.62),'R24',14,ink,1)
    line([(X(.84),Y(16.73)),(X(1.10),Y(16.89))])
    text(X(1.20),Y(19.20),'R29',14,ink,1)
    line([(X(1.52),Y(18.99)),(X(1.69),Y(18.41))])
    rect(X(4.02),Y(19.05),1.68*67,1.41*67,'none',ink,1.7,'5 4')
    line([(X(4.90),Y(19.05)),(X(4.90),Y(18.44)),(X(5.32),Y(18.02))])
    text(X(3.86),Y(17.91),'局部放大见右图',16,ink,1)
    text(X(6.74),Y(17.63),'VBUS 已移至电阻 R15 一侧',15,ink,1)
    text(X(7.86),Y(16.22),'D+ 与 D− 全程 L1，无信号过孔',17,ink,1)
    line([(X(6.63),Y(20.36)),(X(6.63),Y(19.67))])
    text(X(6.05),Y(19.43),'D1  /  5 接 D+，3 接 D−',16,ink,1)
    text(X(7.9),Y(22.06),'D1.4 地孔',15,ink,1)
    text(X(11.67),Y(24.66),'J2  /  USB-C',15,ink,1,'middle')
    text(X(1),Y(22.81),'J2 正反插的两对触点共用同一对信号线。',17,ink,1)
    text(X(1),Y(23.28),'D+ 在 B6 上端分支。D− 从 B7 绕至 A7。',16,ink)
    text(X(1),Y(23.72),'两枚 22 Ω 串阻均靠近 U4。图中仅显示有关铜形。',16,ink)
    text(948,144,'D+ 与 A30 过孔的 L2 退铜边界',20,ink,1)
    X,Y=view(948,163,4.02,19.05,408,354,243)
    text(1152,192,'D+ 至参考地边缘的最小投影余量',17,ink,1,'middle')
    text(X(5.25),Y(19.41),'A30 过孔',17,ink,1,'middle')
    line([(X(5.25),Y(19.45)),(X(5.25),Y(19.70))],ink,1.5)
    gap=summary['net']['D_P']['trace_edge_to_L2_boundary']
    ab=[(X(a),Y(b)) for a,b in (gap['p1'],gap['p2'])]
    line(ab,ink,2.0)
    for u,v in ab:rect(u-2.5,v-2.5,5,5,ink)
    a,b=ab[-1]
    line([(a,b),(X(5.0),Y(20.39)),(X(5.53),Y(20.39))],ink,1.5)
    text(X(5.53),Y(20.34),f"{gap['mm']:.4f} mm",16,ink,1,'end')
    text(X(4.19),Y(19.92),'D+',15,'white',1,'middle')
    for y,txt in [(552,'两条数据线和焊盘投影均在 L2 地铜内。'),(581,'D− 最小投影余量约 0.242 mm，在 R24 附近。'),(610,'这是跨层投影余量，同层间距需另看实铜。')]:text(948,y,txt,16,shade)
    text(948,655,'J2 触点至模组焊盘中心估算',19,ink,1)
    for y,letter in [(695,'A'),(731,'B')]:
        p=summary['paths'][letter+'P']['full_center_to_center_estimate'];n=summary['paths'][letter+'N']['full_center_to_center_estimate']
        text(948,y,letter+' 组',17,ink,1);text(1009,y,f'+ {p:.3f}',17,red,1);text(1125,y,f'− {n:.3f}',17,blue,1);text(1240,y,f'差 {abs(n-p):.3f}',17,ink,1)
    line([(42,786),(1357,786)],'#ccdade',1)
    text(42,823,'A 组 D− 略长，B 组 D+ 略长。板厂需核准实际压合与阻抗，首件须逐向验证。',19,ink,1)
    text(42,858,'读图时将焊盘、导线、连接器和串阻分开看。图中长度含串阻焊盘中心距，未建模连接器内部、模组内部及传输延迟。',16,shade)
    parts.append('</svg>')
    return '\n'.join(parts)

dest.mkdir(parents=True)
(dest/'usb_map.svg').write_text(svg(),encoding='utf-8',newline='\n')
(dest/'usb_evidence.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8',newline='\n')
write_csv(dest/'usb_edges.csv',edge_rows)
write_csv(dest/'usb_paths.csv',row_paths)
write_csv(dest/'usb_parallel.csv',paired)
print('USB geometry verified',registration['cad_tracks_exact'],'tracks; no projected missing L2 copper across USB traces')
print('A/B N-P path imbalance (mm)',summary['imbalance_N_minus_P'])
print('Parallel nominal gap and length (mm)',summary['parallel_gap_and_length_mm'])
print('Time-domain behavior and impedance require separate electrical validation.')
