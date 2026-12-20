"""Create physical-size gasket cutting references. Geometry units mm. Binary DXF not needed."""
from pathlib import Path
from math import pi
import sys
repo=Path(__file__).resolve().parents[min(4,len(Path(__file__).resolve().parents)-1)]
if (repo/'lab/cad').is_dir():sys.path.insert(0,str(repo/'lab/cad'))
import ezdxf
import csv
folder=Path(__file__).resolve().parents[1];out=folder/'Templates';out.mkdir(exist_ok=True)
# A4 portrait. Every SVG physical dimension is explicit, matching DXF modelspace to 1:1.
parts=[]
def rect(layer,x,y,w,h,r):
    parts.append((layer,'rect',x-w/2,y-h/2,w,h,r))
def circ(layer,x,y,r):
    parts.append((layer,'circle',x,y,r))
rect('SPK',36,69,20.2,15.6,.90);rect('SPK',36,69,17.4,12.8,.50)
for x in (31,41):
    rect('MIC',x,108,3.50,4.30,.26)
    circ('MIC',x,108-.45,.60)
for x in (29,43):rect('PACK',x,151,6.,28.,.40)
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">',
'<title>小爪 Mini M1 / M12 — 1:1 外购垫片裁切尺寸</title>',
'<rect x="0" y="0" width="210" height="297" fill="white"/>',
'<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="#163A38">']
def text(x,y,s,sz=3.6,col='#173C39',weight=400):
    svg.append(f'<text x="{x}" y="{y}" font-size="{sz}" fill="{col}" font-weight="{weight}">{s}</text>')
text(16,21,'小爪 Mini M1',8,weight=700);text(143,20,'M12   /   1 ∶ 1   /   mm',4.5,weight=700)
text(16,32,'密封垫与固定贴裁切图',5.2,weight=700)
text(16,42,'用 A4 纸、100% 实际大小打印。关闭缩放与适合页面。实测两把 50 mm 标尺后再裁切。')
text(16,51,'细黑线表示刀路中心。每种厚度单独裁切。此图不含刀缝补偿，也不含安装背纸。',3.35,'#536561')
for y,t,rows in [(62,'A   扬声器胶框    × 1',('20.20 × 15.60，外角 R0.90。安装后厚 1.00。','内孔 17.40 × 12.80，内角 R0.50。','闭孔绝缘双面胶。沿音腔周圈贴合，振膜全部留空。')),
               (98,'B   拾音器软垫    × 2',('3.50 × 4.30，外角 R0.26。名义压后厚 0.94。','孔径 1.20，中心向图上方偏 0.45，朝天线。','用低压力闭孔泡棉。孔心与麦克风实际声孔对齐。')),
               (138,'C   电池固定贴    × 2',('每条 6.00 × 28.00，外角 R0.40，厚 0.42。','仅电池版使用。固定贴位于托底与成品外膜之间。','按电池供方要求选可移除绝缘胶，禁止重叠。'))]:
    text(62,y,t,4.8,weight=700)
    for j,line in enumerate(rows):text(62,y+8+6*j,line,3.5)
text(16,187,'实尺寸检查',4.8,weight=700)
text(16,198,'下方横、竖标尺的两个端点之间均为 50.00 mm。',3.5)
text(16,206,'DXF 只含轮廓。导入时选择 mm，每种材料只使用相应图层。',3.5)
text(16,214,'装配前先在绝缘样块上试贴，不用电池或电路板作裁切垫板。',3.5)
text(16,239,'50 mm',4.0)
text(146,239,'50 mm',4.0)
text(16,279,'LittlePaw  /  Mini M1   •   SPK    MIC    PACK',3.5,'#536561')
svg+=['</g>','<g stroke="#244A43" stroke-width=".16" fill="none">',
      '<path d="M16 230h50 M16 228v4 M66 228v4 M138 222v50 M136 222h4 M136 272h4"/>','</g>',
      '<g fill="none" stroke="black" stroke-width=".08">']
drawing=ezdxf.new('R2010',setup=False,units=4)
drawing.header['$MEASUREMENT']=1
space=drawing.modelspace()
for name,i in [('SPK',3),('MIC',1),('PACK',5)]:drawing.layers.add(name,color=i)
def seg(layer,x,y,a,b):
    space.add_line((x,297-y),(a,297-b),dxfattribs={'layer':layer})
def arc(layer,x,y,r,a,b):
    space.add_arc((x,297-y),r,a,b,dxfattribs={'layer':layer})
for layer,kind,*arg in parts:
    if kind=='circle':
        x,y,r=arg
        svg.append(f'<circle cx="{x}" cy="{y}" r="{r}"/>')
        space.add_circle((x,297-y),r,dxfattribs={'layer':layer})
    else:
        x,y,w,h,r=arg
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>')
        seg(layer,x+r,y,x+w-r,y);seg(layer,x+r,y+h,x+w-r,y+h)
        seg(layer,x,y+r,x,y+h-r);seg(layer,x+w,y+r,x+w,y+h-r)
        arc(layer,x+r,y+r,r,90,180);arc(layer,x+w-r,y+r,r,0,90)
        arc(layer,x+r,y+h-r,r,180,270);arc(layer,x+w-r,y+h-r,r,270,360)

svg+=['</g>','</svg>']
(out/'Gaskets_1to1.svg').write_text('\n'.join(svg)+'\n','utf8')
drawing.saveas(out/'Gaskets_mm.dxf')
rd=ezdxf.readfile(out/'Gaskets_mm.dxf');assert not rd.audit().has_errors and rd.units==4 and len(rd.modelspace())==50
data=[
['物件','适用','数量','型号或尺寸 mm','板端或贴装要求','采购及验收说明','来源'],
['扬声器原厂接线音腔','通用',1,'HDK-181308ZA-BOX10 / C51889623 / 8Ω 1W','51021-0200 插 H3，1 黑负 2 红正，25±3','厂图 10.5±0.3，先签认成品最大 20.80×16.20×10.80，商城摘要 12 mm 超限不可装。核实原厂 1 号腔和出线位置，板端座已计入 SMT','https://item.szlcsc.com/54562906.html'],
['声腔密封框','通用',1,'20.2×15.6，内开 17.4×12.8，安装厚 1.00','扬声器前框与 02 或 04 内壁之间','低压闭孔、全周绝缘双面胶，不能碰振膜','Templates/Gaskets_mm.dxf，SPK 层'],
['顶进音密封软垫','通用',2,'3.50×4.30，孔径 1.20，上偏 0.45','压后空间约 0.94，按实测选软度及厚度','闭孔软泡棉，未压可由 1.20 试起','Templates/Gaskets_mm.dxf，MIC 层'],
['带保护和 NTC 的成品电池包','电池款',1,'单节 3.7 V / 4.20 V，目标 1000 mAh，103035 尺寸级','PHR-3，1 正、2 温感、3 负，10k B3435，柔线自由长 27.2±1.0','出厂压好，不收裸电芯。含包覆、温感、保护满电外包最大 32×39×11.0，含寿命增厚不超过 12.10。链接仅为选型线索，未核供方可交付性','https://zecbattery.com/product-detail/b2wDeXvB'],
['电池绝缘可移除固定贴','电池款',2,'6×28×0.42','平行贴底，中心距 14.4','闭孔绝缘材料，须经电池供应商允许，勿重叠','Templates/Gaskets_mm.dxf，PACK 层'],
['数据电源线','通用',1,'USB-C，外模试验包络宽 14.2 高 7.0','金属口至外模起点名义距离至少 1.30','自备合规数据线，先断电试插，避免大头线和异形护套','README.md'],
['H3 板端座，已在 SMT 清单中','通用',0,'53398-0271 / C122410','2P 立贴 1.25','用于核对配套，不重复采购','https://item.szlcsc.com/123679.html'],
['J1 板端座，已在 SMT 清单中','通用',0,'B3B-PH-SM4-TB(LF)(SN) / C160353','3P 立贴 2.00','用于核对配套，不重复采购','https://item.szlcsc.com/171733.html']]
with (folder/'外购件.csv').open('w',encoding='utf-8-sig',newline='')as p:csv.writer(p).writerows(data)

