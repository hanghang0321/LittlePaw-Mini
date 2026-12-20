"""Portable consistency and SHA-256 verification. Python standard library only."""
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
import hashlib,json,struct,re,csv,sys,xml.etree.ElementTree as ET
root=Path(__file__).resolve().parents[1]
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda n:json.loads((root/'QA'/n).read_text('utf8'))
shells=read('Printed_parts.json')
slices=read('Slice_check.json')['parts']
assert len(slices)==8 and len(shells)==7
for k,s in shells.items():
    f=root/('Optional'if k.startswith('07')else 'Print')/(k+'.stl')
    assert sha(f)==s['stl_sha256']==slices[k]['stl_sha256']
    assert sha(root/'STEP'/(k+'.step'))==s['step_sha256']
    assert s['watertight']and s['oriented']and s['connected']==1 and s['roundtrip_valid']
    assert f.stat().st_size==84+50*s['faces']
fork=read('Fork_check.json')
assert sha(root/'Tools/08_PH_Fork.stl')==slices['08_PH_Fork']['stl_sha256']==fork['stl_sha256']
assert sha(root/'Tools/08_PH_Fork.step')==fork['step_sha256']
for p in slices.values():assert not p['warnings'] and not p['island_screen'] and p['min_extrusion_moves']>0
ass=read('Assembly_STEP.json');native=read('Native_check.json')
assert ass['native_step']==native['step_sha256'] and not native['hard_conflicts']
assert sha(root/'QA/BoardFrame.json')==native['boardframe_sha256']
for k in ('thin','battery'):
    assert sha(root/'Assembly'/ass[k]['filename'])==ass[k]['sha256']and ass[k]['valid']
asm=read('Assembly_check.json')
assert not asm['conflicts']
assert asm['clearance_mm']['Cell_EOL / 05_VentDeck']==1.28
assert min(native['sweeps_mm']['max_box_insertion'].values())>=.30
assert len(asm['speaker_wire_lengths'])==25
assert [round(d['length_mm'],1)for d in asm['battery_wire_lengths']]==[26.2,27.2,28.2]
for kind in ('speaker','battery'):
    assert len(read('Motion_check.json')[kind])==3
    for rec in read('Motion_check.json')[kind].values():
        assert rec['error']<.01
        if kind=='speaker':assert rec['box_after_exit']>0 and rec['conductor_gap']>0
        if kind=='battery':assert min(rec['cable_tray'],rec['cable_deck'],rec['plug_cell'],rec['tool_tray'])>0
assert native['references']==ass['pcb_count']==131
assert native['native_step_valid'] and native['native_step_solids']==693
for key,dims,solids in [('thin',[29.65,41.,21.75],706),('battery',[38.60,49.5,39.55],715)]:
    info=ass[key]
    assert info['dimensions_mm']==dims and info['solid_count']==solids
    assert info['filename']==key.title()+'_M13.step'
compat=read('Board_fit.json')
g=compat['shared_geometry']
assert (g['footprints'],g['pads'],g['edge_cuts'],len(g['model_sha256']))==(131,426,100,24)
assert compat['M13']['native_glb']==native['glb_sha256'] and compat['M13']['native_step']==native['step_sha256']
assert compat['M13']['pcb']=='a79ca7c45cdb80312a83e788a384092269561d61bfc4dbe52b914517bef1db4a'
assert compat['M13']['via_count']==compat['M12']['via_count']==115
assert compat['speaker_U3']['clearance_at_10p8_mm']==asm['clearance_mm']['Speaker_max / U3_max']==.85
assert compat['speaker_U3']['signed_clearance_at_12_mm']==-.35
reuse=read('Reuse_check.json')
for rel,d in reuse['original_exact'].items():assert sha(root/rel)==d,rel
assert len(reuse['original_exact'])==39 and len(reuse['animation_meshes'])==25
assert len(reuse['rebuilt_stl'])==len(reuse['normalized_step_data'])==8
for rel,d in reuse['rebuilt_stl'].items():assert sha(root/rel)==d,rel
for rel,d in reuse['normalized_step_data'].items():
    payload=(root/rel).read_bytes().split(b'DATA;',1)[1]
    assert hashlib.sha256(re.sub(rb'Open CASCADE STEP translator 7.9 \d+',b'OCCT',payload)).hexdigest()==d,rel
sweep=read('Stroke_check.json')
assert sweep['board']==compat['M13']['pcb'] and sweep['pcb_bands']==49
assert len(sweep['rigid'])==12
for row in sweep['rigid'].values():
    assert row['count']==133 and not row['collisions']
for k,d in sweep['mesh'].items():assert reuse['animation_meshes'][k+'.stl']==d
for name,rec in sweep['beam_exit'].items():
    if name.startswith('MIC'):assert rec['cover_clear_diam_mm']>1.90 and rec['cover_vs_seal_radial_reserve_mm']>.36
    else:assert name=='LED1' and rec['cover_clear_diam_mm']>1.56
for p in root.glob('*.md'):
    for link in re.findall(r'\]\(([^)]+)\)',p.read_text('utf8')):
        if not link.startswith('http'):assert (root/link).is_file(),link
for p in (root/'Source').glob('*.py'):compile(p.read_bytes(),p.name,'exec')
for p in (root/'Images').glob('*.png'):
    f=p.read_bytes()
    assert f[:8]==b'\x89PNG\r\n\x1a\n' and b'IEND'in f[-15:]
    w,h=struct.unpack('>II',f[16:24])
    assert w==(2430 if '_E_'in p.stem else 1920),(p,w,h)
assert len(list((root/'Images').glob('*.png')))==8
assert ET.parse(root/'Templates/Gaskets_1to1.svg').getroot().attrib['width']=='210mm'
assert len(list(csv.reader((root/'外购件.csv').read_text('utf-8-sig').splitlines())))==9
files=sorted(p for p in root.rglob('*')if p.is_file()and p.suffix.lower()not in ('.pyc',)and p.name!='SHA256SUMS.txt')
summary=''.join(sha(f)+'  '+f.relative_to(root).as_posix()+'\n'for f in files)
check=root/'SHA256SUMS.txt'
if '--write'in sys.argv:check.write_text(summary,'utf8')
assert check.read_text('utf8')==summary
print('PASS',len(files),'files. All 8 printable STL, 2 assembly STEP, 8 renders, M13 mechanical references and 12 insertion sweeps agree.')

