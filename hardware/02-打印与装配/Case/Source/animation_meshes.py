from generate import *
dst=work/'animation';dst.mkdir(exist_ok=True,parents=True)
common='both';power='battery';desk='thin'
data=[]
def emit(id,title,variant,phase,group,color,delta,note=''):
    part=get(id)
    path=dst/(id+'.stl')
    part.exportStl(str(path),tolerance=.009,angularTolerance=.115,relative=False,parallel=False)
    mm=tm.load_mesh(path)
    assert mm.is_watertight and mm.body_count==1,(id,mm.body_count,mm.is_watertight)
    data.append(dict(id=id,name=title,variant=variant,step=phase,group=group,color=color,file=path.name,
                     from_offset_mm=delta,center_mm=mm.bounds.mean(axis=0).round(4).tolist(),
                     bounds_mm=mm.bounds.round(4).tolist(),note=note,sha256=sha(path)))
    print('mesh',id,len(mm.faces),flush=True)
# Shared assembly. Offsets are explicit final-coordinate translations in the same RH axes as the STL.
emit('01_UI','操作面盖',common,8,'cover','#F5F1E6',[0,0,34],'先倒置面盖，装入左右键帽。末步让 USB-C 朝 Y 负方向，垂直合盖，四角依次扣合。')
emit('02_Thin','薄款后壳',desk,1,'carrier','#275B5E',[0,0,-16],'背面格栅朝外，开槽对准 USB-C。声腔放在裸露的内侧台阶上。')
emit('04_Carrier','电池款音腔托架',power,1,'carrier','#275B5E',[0,0,-16],'大开口对准扬声器。上方小矩孔用于电池线。')
emit('05_VentDeck','出声层和隔板',power,2,'deck','#73AC9B',[0,0,-31],'隔板平面朝电池，四个外扣朝音腔托架。三边出音窗必须保持畅通。')
emit('Seal_SPK','扬声器闭孔双面胶框',common,3,'speaker_gasket','#79786B',[0,0,-10],'贴在声腔边框上，全周密封。胶带不压振膜。')
for id,title,c in [('SPK_HR','扬声器原厂音腔','#20282B'),('SPK_membrane','振膜示意','#3C4449'),('SPK_dustcap','防尘帽示意','#12171B')]:
    emit(id,title,common,4,'speaker',c,[0,0,-4],'振膜朝 Z 负向。出线位于 X 正侧靠天线端。')
for id,title,c in [('SPK_P','扬声器红线正','#D95137'),('SPK_N','扬声器黑线负','#20232D'),('51021','PicoBlade 51021-0200 露出段','#E1DECA')]:
    emit(id,title,common,5,'speaker_leads',c,[0,0,-4],'H3 1 黑负 2 红正。只握胶壳，沿 +Z 对准插入板背座。先核实原厂胶壳 1 号腔接黑线，2 号腔接红线。')
emit('06_Bay','隔离电池托',power,6,'tray','#2A5457',[0,0,-68],'固定绝缘贴和成品电池。线束穿过两层小矩孔，断电核极性后插入 J1，最后四角压合。')
for n in (1,2):emit('Strip'+str(n),'电池绝缘固定贴 '+str(n),power,6,'pack_tape','#D3D9CE',[0,0,-59],'绝缘固定，胶层不超过 0.42 mm。')
emit('Cell','带保护板和热敏电阻的成品电池',power,6,'pack','#899495',[0,0,-51],'含膜、温感和保护板最大 39×32×11 mm，出线朝 Y 正向。不可挤压。')
for id,title,c in [('BAT_P','电池正极','#D95137'),('BAT_T','温度检测','#F4BD48'),('BAT_N','电池负极','#232831'),('PHR3','JST PHR-3 露出段','#F3EFDC')]:
    emit(id,title,power,6,'pack_leads',c,[0,0,-51],'断开 USB-C。先把插头由隔板穿向主板，再对准 J1，沿 +Z 插入。1 正 2 温度 3 负。')
for id,title,x in [('Seal_MIC2','左侧 MIC2 密封垫',2.25),('Seal_MIC1','右侧 MIC1 密封垫',21.15)]:
    emit(id,title,common,7,'mic','#6B7978',[0,0,17],'孔中心 '+str(x)+', −26.80。孔位靠天线端，避开声孔贴在拾音器顶盖上。')
for id,title,dx in [('KeyL','左侧 RST 键帽',-12),('03_Key','右侧 BOOT 键帽',12)]:
    emit(id,title,common,8,'keys','#F2985E',[dx,0,26],'窄头朝外，宽面朝开关。按键帽从面盖开口沿 +Z 滑入，保持到合盖。')
emit('07_EdgeStand','可选薄款侧立底托',desk,9,'stand','#80B2A1',[-25,0,0],'RST 一侧朝底托，按键悬在槽内。沿 X 负方向落入，USB-C 和出音面均留空。')
manifest={'units':'mm','frame':'Right handed. PCB F copper top-left datum is (0,0,0). +X to BOOT, +Y toward antenna, +Z toward F face and mic windows. USB-C exits toward -Y. B plane is z=-1.20. All STL already at installed global positions, no recenter, no final rotation. PCB spans [0,23.40] x [-30,0].','variants':{'thin':'both+thin','battery':'both+battery'},'colors':'sRGB hex. Cosmetic only.','pcb':{'id':'PCBA','step':5,'from_offset_mm':[0,0,9],'note':'F 面朝 +Z。H3 和 J1 均在 B 面，端子由下向上接入。装配期间保持按键和电源断开，先接喇叭，接电池以前核极性。'},'notes':['from_offset_mm 用于爆炸展示，带线局部位移须视为示意。成品线束不允许拆线和拉长。','装入前体、面盖与电池仓可作为三个可独立准备的组合。先理线、再扣合。电池插头从后往前穿过隔板和背壳，最后接入。','动画用非等时分解。实装时只按胶壳，禁止沿导线拉扯连接器或热插拔。'], 'parts':data}
save(dst/'assembly.json',manifest)

