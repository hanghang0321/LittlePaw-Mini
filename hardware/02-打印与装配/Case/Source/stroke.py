"""Continuous straight-insertion screening from assembled orthogonal reference boxes.
Python 3.12 + numpy. Run AFTER generate.py and animation_meshes.py.
The positive Y in this calculation is the direction from the antenna to USB.
Rigid nominal geometry; no latch stress, fit-force or acoustic prediction.
"""
from pathlib import Path
import hashlib,sys,json,re
import numpy as np
base=Path(__file__).resolve().parent.parent
src=base.parent/'animation'
qa=base/'QA'
def read(f):return json.loads(f.read_text('utf8'))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def mesh(name):
    f=src/(name+'.stl')
    dtype=np.dtype([('n','<f4',(3,)),('a','<f4',(3,3)),('flags','<u2')])
    t=np.frombuffer(f.read_bytes(),dtype,offset=84)['a'].astype(float)
    return t*np.array([1,-1,1])
def cross(u,v):return u[...,0]*v[...,1]-u[...,1]*v[...,0]
def radius_at(tri,x,y):
    u=tri[:,:,:2]-np.array([x,y]);v=np.roll(u,-1,axis=1)
    a=cross(u,v)
    if np.any((a>1e-13).all(axis=1)|(a< -1e-13).all(axis=1)):return 0.
    d=v-u
    t=np.clip(-np.sum(u*d,2)/np.maximum(np.sum(d*d,2),1e-22),0.,1.)
    return float(np.linalg.norm(u+d*t[:,:,None],axis=2).min())
def overlap_count(t,lo,hi):
    # AABB broad phase also handles all axis-aligned face normals.
    a=t[(t.max(1)>lo).all(1)&(t.min(1)<hi).all(1)]
    if len(a)==0:return 0
    p=a-(lo+hi)*.5;half=(hi-lo)*.5
    edges=np.roll(p,-1,axis=1)-p
    normals=np.cross(edges[:,0],edges[:,1])[:,None,:]
    edge_axes=np.cross(edges[:,:,None,:],np.eye(3)).reshape(len(a),9,3)
    test=np.concatenate([normals,edge_axes],axis=1)
    rad=np.einsum('ijm,m->ij',np.abs(test),half)
    s=np.einsum('ijk,ipk->ijp',p,test)
    disjoint=(s.min(axis=1)>rad+1e-11)|(s.max(axis=1)<-rad-1e-11)
    return int((~disjoint.any(1)).sum())
def pcb_bands(fp):
    # Keep all the board material, replacing the R1.4 polyline by a conservative
    # union of horizontal strips whose extent covers each pair of endpoints.
    t=fp.read_text('utf8')
    assert hashlib.sha256(fp.read_bytes()).hexdigest()=='a79ca7c45cdb80312a83e788a384092269561d61bfc4dbe52b914517bef1db4a'
    edges=[]
    for block in re.findall(r'\n\t\(gr_[a-z]+\n.*?\n\t\)',t,re.S):
        if '(layer "Edge.Cuts")' not in block:continue
        assert '(gr_line' in block
        edges.append([(round(float(x)-88.3,7),round(float(y)-85.,7))for x,y in re.findall(r'\((?:start|end) (\S+) ([^\)]+)\)',block)])
    assert len(edges)==100 and all(len(x)==2 for x in edges)
    ys=sorted({y for e in edges for _,y in e})
    pieces=[]
    for y0,y1 in zip(ys[:-1],ys[1:]):
        active=[e for e in edges if min(x[1]for x in e)<=y0 and max(x[1]for x in e)>=y1]
        assert len(active)==2
        xs=[x for e in active for x,_ in e]
        pieces.append(np.array([min(xs),max(xs),y0,y1,-1.2,0.]))
    assert ys[0]==0 and ys[-1]==30 and len(pieces)>=49
    return pieces
def test():
    pcb=Path(sys.argv[1]) if len(sys.argv)>1 else base.parent/'KiCad/LittlePaw-Mini-M1.kicad_pcb'
    pieces=pcb_bands(pcb)
    data=read(qa/'BoardFrame.json')
    native=read(qa/'Native_check.json')
    assert len(data)==131 and native['references']==131
    post=read(qa/'Assembly_check.json')['parts_bounds']
    offsets=float(native['external_float_per_side_mm'])
    out={'board':sha(pcb),'pcb_bands':len(pieces),'axes':'mm, PCB top left; x towards BOOT, y towards USB, z toward UI',
         'scope':'Triangle vs swept body AABBs by the separating axes method, nominal installed centre. Flex clips, insertion angles, seal compression, tool force, hard tolerances and wall deformation excluded. Native offset is a sensitivity check, not a process guarantee.',
         'beam_exit':{},'rigid':{},'mesh':{}}
    shells=('01_UI','02_Thin','04_Carrier','05_VentDeck','03_Key','KeyL','Seal_MIC1','Seal_MIC2')
    shapes={n:mesh(n) for n in shells}
    out['mesh']={k:sha(src/(k+'.stl'))for k in shells}
    for key,x,y in [('MIC2',2.25,26.80),('MIC1',21.15,26.80),('LED1',22.20,12.52)]:
        u=data[key]['x'];assert abs(u-x)<1.e-6
        if key.startswith('MIC'):assert abs(data[key]['y']-y-.70)<.00001
        else:assert abs(data[key]['y']-y)<.00001
        rx=radius_at(shapes['01_UI'],x,y)
        out['beam_exit'][key]={'xy':[x,y],'cover_clear_diam_mm':round(2*rx,4)}
        if key.startswith('MIC'):
            px=radius_at(shapes['Seal_'+key],x,y)
            assert .58<px<.61 and rx>.95
            out['beam_exit'][key]['gasket_clear_diam_mm']=round(2*px,4)
            out['beam_exit'][key]['cover_vs_seal_radial_reserve_mm']=round(rx-px,4)
        else:assert rx>.78
    for key,v in data.items():assert np.allclose(post[key],v['b'],atol=.001)
    for label,side,sign in [('drop_thin','02_Thin',1),('drop_carrier','04_Carrier',1),
                           ('drop_deck','05_VentDeck',1),('close_front','01_UI',-1),
                           ('close_boot','03_Key',-1),('close_rst','KeyL',-1)]:
        for scenario,offset in [('nominal',0.),('native',offsets)]:
            refs={n:np.array(d['b'],float)for n,d in data.items()}
            for name,r in refs.items():r[4:]+=offset if data[name]['side']=='F' else -offset
            refs['PCB']=np.array([0.,23.4,0.,30.,-1.20,0.])
            refs['51021']=np.array(post['51021'],float)
            refs['51021'][4:]-=offset
            for k,a in refs.items():
                if sign>0:a[5]+=40.
                else:a[4]-=40.
            out['rigid'][label+'_'+scenario]={'shell':side,'count':len(refs),'collisions':{}}
            summ=out['rigid'][label+'_'+scenario]
            for n,a in refs.items():
                if n=='PCB':
                    hits=0
                    for part in pieces:
                        g=part.copy();g[4:]=a[4:]
                        hits+=overlap_count(shapes[side],g[::2],g[1::2])
                else:hits=overlap_count(shapes[side],a[::2],a[1::2])
                if hits:summ['collisions'][n]=hits
            print(label,scenario,summ,flush=True)
    print(out['beam_exit'],flush=True)
    (qa/'Stroke_check.json').write_text(json.dumps(out,indent=2)+'\n','utf8')
    assert not any(v['collisions']for v in out['rigid'].values())
if __name__=='__main__':test()

