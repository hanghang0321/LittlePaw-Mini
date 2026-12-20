import math
from math import sin,cos,pi
import numpy as np
"""Kinematic paths for preterminated leads. All outputs in the RH assembly frame.
Case coordinates in the analytic calculations use +Y towards USB until exported.
Geometry only, no dynamic forces, no field reliability certification.
"""
def states(theta,L=27.2,stroke=0):
 r=4.08;R=4.08;yt=5.55;zend=-9.80-stroke
 t=(L-(yt-.15-9.80+27.28+r*(pi-2)+R*(pi/2-2)))/2
 c=cos(theta);s=sin(theta)
 z=-19.4-(8.50*s+7.88*c)-.32*min(1,theta/.23)-stroke
 a=1+c-s;b=pi-theta-1-c-s;d=2-pi/2
 # at small angle keep the north tabs at the centre of the slots
 k=max(0,min(1,(theta-math.radians(13.4))/.25))
 if k<1:
    target=.15-10.42*s-1.57*(c-1)+.55*s
    base=yt+zend-z-L+a*t
    tr=(yt-target+c*t-.17+(base-target)*s/b)/(1+d*s/b)
    req=min(tr,(base+b*r-target)/d,7.50)
    r=(target-base+req*d)/b
    R=req
    R=(1-k)*min(R,7.67)+k*2.80;r=(1-k)*max(r,2.37)+k*4.08
 else:R=2.80+min(1.28,max(0,theta-.92)*3.8)
 
 y=yt+zend-z + (1+c-s)*t +r*(pi-theta-1-c-s)+R*(pi/2-2)-L 
 u=yt-y+c*t-r*s-R
 w=zend-z-s*t-r*(1+c)-R
 clip_n=y-.15+1.57*(c-1)+10.42*s
 clip_s=y-.15+34.05*(c-1)+10.42*s
 clip_height=z-1.57*s+10.42*c+19.40
 return np.array([y,z,t,u,w,clip_n,clip_s,clip_height,r,R])
from shapely.geometry import LineString,Polygon,box as rect
from shapely.affinity import affine_transform
def cable_profile(theta,L=27.2,stroke=0,n=60):
    y,z,t,u,w,cn,cs,height,r,R=states(theta,L,stroke)
    a=np.array([y,z]);b=a+[-t*cos(theta),t*sin(theta)]
    angle=np.linspace(pi-theta,0,n)
    bend=b+np.stack((r*(sin(theta)-np.sin(angle)),r*(np.cos(angle)+cos(theta))),axis=1)
    c1=bend[-1]+[u,0]
    angle2=np.linspace(0,pi*.50,n)
    bend2=c1+np.stack((R*np.sin(angle2),R*(1-np.cos(angle2))),axis=1)
    tip=bend2[-1]+[0,w]
    assert np.linalg.norm(tip-[5.55,-9.8-stroke])<1.e-6
    return np.vstack((a,bend,bend2,tip))
def checkstate(deg,L=27.2,stroke=0,detail=False):
    th=math.radians(deg);y,z,t,u,w,cn,cs,height,r,R=states(th,L,stroke)
    points=cable_profile(th,L,stroke);c=cos(th);s=sin(th)
    cable=LineString(points)
    mat=[c,s,-s,c,y,z]
    xform=lambda q:affine_transform(q,mat)
    tray=xform(Polygon([(-8.50,-7.27),(41.00,-7.27),(41.,7.88),(40.0,7.88),(40.0,-5.92),(-6.95,-5.92),(-6.95,7.88),(-8.50,7.88)]))
    pack=xform(rect(0,-5.50,39.,5.50))
    top=rect(-8.35,-19.40,41.15,-16.15)
    upper=rect(-8.35,-19.40,-5.95,-15.30)
    lower=rect(9.15,-19.40,41.15,-15.30)
    locator=rect(-8.35,-15.30,-6.94,-.12)
    guide=rect(3.30,-9.80-stroke,7.80,-2.95-stroke)
    # Axial pressure via a nonmetallic fork on the two flat shoulders, without crossing wires.
    tool=rect(4.10,-62.,6.95,-9.80-stroke)
    result={'tray_deck':tray.distance(top),'cell_deck':pack.distance(top),
        'tool_tray':tool.distance(tray),'tool_cell':tool.distance(pack),
        'plug_tray':guide.distance(tray),'plug_cell':guide.distance(pack),
        'cable_tray':cable.distance(tray)-.5,'cable_deck':min(cable.distance(k)for k in (upper,lower,locator))-.5,
        'clip_n':cn,'clip_s':cs,'clip_above_deck':height,'bend':min(r,R),
        'u':u,'w':w,'lead':t,'error':abs(cable.length-L),'y_exit':y,'z_exit':z}
    return result

from harness import matching,eval_path,minimum
from pathlib import Path
import json
base=Path(__file__).resolve().parents[1]
dst=base.parent/'animation';dst.mkdir(exist_ok=True)
def sample(points,n=65):
    vals=np.r_[0,np.linalg.norm(np.diff(points,axis=0),axis=1).cumsum()]
    return np.stack([np.interp(np.linspace(0,vals[-1],n),vals,v)for v in points.T],axis=1).round(5).tolist()
def motion_h():
    return (
        [('H3_mate_outside',31.,1.8,1.06,d)for d in (3.8,2.90,1.8,.9,0.)]+
        [('stack_drop',d,1.8,1.06,0.)for d in (23.,18.,14.,11.,9.,7.,5.5,4.5)]+
        [('wire_release',4.5-3*t,1.8,1.06+.5*t,0.) for t in (.2,.4,.6,.8,1.)]+
        [('seat_box',d,1.8,1.56,0.) for d in (.8,.4,0.)]+
        [('seat_board',0.,d,1.56,0.)for d in (1.5,1.2,.9,.6,.3,0.)])
def beam(v):
    a=np.eye(4);a[:3,3]=v
    return a.round(6).tolist()
def speaker_frames():
    values=[]
    for phase,d,lift,neck,stroke in motion_h():
        rec=dict(phase=phase,pcba_offset_mm=[0.,0.,round(d+lift+stroke,5)],
            speaker_offset_mm=[0.,0.,round(d,5)],plug_offset_mm=[0.,0.,round(d+lift,5)],
            plug_center_mm=[19.80,-7.20,round(-6.425+d+lift,5)],wire_xyz_mm={})
        for n,k in enumerate(('SPK_P','SPK_N')):
            a=eval_path(matching(n,25,lift,neck),160)[2]
            a[:,1]*=-1;a[:,2]+=d
            rec['wire_xyz_mm'][k]=sample(a)
        values.append(rec)
    return values
def battery_frames():
    values=[]
    for deg,stroke in [(90.,v)for v in (17.6,14.,11.,9.,7.,5.5,4.85,3.5,2.3,1.,0.)]+[(float(n),0.)for n in list(range(87,21,-3))+list(range(21,-1,-1))]:
        theta=math.radians(deg)
        y,z=states(theta,27.2,stroke)[:2]
        t=np.eye(4)
        t[1:3,1:3]=[[cos(theta),-sin(theta)],[sin(theta),cos(theta)]]
        pivot=[11.4,-y,z]
        t[:3,3]=np.asarray(pivot)-t[:3,:3]@np.array([11.4,-.15,-27.28])
        rec=dict(phase='J1_feed_and_press' if deg==90. else 'swing_bay',
            tray_rotation_x_deg=deg,tray_target_pivot_mm=np.around(pivot,6).tolist(),
            tray_matrix_row_major=t.round(8).tolist(),plug_offset_mm=[0.,0.,-stroke],
            plug_center_mm=[11.4,-5.55,round(-8.80-stroke,6)],wire_xyz_mm={})
        pts=cable_profile(theta,27.2,stroke,100)
        for k,x in (('BAT_P',9.4),('BAT_T',11.4),('BAT_N',13.4)):
            rec['wire_xyz_mm'][k]=sample(np.c_[pts[:,0]*0+x,-pts[:,0],pts[:,1]])
        values.append(rec)
    return values
def write(f,obj,compact=False):
    f.write_text(json.dumps(obj,ensure_ascii=False,indent=None if compact else 2,separators=(',',':') if compact else None,allow_nan=False)+'\n',encoding='utf8')
def manifest():
    meta={'units':'mm','frame':'Identical to assembly.json. Global, RH, +Y antenna, +Z front, no recenter. No transform for the final frame.',
        'interpolation':'Apply each rigid transform to the original installed meshes. Use Vector3 lerp for the 65 cable points, and rotation plus pivot interpolation for the tray. Three.js Matrix4.set(...rows.flat()), not fromArray(rows.flat()).',
        'order':['Apply the speaker gasket in 02 or 04. In battery mode preassemble 04 and 05.','Mate H3 off the housing. Lower paired stack, the speaker reaches its gasket before the board.','Seat board. Fit the paired microphone pads and keys, close the front, then turn front down.','Only with 04/05 fitted, feed the battery plug from the rear with the tray upright, press J1, remove the fork, then swing the tray shut.'],
        'speaker':{'pcba_ids':['PCBA'],'speaker_ids':['SPK_HR','SPK_membrane','SPK_dustcap'],'plug_ids':['51021'],
         'radius_mm':.315,'points':'wire_xyz_mm goes from speaker box to connector tail. SPK_N 1 black, SPK_P 2 red.',
         'steps':'Hold the shell 31 mm away. Keep the plug still and approach using the supported board. Initial 0.90 mm lead-in followed by 2.90 mm nominal housing insertion allowance. Ease both wires inward for the descent. Allow the wire pair to relax after clearing the right support. Box and board have separate supports, never lift by the cable.',
         'frames':speaker_frames()},
        'battery':{'tray_ids':['06_Bay','Cell','Strip1','Strip2'],'plug_ids':['PHR3'],'radius_mm':.50,
         'tray_reference_pivot_mm':[11.4,-.15,-27.28],'points':'wire_xyz_mm from cell to tail of factory PHR-3. + 1 red, T 2 yellow, − 3 black.',
         'steps':'Hold the molded PHR-3 body between the two outer shoulders. Feed through 05 and 04 along +Z with the tray kept upright. Lead-in includes housing and approach. Remove insulated fork before swinging the tray. Engage the north clips first. Do not stretch or force. No clip deflection shown.',
         'tool_tips_when_seated_mm':[[8.17,-5.55,-9.80],[14.63,-5.55,-9.80]],
         'frames':battery_frames()}}
    for k in ('speaker','battery'):
        w=meta[k];assert np.allclose(w['frames'][-1]['plug_offset_mm'],0)
        key='tray_matrix_row_major' if k=='battery'else 'pcba_offset_mm'
        assert np.allclose(w['frames'][-1][key],np.eye(4)if k=='battery'else np.zeros(3))
        print(k,len(w['frames']),flush=True)
    write(dst/'Trajectories.json',meta,True)
if __name__=='__main__':manifest()

