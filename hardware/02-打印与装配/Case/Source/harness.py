"""Cable centre lines and geometric checks. Dimensions in millimetres.
The speaker manufacturer's drawing gives toleranced cable length, not exit XYZ.
Exit coordinates are provisional read-offs from the drawing, checked on receipt.
"""
import math
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import brentq
PI=math.pi
Q=4./3.*math.tan(PI/8.)
def evaluator(c,n=125):
    a,b,d,e=map(np.asarray,c);t=np.linspace(0.,1.,n)[:,None];u=1.-t
    p=a*u**3+b*3.*t*u**2+d*3.*u*t**2+e*t**3
    v=3*(b-a)*u*u+6*t*u*(d-b)+3*t*t*(e-d)
    w=6*u*(d-2*b+a)+6*t*(e-2*d+b)
    r=np.linalg.norm(v,axis=1)**3 /np.maximum(np.linalg.norm(np.cross(v,w),axis=1),1e-12)
    return p,r
def line(a,b):
    d=(np.array(b)-np.array(a))/3.
    return (a,tuple(a+d),tuple(b-d),b)
def eval_path(path,n=125):
    t=[evaluator(c,n)for c in path]
    points=np.concatenate([p[0]for p in t])
    L=sum(np.linalg.norm(np.diff(p,axis=0),axis=1).sum()for p,r in t)
    rmin=min(r.min()for p,r in t)
    return float(L),float(rmin),points
def speaker_route(index,handle,delta=5.5,turn=2.5,lift=0.,neck=1.56):
    x0=21.37; y0=18.02+index*.80;z0=-9.05
    yend=7.825-index*1.25;xend=20.575;zend=-6.95+lift
    a=neck; b=1.70+index*.80; c=turn
    x1=x0+a; z1=z0-a; y2=y0-b; z2=z1-b; y3=y2-c;x3=x1-c
    p0=(x0,y0,z0);p1=(x1,y0,z1);p2=(x1,y2,z2);p3=(x3,y3,z2)
    p4=(xend,yend,zend)
    xh=xend-handle; yh=(y3+yend)/2; zh=z2-.12; pm=(xh,yh,zh)
    return [(p0,(x0+a*Q,y0,z0),(x1,y0,z1+a*Q),p1),
            (p1,(x1,y0,z1-b*Q),(x1,y2+b*Q,z2),p2),
            (p2,(x1,y2-c*Q,z2),(x3+c*Q,y3,z2),p3),
            (p3,(x3-.55*(x3-xh),y3,z2),(xh,yh+.68*(y3-yh),zh),pm),
            (pm,(xh,yh-.89*(yh-yend),zh),(xend,yend,zend-delta),p4)]
def matching(index,L,lift=0.,neck=1.56):
    if L<23.75:
        def short(h):
            p=speaker_route(index,3.0,turn=2.66-1.10*(neck-1.06),lift=lift,neck=neck);a=p[3][0];d=p[-1][-1]
            return p[:3]+[(a,(a[0]-h,a[1],a[2]),(d[0],d[1],d[2]-(4.2 if index==0 else 4.2+1.60*(L-22.))),d)]
        return short(brentq(lambda h:eval_path(short(h))[0]-L,.50,24.0))
    delta=(4.7 if index==0 else (2.70 if L<24.75 else 4.70+.8*max(0.,L-26.)))
    def objective(d):
        return eval_path(speaker_route(index,d,delta,lift=lift,neck=neck))[0]-L
    return speaker_route(index,brentq(objective,-.25,14.),delta,lift=lift,neck=neck)
def battery_route(index,r=4.08,start=.15,z=-27.28,yt=5.55,lead=.55):
    # The three battery conductors are pre-crimped. Wire outlets arranged on 2.0 pitch.
    x=9.4+index*2.; y0=start-lead
    p0=(x,start,z); p1=(x,y0,z);p2=(x,y0-r,z+r);p3=(x,y0,z+2*r)
    R=4.08;p4=(x,yt-R,z+2*r);p5=(x,yt,z+2*r+R);p6=(x,yt,-9.8)
    return [line(p0,p1),(p1,(x,y0-Q*r,z),(x,y0-r,z+r-Q*r),p2),
            (p2,(x,y0-r,z+r+Q*r),(x,y0-Q*r,z+2*r),p3),line(p3,p4),
            (p4,(x,yt-R+Q*R,z+2*r),(x,yt,z+2*r+R-Q*R),p5),line(p5,p6)]
def battery_matching(index,L=27.2):
    def path(d):return battery_route(index,lead=d)
    return path(brentq(lambda d:eval_path(path(d))[0]-L,.05,1.4))
def minimum(a,b):return float(cKDTree(a).query(b)[0].min())
def sample():
    for L in (22,23,25,26,28):
        result=[]
        for i in range(2):
            try:
                path=matching(i,L)
                l,r,p=eval_path(path)
                result.append(p)
                print('spk',i,L,'R',round(r,3),'left',round(p[:,0].min(),3),'handle',round(path[-1][0][0]-path[-1][1][0],3),end=' ')
            except ValueError:print('fail',i,L,end=' ')
        if len(result)==2:print('sep',round(minimum(*result),4))
        else:print()
    for L in (26.2,27.2,28.2):
        l,rr,p=eval_path(battery_matching(0,L))
        print('bat',L,'len',round(l,3),'radius',round(rr,2),'minY',round(p[:,1].min(),3))
if __name__=='__main__':sample()

