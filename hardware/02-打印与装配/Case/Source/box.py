"""Mini speaker enclosure. All dimensions mm. PCB top left is X=Y=0.
Coordinates in this script use F-side view, X right, Y down and Z above F.
Generated STEP uses a right-handed frame X right, Y up, Z above F.
Run with Python, CadQuery and trimesh. See README for input model options.
"""
from pathlib import Path
import sys, os, re, math, json, hashlib, shutil, time
base=Path(__file__).resolve().parent.parent
root=base.parents[2] if len(base.parents)>2 else base.parent
work=base.parent
if (root/'lab/cad').is_dir():
    sys.path.insert(0,str(root/'lab/cad'))
import cadquery as cq
import trimesh as tm
import numpy as np
from dataclasses import dataclass
from math import pi,sin,cos,sqrt
def save(path,obj):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pos(x,y,z):return (x,-y,z)
def vec(x,y,z):return cq.Vector(*pos(x,y,z))
def box(x0,x1,y0,y1,z0,z1,r=0.,edge=0.,face='>Z'):
    assert x1>x0 and y1>y0 and z1>z0
    w=cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(pos((x1+x0)*.5,(y1+y0)*.5,(z1+z0)*.5))
    if r:w=w.edges('|Z').fillet(r)
    if edge:w=w.faces(face).edges().fillet(edge)
    return w.val()
def hole(x,y,r,z0,z1):return cq.Solid.makeCylinder(r,z1-z0,pos(x,y,z0))
def cone(x,y,r0,r1,z0,z1):return cq.Solid.makeCone(r0,r1,z1-z0,pos(x,y,z0))
def prism(points,dr):
    w=cq.Wire.makePolygon([vec(*a)for a in points],close=True)
    return cq.Solid.extrudeLinear(w,[],vec(*dr))
def profileY(pts,y0,y1):return prism([(x,y0,z)for x,z in pts],(0,y1-y0,0))
def profileX(pts,x0,x1):return prism([(x0,y,z)for y,z in pts],(x1-x0,0,0))
def bounds(s):
    b=s.BoundingBox()
    return [round(x,4) for x in (b.xmin,b.xmax,-b.ymax,-b.ymin,b.zmin,b.zmax)]
def sizes(s):
    b=s.BoundingBox()
    return [round(x,4)for x in (b.xlen,b.ylen,b.zlen)]
def merge(s,*t):return s.fuse(*t).clean()
def cut(s,*t):return s.cut(*t).clean()
def compound(t):return cq.Compound.makeCompound(list(t))
def rect(uc,yc,w,h,z0,z1,r=0.):return box(uc-w/2,uc+w/2,yc-h/2,yc+h/2,z0,z1,r)
def slot(uc,yc,w,h,z0,z1):
    if w>h:return merge(rect(uc,yc,w-h,h,z0,z1),*(hole(uc+i*(w-h)/2,yc,h/2,z0,z1)for i in (-1,1)))
    return merge(rect(uc,yc,w,h-w,z0,z1),*(hole(uc,yc+i*(h-w)/2,w/2,z0,z1)for i in (-1,1)))
def snapcoord(side,d):return -d if side<0 else W+d
def slide(side,d0,d1,y0,y1,z0,z1,r=0):
    return box(*sorted((snapcoord(side,d0),snapcoord(side,d1))),y0,y1,z0,z1,r)
def prof(side,pts,y0,y1):return profileY([(snapcoord(side,d),z)for d,z in pts],y0,y1)
def cylinder(p0,p1,r):
    v0=vec(*p0);v1=vec(*p1);v=v1-v0
    return cq.Solid.makeCylinder(r,v.Length,v0,v.normalized())
def joinwire(path,r):
    return merge(cylinder(*path[:2],r),*(cylinder(a,b,r)for a,b in zip(path[1:-1],path[2:])),*(cq.Solid.makeSphere(r,vec(*p),angleDegrees1=-90)for p in path[1:-1]))
def logo_bar(p,q,r,z0,z1):
    x,y=p;u,v=q
    l=math.hypot(x-u,y-v)
    b=box(-l/2,l/2,-r,r,z0,z1)
    return b.rotate((0,0,0),(0,0,1),math.degrees(math.atan2(y-v,u-x))).translate(pos((x+u)/2,(y+v)/2,0))
def combine_or_empty(s,t,fun):return fun(s,*t) if t else s
W=23.4; L=30; pcb_thick=1.20
H=5.0; bottom=-16.75; split=-1.70
wall=2.55; north=-8.35; south=32.65; cr=3.00
inside=.24; micxs=(2.25,21.15); micy=26.80; zmic=2.04
ypin=(5.,16.3); yclips=(.30,27.48); blade=4.; kerf=.54
sy=22.82; sx=11.07
SW=20.60; SL=16.; SH=10.50
spfront=-14.30; spback=spfront+SH
key_y=22.25; key_z=.95
left=-1;right=1; both=(left,right)
def chassis(z0,z1,front):
    # End fillets are limited to the outer flange, maintaining almost full width on the print bed.
    out=box(-wall,W+wall,north,south,z0,z1,cr,.68,'>Z' if front else '<Z')
    if front:
        cavity=box(-inside,W+inside,-6.94,30.29,z0-.70,3.78,1.06)
    else:
        cavity=box(-inside,W+inside,-6.94,31.32,-15.30,z1+.80,1.08)
    return cut(out,cavity)
def grille_geometry():
    # Eight individually rounded slots. All openings fit within the nominal diaphragm outline.
    spec=[]
    for i,l in enumerate((8.6,10.25,10.75,10.75,10.75,10.75,10.25,8.6)):
        spec.append((round(sx+(i-3.5)*2.,4),sy,1.09,l))
    return spec
def gasket():
    a=rect(sx,sy,20.2,15.6,-15.30,spfront,.9)
    return cut(a,rect(sx,sy,17.4,12.8,-16,spfront+.5,.50))
def microphone_pad(x):
    return cut(rect(x,27.25,3.50,4.30,1.10,zmic,.26),hole(x,micy,.60,.7,2.4))
def cap(side):
    # Two identical, captive, stepped side buttons. Flat inner face is the build surface.
    u=slide(side,.965,1.765,key_y-2.91,key_y+2.91,-.60,2.50)
    b=cq.Workplane(obj=u).edges('|X').fillet(.24).val()
    c=slide(side,1.715,3.125,key_y-2.0,key_y+2.0,-.15,2.05)
    c=cq.Workplane(obj=c).edges('|X').fillet(.73)
    c=c.faces('>X'if side==right else'<X').edges().fillet(.22).val()
    return merge(b,c)
def keyclearance(side):
    return [slide(side,-.12,1.980,key_y-3.15,key_y+3.15,split-.35,2.75),
            slide(side,1.6,4,key_y-2.24,key_y+2.24,split-.4,2.30)]
def headwalls(side):
    # Ramped shoulders seat the PCB without touching side copper or the antenna.
    out=[]
    for y in ypin:
        out.append(slide(side,-.62,.53,y-.93,y+.93,.08,3.98))
    out.append(slide(side,-1.85,.88,-1.55,-.19,split,H-.58))
    return out
def trimface():
    # A compact geometric paw and 2.25-mm single-stroke labels. Embossing is on the inside of the build plane.
    out=[]; u=H-.32; v=H+.14; x=W*.5; y=7.6
    for dx,dy,r in ((-3.10,-.85,.84),(-1.26,-2.57,.97),(1.26,-2.57,.97),(3.1,-.85,.84)):
        out.append(hole(x+dx,y+dy,r,u,v))
    out.append(merge(hole(x-1.25,y+1.49,1.38,u,v),hole(x+1.25,y+1.49,1.38,u,v),hole(x,y+.58,1.64,u,v)))
    strokes={
        'R':[[(0,2.3),(0,0),(1.22,0),(1.58,.34),(1.58,.87),(1.26,1.18),(0,1.18)],[(.8,1.18),(1.65,2.3)]],
        'S':[[(1.54,0),(.32,0),(0,.27),(0,.92),(.3,1.14),(1.24,1.14),(1.54,1.40),(1.54,2.04),(1.23,2.30),(0,2.30)]],
        'T':[[(0,0),(1.65,0)],[(.825,0),(.825,2.30)]],
        'B':[[(0,2.30),(0,0),(1.16,0),(1.51,.3),(1.51,.86),(1.21,1.15),(0,1.15)],[(1.20,1.15),(1.55,1.47),(1.55,2.0),(1.23,2.3),(0,2.3)]],
        'O':[[(.34,0),(1.22,0),(1.55,.34),(1.55,1.95),(1.22,2.30),(.34,2.3),(0,1.95),(0,.34),(.34,0)]]}
    for label,xx in (('RST',.48),('BOOT',W-9.68)):
        for i,c in enumerate(label):
            segments=[]
            for pts in strokes[c]:
                pts2=[(a+xx+2.50*i,b+key_y-1.15)for a,b in pts]
                for a,b in zip(pts2,pts2[1:]):segments.append(logo_bar(a,b,.228,u,v))
                for a,b in set(pts2):segments.append(hole(a,b,.228,u,v))
            out.append(merge(segments[0],*segments[1:]))
    return out
def build_front(detail=True):
    s=chassis(split,H,True); cuts=[]; adds=[]
    # Recess for the moulded end of the cable. The metallic throat is cut in the stepped front inner wall.
    cuts.extend([box(4.15,19.25,31.33,34.,split-.5,6.),
                 box(6.60,16.80,28.7,34.,split-.5,3.77)])
    for side in both:
        cuts.extend(keyclearance(side))
        adds.extend(headwalls(side))
        for y in yclips:
            cuts.append(slide(side,1.04,3.15,y-blade/2-.38,y+blade/2+.38,split-.3,1.52))
            adds.append(prof(side,[(.9,split),(1.04,split),(1.55,-1.05),(1.55,-.68),(1.04,-.32),(.9,-.32)],y-1.97,y+1.97))
    s=cut(s,*cuts)
    for x in micxs:
        adds.append(rect(x,27.25,3.74,4.56,zmic,3.91,.50))
    s=merge(s,*adds)
    # Keep tool bores continuously open to the exact top microphone ports.
    core=[cone(x,micy,.97,1.09,zmic-.19,H+.11)for x in micxs]
    core.append(cone(22.20,12.52,1.27,.79,3.6,H+.06))
    core.append(box(6.27,17.13,-8.01,-6.7,split-.5,.15))
    if detail:core+=trimface()
    return cut(s,*core)
def build_rear(power=False):
    s=chassis(bottom,split,False);cuts=[];add=[]
    for side in both:
        for y in yclips:
            cuts.append(slide(side,-.55,3.4,y-blade/2-kerf,y+blade/2+kerf,-12.00,split+.9))
            add.append(prof(side,[(1.73,-12.46),(2.55,-12.46),(2.55,.70),(1.73,.70),(1.17,-.12),(1.17,-.31),(1.73,-.705)],y-2.,y+2.))
        # Four supports under the clamped locations.
        for y in ypin:
            width=(.365 if side==left else .46) if y>10 else .62
            add.append(prof(side,[(.74,-4.05),(-width,-2.64),(-width,-1.24),(.04,-1.24),(.04,-1.97),(.74,-2.56)],y-.93,y+.93))
        # Keep the plungers caught as the shells close.
        add.append(slide(side,.32,1.745,key_y-2.93,key_y+2.93,split-.28,-.83))
        add.append(slide(side,1.445,wall,key_y-2.04,key_y+2.04,split-.28,-.83))
        # Short bridge beneath the latch to support the south edge near the mics.
        add.append(slide(side,-.06,.98,24.49,30.34,-2.93,-1.76))
        width=.365 if side==left else .62
        add.append(prof(side,[(.05,-2.86),(-width,-2.19),(-width,-1.24),(.05,-1.24)],26.58,28.42))
    # Mechanical registration and anti-rattle stops around, never above, the factory sound box.
    add.append(box(6.55,16.85,-7.76,-6.95,split-.53,-.12))
    for x,y,w,d,h in ((.02,17.43,.57,3.72,3.8),(.02,24.51,.57,4.86,4.4),
                      (22.69,23.95,1.70,5.25,6.4),(22.69,28.55,1.70,1.65,6.4),
                      (4.35,13.87,5.2,1.05,4.2),(11.20,13.87,4.50,1.05,4.2)):
        add.append(rect(x,y,w,d,-15.48,-15.3+h,min(.22,d/4,w/4)))
    cuts.append(box(4.16,19.24,31.33,33.40,-2.95,-1.26))
    # Short throat above the speaker insertion envelope. Single top rib is 0.48 mm.
    # Preserve the 14.2 x 7.0 mm USB-C cable shoulder and avoid an overhang over the box.
    add.append(profileX([(31.24,-2.92),(31.32,-3.22),(32.18,-3.22),(32.18,-2.95),
                         (31.72,-2.41),(31.72,-1.70),(31.24,-1.70)],4.08,19.32))
    add.append(box(6.855,16.545,31.24,31.72,-1.89,-.425))
    s=cut(s,*cuts)
    s=merge(s,*add)
    if power:return as_carrier(s)
    grille=[slot(x,y,w,d,bottom-.45,-15.0) for x,y,w,d in grille_geometry()]
    # 0.30 mm recess over the diaphragm plus a 1.00 mm sealing ring.
    grille.append(rect(sx,sy,17.10,12.50,-15.6,-15.0,.42))
    return cut(s,*grille)


# Battery version is a three-layer lower module. All flexures are outside the sealed cell bay.
wide=7.60; south2=41.15
carrier=-16.15; deck_top=-18.20; deck_low=-19.40; tray_top=deck_low
bay_low=-33.20; tray_low=-34.55
deck_clips=(5.15,21.75)
tray_clips=(1.72,34.2)
tray_y0=-6.8; tray_y1=40.15
battery_bounds=(-4.30,27.70,.15,39.15,bay_low+.42,bay_low+.42+11.00)
def feed(z0,z1):
    return rect(11.40,1.6,11.50,15.10,z0,z1,.65)
def as_carrier(s):
    # Replace the bottom grille with a large open baffle feeding a short radial slot.
    cutters=[box(-5,30,-12,35,bottom-.5,carrier),rect(sx,sy,17.3,12.7,bottom-.5,-14.8,.50),feed(bottom-.2,-14.7)]
    for side in both:
        for y in deck_clips:
            cutters.append(slide(side,1.78,3.1,y-2.30,y+2.30,-7.9,-6.12))
    return cut(s,*cutters)
def battery_outer(z0,z1,edge=0.):
    return box(-wide,W+wide,north,south2,z0,z1,4.05,edge,'<Z')
def build_deck():
    # Printed flat on its battery-facing surface. No fastener protrudes into the battery bay.
    floor=battery_outer(deck_low,deck_top)
    top=box(-wall,W+wall,north,13.28,deck_top-.11,carrier,cr)
    bridge=box(-wall,W+wall,7.4,13.65,deck_top-.12,carrier,.56)
    support=[]
    for side in both:
        for y in deck_clips:
            # Deck latches engage the outside of the carrier. Deflection is outwards.
            support.append(prof(side,[(2.79,deck_top-.15),(3.71,deck_top-.15),(3.71,-6.42),(2.82,-6.42),
                                      (2.03,-7.30),(2.03,-7.47),(2.79,-7.88)],y-1.99,y+1.99))
        for y in (14.16,17.10,20.0,23.45,26.75,29.93):
            support.append(slide(side,.90,2.27,y-.525,y+.525,deck_top-.12,carrier,.29))
    for x in (.55,3.70,6.93,10.10,13.3,16.47,19.70,22.85):
        support.append(rect(x,31.78,1.06,1.47,deck_top-.12,carrier,.29))
    floor=merge(floor,top,bridge,*support)
    trims=[feed(deck_low-.4,carrier+.4)]
    for side in both:
        for y in tray_clips:
            trims.append(slide(side,6.47,wide+.50,y-2.44,y+2.44,deck_low-.4,deck_top+.6))
    return cut(floor,*trims)
def build_tray():
    floor=battery_outer(tray_low,tray_top,.76)
    # Continuous dielectric partitions protect the cell behind the four outer release slots.
    cavity=box(-5.52,W+5.52,tray_y0,tray_y1,bay_low,tray_top+.52,1.46)
    reliefs=[];arms=[]
    for side in both:
        for y in tray_clips:
            reliefs.append(slide(side,6.41,wide+.45,y-2.53,y+2.53,-30.6,tray_top+.50))
            arms.append(prof(side,[(6.71,-31.03),(7.60,-31.03),(7.60,-16.86),(6.78,-16.86),
                                   (5.98,-17.74),(5.98,-18.03),(6.71,-18.26)],y-1.94,y+1.94))
    return merge(cut(floor,cavity,*reliefs),*arms)
def pack():
    return box(*battery_bounds)
def pack_tape(x):
    return rect(x,20.3,6.0,28.,bay_low,battery_bounds[4],.40)

def stand():
    # The cable exits past the open end. The PCB left edge faces down into the cradle.
    # Modelled in assembly orientation, then reoriented for printing below.
    # The fingers are split around cable, microphone and grille keep-outs.
    a=box(-5.12,-3.46,-7.75,32.10,bottom-5.75,H+5.75)
    add=[]
    for y0,y1 in ((-4.62,14.9),(25.62,30.02)):
        add.append(box(-3.61,-2.58,y0,y1,bottom+.34,H-.35))
    for zc,sg in ((bottom,-1),(H,1)):
        for y0,y1 in ((-4.62,7.5),(13.25,19.65),(24.25,30.02)):
            pts=[(-3.52,zc+sg*.30),(-3.52,zc+sg*4.1),(1.32,zc+sg*1.90),
                 (1.32,zc+sg*.75),(.78,zc+sg*.30)]
            add.append(profileY(pts,y0,y1))
    s=merge(a,*add)
    return s

