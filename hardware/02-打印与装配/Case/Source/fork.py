"""Optional insulated PHR-3 press fork. Contact points face +Z on the installed housing."""
from generate import *
out=base/'Tools';out.mkdir(exist_ok=True)
left=[(7.72,-9.80),(7.72,-15.20),(6.64,-20.10),(6.64,-29.5),(5.70,-34.5),
      (5.70,-49.0),(6.90,-50.2)]
polygon=left+[(22.8-x,z) for x,z in left[::-1]]+[(14.18,-9.80),(14.18,-31.5),
                                                (13.18,-32.5),(9.62,-32.5),(8.62,-31.5),(8.62,-9.80)]
q=profileY(polygon,4.20,6.90)
m=cq.Workplane(obj=q).edges('|Y').fillet(.20).val()
assert m.isValid()and len(m.Solids())==1
lo=m.rotate((0,0,0),(1,0,0),90)
bb=lo.BoundingBox();lo=lo.translate((-bb.center.x,-bb.center.y,-bb.zmin))
a=out/'08_PH_Fork.step';b=out/'08_PH_Fork.stl'
(work/'animation').mkdir(exist_ok=True)
m.exportStl(str(work/'animation/08_PH_Fork.stl'),tolerance=.007,angularTolerance=.08,relative=False,parallel=False)
m.exportStep(str(a));lo.exportStl(str(b),tolerance=.007,angularTolerance=.08,relative=False,parallel=False)
g=tm.load_mesh(b)
assert g.body_count==1 and g.is_winding_consistent and g.is_watertight and g.volume>1
assert cq.importers.importStep(str(a)).val().isValid()
vals={'print_dimensions_mm':sizes(lo),'is_watertight':bool(g.is_watertight),'triangles':int(len(g.faces)),'step_sha256':sha(a),'stl_sha256':sha(b)}
for k in ('04_Carrier','05_VentDeck','BAT_P','BAT_T','BAT_N','SPK_P','SPK_N','PHR3'):
    t=get(k);d=m.distance(t)
    if d<1e-6:
        assert k=='PHR3' and m.intersect(t).Volume()<1e-6
    vals[k+'_gap_mm']=round(d,5)
print(vals,flush=True)
save(qa/'Fork_check.json',vals)

