"""Verify the fixed M13 board manifest and the mechanical M12 equivalence.
Standard library. Read-only unless --record passed with an M12 reference.
Arguments are directories containing KiCad/ and the native .step and .glb files.
"""
from pathlib import Path
import argparse,hashlib,json,re
if not __debug__:raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parents[1]
out=root/'QA'/'Board_fit.json'
name='LittlePaw-Mini-M1'
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def extract(path,ref):
    pcb=path/'KiCad'/(name+'.kicad_pcb')
    native=path/'PCB' if (path/'PCB'/(name+'.step')).exists() else path
    raw=native/(name+'.step')
    rendered=native/(name+'.glb')
    assert sha(pcb)==ref,pcb.name
    st=pcb.read_text('utf8')
    children=lambda tag:re.findall(r'\n\t\('+tag+r'.*?\n\t\)',st,re.S)
    footprints=children(r'footprint "[^"]+"')
    edges=[s for s in children(r'gr_[a-z]+\n') if '(layer "Edge.Cuts")' in s]
    vias=children(r'via\n')
    pads=sum(s.count('\n\t\t(pad ')for s in footprints)
    assert len(footprints)==131 and len(edges)==100 and len(vias)==115 and pads==426
    assert all('(gr_line' in s for s in edges)
    pieces=re.split(rb'#\d+ = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION',raw.read_bytes().split(b'DATA;',1)[1],maxsplit=1)
    assert len(pieces)==2 and len(pieces[0])==7804981
    models={k.name:sha(k)for k in sorted((path/'KiCad/3D').iterdir())if k.is_file()}
    assert len(models)==24
    block_sha=lambda s:digest('\n'.join(sorted(s)).encode('utf8'))
    public={'pcb':ref,'native_step':sha(raw),'native_glb':sha(rendered),'via_count':len(vias)}
    shared={'footprints':len(footprints),'pads':pads,'edge_cuts':len(edges),
            'footprint_blocks_sha256':block_sha(footprints),'edge_blocks_sha256':block_sha(edges),
            'native_step_before_presentation_sha256':digest(pieces[0]),'model_sha256':models}
    return public,shared,set(vias)
def via_center(items):
    assert len(items)==1
    v=next(iter(items))
    assert '(net "VBUS")'in v and '(size 0.45)'in v and '(drill 0.2)'in v
    x,y=map(float,re.search(r'\(at (\S+) ([^)]+)\)',v).groups())
    return [round(x-88.3,5),round(y-85,5)]
def signed_fit():
    a=json.loads((root/'QA/Assembly_check.json').read_text('utf8'))
    ref=a['parts_bounds']
    s,u=ref['Speaker_max'],ref['U3_max']
    assert all(max(s[k],u[k])<min(s[k+1],u[k+1])for k in(0,2))
    assert [round(s[j+1]-s[j],2)for j in (0,2,4)]==[20.8,16.2,10.8]
    gap=round(u[4]-s[5],3)
    alt=round(u[4]-s[4]-12.,3)
    assert gap==a['clearance_mm']['Speaker_max / U3_max']==.85 and alt==-.35
    return {'condition':'Same seat and XY envelope. Negative means overlap of bounding envelopes. Confirm actual production dimensions with supplier.',
            'reference_max_mm':[20.80,16.20,10.80],'clearance_at_10p8_mm':gap,
            'alternative_height_mm':12.0,'signed_clearance_at_12_mm':alt,
            'catalog':'https://item.szlcsc.com/54562906.html',
            'drawing':'https://atta.szlcsc.com/upload/public/pdf/source/20250904/5386C8D024C743911263C974AEB68507.pdf#page=5'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('board',type=Path,nargs='?',default=root.parent.parent/'04-主板工程')
    p.add_argument('--m12',type=Path,help='optional M12 board directory')
    p.add_argument('--record',action='store_true',help='write QA/Board_fit.json after rechecking both versions')
    args=p.parse_args()
    a,g,v=extract(args.board,'a79ca7c45cdb80312a83e788a384092269561d61bfc4dbe52b914517bef1db4a')
    native=json.loads((root/'QA/Native_check.json').read_text('utf8'))
    assert a['native_step']==native['step_sha256'] and a['native_glb']==native['glb_sha256']
    if args.m12:
        b,h,w=extract(args.m12,'80f6d9225658e96906b6d7f967531709c4facb7b57496e5fc75c9279b643a04a')
        assert g==h
        move={'net':'VBUS','datum':'PCB upper left, +Y toward USB, mm','M12':via_center(w-v),'M13':via_center(v-w)}
        assert move['M12']==[2.825,18.4] and move['M13']==[6.32,17.56]
        both={'M12':b,'M13':a,'shared_geometry':g,'moved_via':move,'speaker_U3':signed_fit()}
        if args.record:out.write_text(json.dumps(both,indent=2)+'\n','utf8')
    elif args.record:raise ValueError('Supply --m12 when using --record')
    saved=json.loads(out.read_text('utf8'))
    assert saved['M13']==a and saved['shared_geometry']==g and saved['speaker_U3']==signed_fit()
    if args.m12:assert saved==both
    print('PASS: board, GLB, STEP, footprints, edge cuts and 24 models agree with the recorded mechanical revision.')
    print('Speaker fit: max 10.80 mm passes. 12.00 mm FAILS by 0.35 mm against the U3 envelope.')

