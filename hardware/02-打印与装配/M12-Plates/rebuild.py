"""Build two setting-free 3MF print plates from the released M12 binary STL files.
Usage: python rebuild.py PATH_TO_CASE_PRINT [--slicer PATH_TO_PRUSASLICER_CONSOLE] [--out DIRECTORY]
The default output directory is Rebuilt beside the script folder. Reusing an output directory replaces previous results. No edits to the source STL.
Python 3.10+ standard library. Optional slicing additionally uses NumPy and OpenCV.
"""
import argparse,struct,zipfile,hashlib,xml.etree.ElementTree as ET,math,json,os,re,subprocess,tempfile
from pathlib import Path
from collections import Counter
from itertools import combinations
SHA={
'01_UI':'bea4e69a779eb676be50299804cd782412f1abbd67b813004e2484f5de806814',
'02_Thin':'bbfdc3886b1f672635cc0c30a5cfe52c5f42d338aa12680d0db4e959337fad85',
'03_Key':'20574b721e418622520f5591f4b4e11257ba395216b8d53cbc117fb072ed386a',
'04_Carrier':'67e8771c274ba724c478c54f9d2bbba77586cdd7eff1376da31cf49d1538a6d1',
'05_VentDeck':'6bded42c01c2660648fd7645bf92a41b7a85143be5abca306b7f1bb7dcb12bc4',
'06_Bay':'6a259e52ede35f6c5dce8adf91c95cdcea40985cf3ff6c505743697fbf7c4827'}
LAYOUTS={
 'Thin_M12':[(1,64,90),(2,116,90),(3,90,78),(3,90,102)],
 'Battery_M12':[(1,58,60),(4,122,60),(5,58,115.75),(6,122,115.75),(3,90,77),(3,90,103)]}
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
REL='http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'
CT=b'<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
RELS=('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="'+REL+'"/></Relationships>').encode()
FILES={'[Content_Types].xml':CT,'_rels/.rels':RELS}
def digest(b):return hashlib.sha256(b).hexdigest()
def name(i):return list(SHA)[i-1]
def source(folder,n):
    raw=(folder/(n+'.stl')).read_bytes()
    assert digest(raw)==SHA[n],n+' is not the released M12 mesh'
    count=struct.unpack_from('<I',raw,80)[0];assert len(raw)==84+50*count
    idx={};tri=[]
    for r in struct.iter_unpack('<3f9fH',raw[84:]):
        tri.append(tuple(idx.setdefault(r[k:k+3],len(idx))for k in (3,6,9)))
    return list(idx),tri
def generate(folder,out,layout):
    model=['<?xml version="1.0" encoding="UTF-8"?>',f'<model unit="millimeter" xml:lang="en-US" xmlns="{NS}"><resources>']
    build=[]
    for k,(i,x,y) in enumerate(layout,1):
        n=name(i);o=n if i!=3 else n+('_A'if k==len(layout)-1 else '_B')
        verts,tri=source(folder,n)
        model.append(f'<object id="{k}" type="model" name="{o}"><mesh><vertices>')
        model.extend(f'<vertex x="{a!r}" y="{b!r}" z="{c!r}"/>'for a,b,c in verts)
        model.append('</vertices><triangles>')
        model.extend(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>'for a,b,c in tri)
        model.append('</triangles></mesh></object>')
        build.append(f'<item objectid="{k}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0"/>')
    body='\n'.join(model+['</resources><build>']+build+['</build></model>']).encode()
    with zipfile.ZipFile(out,'w')as z:
        for f,b in {**FILES,'3D/3dmodel.model':body}.items():
            entry=zipfile.ZipInfo(f,(1980,1,1,0,0,0))
            z.writestr(entry,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
def connected_closed(v,t):
    edges=Counter();parent=list(range(len(v)));vol=0.
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b,c in t:
        assert a!=b and b!=c and c!=a
        for i,j in ((a,b),(b,c),(c,a)):
            edges[(i,j)]+=1;parent[root(i)]=root(j)
        x,y,z=v[a];u,w,r=v[b];p,q,s=v[c]
        vol+=x*(w*s-r*q)+y*(r*p-u*s)+z*(u*q-w*p)
    assert len({root(i)for i in range(len(v))})==1
    assert all(n==1 and edges[(j,i)]==1 for (i,j),n in edges.items()) and vol>0
    return round(vol/6,5)
def check(folder,out,layout):
    with zipfile.ZipFile(out)as z:
        assert set(z.namelist())==set(FILES)|{'3D/3dmodel.model'} and z.testzip()is None
        assert all(z.read(k)==v for k,v in FILES.items())
        model=ET.fromstring(z.read('3D/3dmodel.model'))
    assert model.get('unit')=='millimeter'
    objects=model.findall('./m:resources/m:object',{'m':NS})
    builds=model.findall('./m:build/m:item',{'m':NS})
    assert len(objects)==len(builds)==len(layout)
    rows=[]
    for k,((i,x,y),o,b)in enumerate(zip(layout,objects,builds),1):
        assert o.get('id')==b.get('objectid')==str(k)
        transform=list(map(float,b.get('transform').split()))
        assert transform==[1,0,0,0,1,0,0,0,1,x,y,0]
        m=o[0]
        v=[tuple(float(a.get(p))for p in 'xyz')for a in m[0]]
        t=[tuple(int(a.get(p))for p in ('v1','v2','v3'))for a in m[1]]
        vs,ts=source(folder,name(i))
        assert v==vs and t==ts # exact float32 coordinates, original face order AND winding
        volume=connected_closed(v,t)
        dims=[round(max(a)-min(a),5)for a in zip(*v)]
        box=[round(f(a)+d,6)for f in (min,max)for a,d in zip(zip(*v),(x,y,0))]
        assert abs(box[2])<1.e-5 and min(box[:2])>5 and max(box[3:5])<175
        rows.append({'name':o.get('name'),'source':name(i)+'.stl','faces':len(t),'vertices':len(v),
            'volume_mm3':volume,'bounds_mm':box,'dimensions_mm':dims,'translation_mm':[x,y,0],
            'exact_mesh_and_winding':True,'single_closed_shell':True})
    def gap(a,b):return math.hypot(*(max(0.,a[i]-b[i+3],b[i]-a[i+3])for i in [0,1]))
    bb=[s['bounds_mm']for s in rows]
    space=min(gap(a,b) for a,b in combinations(bb,2));assert space>=10
    full=[min(a[i] for a in bb)for i in range(3)]+[max(a[i]for a in bb)for i in range(3,6)]
    return {'sha256':digest(out.read_bytes()),'independent_objects':len(rows),'faces':sum(x['faces']for x in rows),
            'bounds_mm':full,'spans_mm':[round(full[i+3]-full[i],5)for i in range(3)],
            'minimum_box_gap_mm':round(space,5),'minimum_edge_to_180mm_bed_mm':round(min(full[0],full[1],180-full[3],180-full[4]),5),
            'parts':rows}
def independent_check(folder,out,info):
    """Re-import using a separately maintained 3MF reader; compare all triangle vertices and poses."""
    import trimesh as tm,numpy as np
    scene=tm.load_scene(out,process=False)
    objs=info['parts'];rows={}
    assert len(scene.geometry)==len(scene.graph.nodes_geometry)==len(objs)
    for rec in objs:
        k=rec['name'];mat,key=scene.graph[k];part=scene.geometry[key]
        expected=np.eye(4);expected[:3,3]=rec['translation_mm']
        assert np.array_equal(mat,expected)
        stl=tm.load_mesh(folder/rec['source'],process=False)
        assert part.triangles.shape==stl.triangles.shape
        assert np.array_equal(part.triangles,stl.triangles)
        assert part.body_count==1 and part.is_watertight and part.is_winding_consistent and part.volume>0
        rows[k]={'triangle_count':len(part.faces),'maximum_triangle_coord_delta_mm':0,
                 'translation_only':True,'watertight':True,'single_body':True,'winding_consistent':True}
    return {'reader':'trimesh '+tm.__version__,'objects':rows}
SLARGS=['--no-binary-gcode','--export-gcode','--threads','2','--dont-arrange','--center','90,90','--bed-shape','0x0,180x0,180x180,0x180','--nozzle-diameter','0.4','--filament-diameter','1.75','--layer-height','0.12','--first-layer-height','0.20','--perimeter-generator','arachne','--perimeters','3','--top-solid-layers','7','--bottom-solid-layers','7','--skirts','0','--fill-density','30%','--fill-pattern','rectilinear','--no-support-material','--use-relative-e-distances']
def slice_check(slicer,out,info,tmp):
    import cv2,numpy as np
    cv2.setNumThreads(1)
    g=tmp/(out.stem+'.gcode')
    cmd=[str(slicer),'--datadir',str(tmp/'profile'),*SLARGS,'--output',str(g),str(out)]
    proc=subprocess.run(cmd,cwd=tmp,capture_output=True,env={**os.environ,'TMP':str(tmp),'TEMP':str(tmp)})
    log=(proc.stdout+proc.stderr).decode('utf8',errors='replace')
    warnings=[v for v in log.splitlines()if re.search('error|warning|empty|repair|non-manifold|failed|floating',v,re.I)]
    if proc.returncode or warnings:print(log[-2000:],flush=True)
    assert proc.returncode==0 and not warnings
    text=g.read_text('utf8',errors='replace');assert 'M83'in text
    layers=re.split(r';LAYER_CHANGE\s*',text)[1:];assert layers
    objs=info['parts'];n=len(objs);bounds=[p['bounds_mm']for p in objs]
    active=[0]*n;heights=[];segments=[];bridges=[];bad=[];prev=[None]*n
    x=y=0.;k=16
    def tile(b):return np.zeros((round((b[4]-b[1]+4)*k),round((b[3]-b[0]+4)*k)),np.uint8)
    def point(x,y,b):return (round((x-b[0]+2)*k),round((y-b[1]+2)*k))
    for li,layer in enumerate(layers,1):
        z=float(re.search(r';Z:([\d.]+)',layer)[1]);heights.append(z)
        cur=[tile(b)for b in bounds];hits=[0]*n
        if ';TYPE:Bridge infill'in layer:bridges.append(li)
        assert ';TYPE:Support material'not in layer
        for line in re.findall(r'^(?:G0|G1|G92) [^;\n]+',layer,flags=re.M):
            if 'X'not in line and 'Y'not in line:continue
            c={a:float(b)for a,b in re.findall(r'([XYE])([-.\d]+)',line)}
            u=c.get('X',x);v=c.get('Y',y)
            if c.get('E',0)>0:
                ids=[j for j,b in enumerate(bounds)if b[0]-.3<=u<=b[3]+.3 and b[1]-.3<=v<=b[4]+.3]
                assert len(ids)==1,(li,x,y,u,v)
                j=ids[0];b=bounds[j];hits[j]+=1
                assert b[0]-.3<=x<=b[3]+.3 and b[1]-.3<=y<=b[4]+.3
                cv2.line(cur[j],point(x,y,b),point(u,v,b),255,6)
            x,y=u,v
        for j,h in enumerate(hits):
            if not h:continue
            active[j]+=1;assert active[j]==li
            if prev[j]is not None:
                q,labels=cv2.connectedComponents(cur[j],connectivity=8)
                contact=cv2.dilate(prev[j],np.ones((3,3),np.uint8))
                touches=np.unique(labels[(contact>0)&(cur[j]>0)])
                for m in range(1,q):
                    if m not in touches:bad.append([objs[j]['name'],li,m])
            prev[j]=cur[j]
        segments.append(sum(hits))
    assert not bad and min(segments)>0 and min(active)>0,(bad,active)
    return {'layer_count':len(layers),'final_z_mm':heights[-1],'active_layers':{v['name']:k for v,k in zip(objs,active)},
            'filament_mm':float(re.search(r'^; filament used \[mm\] = ([\d.]+)',text,re.M)[1]),
            'peak_height_delta_mm':round(max(abs(heights[h-1]-v['dimensions_mm'][2])for v,h in zip(objs,active)),5),
            'bridge_infill_layer_ids':bridges,'min_extrusion_moves':min(segments),'warnings':warnings,
            'new_disconnected_islands':bad,'outside_expected_part_moves':0,'support_material':False}
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path)
    ap.add_argument('--trimesh',action='store_true',help='Independent 3MF/STL readback using trimesh and NumPy')
    ap.add_argument('--slicer',type=Path);ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parent.parent/'Rebuilt')
    a=ap.parse_args();out=a.out.resolve();out.mkdir(exist_ok=True,parents=True)
    report={'project':'LittlePaw Mini M1 / M12','stl_sha256':SHA,'unit':'mm','bounds_order':'xmin,ymin,zmin,xmax,ymax,zmax',
        'geometry':'Per-instance exact STL vertex coordinates and triangle index stream. Only XY translations. One build item and one mesh per printed part.',
        'plates':{}}
    if a.slicer:report.update({'slicer':'PrusaSlicer 2.9.8','external_slice_args':SLARGS,
        'test_scope':'Every extrusion segment assigned by XY bounds. Layer occupancy by object. 0.0625 mm grid with 3 px line radius and 1 px connection tolerance screens whole floating islands only. Not a physical print.'})
    for stem,layout in LAYOUTS.items():
        p=out/(stem+'.3mf');generate(a.source,p,layout)
        info=check(a.source,p,layout);report['plates'][p.name]=info
        print('readback',stem,info['faces'],info['spans_mm'],info['minimum_box_gap_mm'],flush=True)
        if a.trimesh:info['independent_check']=independent_check(a.source,p,info)
        if a.slicer:
            with tempfile.TemporaryDirectory(dir=out.parent,prefix='slice-')as d:
                info['slicing']=slice_check(a.slicer.resolve(),p,info,Path(d))
                print('sliced',stem,info['slicing'],flush=True)
    (out/'QA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
if __name__=='__main__':main()

