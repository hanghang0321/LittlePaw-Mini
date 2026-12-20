import * as T from 'three'
const first=['SPK_HR','SPK_membrane','SPK_dustcap']
const second=['06_Bay','Cell','Strip1','Strip2']
const hWire=['SPK_P','SPK_N']
const jWire=['BAT_P','BAT_T','BAT_N']
const caps=['KeyL','03_Key']
const mic=['Seal_MIC1','Seal_MIC2']
const face=['01_UI',...caps]
const plug='51021',bp='PHR3',fork='08_PH_Fork'
const speaker=[...first,plug,...hWire]
const pack=[...second,bp,...jWire]
const pc='PCBA',gasket='Seal_SPK',thin='02_Thin',tray='04_Carrier',deck='05_VentDeck',stand='07_EdgeStand'
export const clamp=(x,lo=0,hi=1)=>Math.max(lo,Math.min(hi,x))
const smooth=x=>x*x*(3-2*x)
const lerp=(a,b,t)=>a+(b-a)*t
const vec=(a,b,t)=>a.map((x,i)=>lerp(x,b[i],t))
const between=(x,a=0,b=1)=>smooth(clamp((x-a)/(b-a)))
export function newPose(data,k,battery,time){
 const pos={},tag=[]
 const path=data.paths,body=battery?[tray,deck]:[thin],back=[...body,gasket,...speaker,pc],closed=[...back,...mic,...face]
 const all=[...closed,...(battery?pack:[])]
 const def={angles:[.57,-.60],magnify:1,pivot:null,wires:{},xray:false}
 const set=(ids,x=0,y=0,z=0,rot=0)=>{
  for(const id of ([ids].flat()))pos[id]={v:[x,y,z],rx:rot}
 }
 const label=(id,title,anchor,priority=0)=>tag.push({id,title,anchor,priority})
 const zset=(ids,z)=>set(ids,0,0,z)
 const u=between(time,.12,.83),select=(t0,t1)=>between(time,t0,t1)
 const shots=(a,b,f)=>{
  const left=a.frames[Math.floor(f)],right=a.frames[Math.min(Math.floor(f)+1,a.frames.length-1)],frac=f-Math.floor(f)
  const v=key=>vec(left[key],right[key],frac)
  const wire=left.wire_xyz_mm
  for(const id of Object.keys(wire)){
   def.wires[id]={radius:a.radius_mm,points:wire[id].map((z,i)=>vec(z,right.wire_xyz_mm[id][i],frac))}
  }
  set(a.plug_ids,...v('plug_offset_mm'))
  if(b){
   const rad=lerp(left.tray_rotation_x_deg,right.tray_rotation_x_deg,frac)*Math.PI/180
   const pivot=new T.Vector3(...a.tray_reference_pivot_mm).applyAxisAngle(new T.Vector3(1,0,0),rad)
   const trans=new T.Vector3(...v('tray_target_pivot_mm')).sub(pivot)
   set(a.tray_ids,trans.x,trans.y,trans.z,rad)
  }else{
   set(a.pcba_ids,...v('pcba_offset_mm'));set(a.speaker_ids,...v('speaker_offset_mm'))
  }
 }
 const nearFace=()=>{
  label('01_UI','USB-C',[11.7,-30.65,1.35],1)
  label('01_UI','双麦克风',[2.25,-26.8,4.95])
  label('03_Key','BOOT 右键',[26.52,-22.25,.95])
  label('KeyL','RST 左键',[-3.12,-22.25,.95])
  if(battery)label(deck,'侧出声窗',[12.12,-32.4,-17.10])
  else label(thin,'背面格栅',[10.95,-22.95,-16.73])
 }
 switch(k){
 case 'whole':
 case 'done':
  set(all)
  if(k==='done'){
   def.angles=[.61+Math.PI*2*select(.08,.88),-.56]
   if(!battery)set(stand)
  }
  nearFace()
  if(battery)label('06_Bay','电池托',[30.9,-23,-27])
  break
 case 'explode':{
  const amounts={cover:35,keys:28,mic:16,PCBA:6,speaker:0,speaker_leads:0,speaker_gasket:-7,carrier:-13,deck:-26,pack:-40,pack_tape:-46,tray:-53,pack_leads:-40}
  for(const id of all){
   const grp=id===pc?'PCBA':data.byId[id].group
   const travel=amounts[grp]
   const dx=(id==='KeyL'?-8:id==='03_Key'?8:0)
   set(id,dx,0,travel)
  }
  def.angles=[1.04,-.58]
  label('01_UI','01 面盖',[11.7,1,4.9])
  label(pc,'主板',[11.7,5,1],1)
  label('SPK_HR','扬声器',[21,-23,-8.5])
  if(battery){
   label(tray,'04 托架',[.6,-8,-10])
   label(deck,'05 出声隔板',[11.7,-39,-17.5])
   label('Cell','成品电池',[12,-1,-26],1)
   label('06_Bay','06 电池托',[27,-39,-29])
  }else{
   label(thin,'02 后壳',[11.7,-29,-15])
   label('03_Key','03 键帽',[26.2,-22.3,1])
   label('Seal_MIC2','麦克风垫',[2.25,-26,1.9])
  }
  break}
 case 'pcb':
 case 'inspect':
  set(pc);def.angles=k==='inspect'?[.22+select(.21,.75)*2.90,-.16]:[3.02,-.26]
  label(pc,'H3  喇叭座',[19.8,-7.2,-5.9],1)
  label(pc,'J1  电池座',[11.4,-5.55,-7.8],1)
  label(pc,'USB-C',[11.7,-30.6,1.35])
  label(pc,'音频 ADC',[11.71,-21.38,-2.05])
  label(pc,'D 类功放',[19.22,-16.73,-2.34])
  label(pc,'ESP32-S3',[11.7,-8.5,3.26])
  label(pc,'双麦克风',[2.25,-26.8,1.10])
  label(pc,'BOOT',[24.12,-22.25,.96])
  label(pc,'RST',[-.73,-22.25,.96])
  break
 case 'thin':
  set(thin);def.angles=[.65-.58*u,-.38]
  label(thin,'出声格栅',[11,-22.95,-15.3],1)
  label(thin,'USB-C 槽',[11.7,-32,-2])
  label(thin,'支肩',[23.6,-14,-.7])
  break
 case 'gauge':{
  set('06_Bay')
  const fit=select(.04,.34)-select(.81,.98)
  const roof=select(.36,.54)-select(.64,.82)
  zset('09_Gauge',16*(1-fit))
  if(time>.29&&time<.86)zset(deck,27*(1-roof))
  def.angles=[.57+.76*select(.23,.52)-.73*select(.69,.93),-.51]
  def.xray=time>.32&&time<.81
  label('09_Gauge','09 无电试装规',[11.7,-2.5,-20.68],1)
  label('06_Bay','06 电池仓',[27,-31,-26])
  label(deck,'05 隔板',[30,-17,-19])
  break}
 case 'cradle':
  set(deck);zset(tray,17*(1-u));def.angles=[.67,-.55]
  label(deck,'05 隔板',[3,-38,-18]);label(tray,'04 托架',[25,-9,-5],1);label(tray,'穿线孔',[11.4,-5.55,-15.5])
  break
 case 'gasket':
  set(body);zset(gasket,19*(1-u));def.angles=[.26,-.29]
  label(gasket,'胶框',[11,-15.8,-14.4],1);label(body[0],'出声口',[11,-24,-15.8])
  break
 case 'h3':{
  shots(path.speaker,false,4*u)
  def.angles=[2.11,-.22]
  def.magnify=1.23;def.pivot=[16,-12,28]
  label(plug,'2P 插头',[20.2,-7.2,-6.65],1)
  label(pc,'H3',[18.55,-7.20,-4.35],1)
  label('SPK_HR','带腔扬声器',[19.1,-22.95,-12.9])
  break}
 case 'seat':{
  set(body);set(gasket)
  const q=select(.10,.64)*11+select(.55,.78)*5+select(.72,.94)*6
  shots(path.speaker,false,4+q)
  def.angles=[1.05,-.48]
  label(pc,'主板',[17,-3,3.18])
  label('SPK_HR','音腔',[19.55,-23,-6.0],1)
  label(pc,'USB-C',[11.7,-30.65,1.35])
  break}
 case 'mics':
  set(back)
  zset(mic[1],9*(1-select(.10,.56)));zset(mic[0],9*(1-select(.39,.85)))
  def.angles=[-.11,-.39];def.pivot=[11.7,-20.4,-1];def.magnify=1.15
  label(mic[1],'左 MIC2',[2.25,-26.80,2.04],1)
  label(mic[0],'右 MIC1',[21.15,-26.8,2.04],1)
  label(pc,'USB-C',[11.7,-30.65,1.35])
  break
 case 'keys':
  set('01_UI')
  zset(caps[0],-8*(1-select(.09,.58)));zset(caps[1],-8*(1-select(.42,.90)))
  def.angles=[2.67,-.33]
  label(caps[0],'RST 键帽',[-1.8,-22.25,-.6],1);label(caps[1],'BOOT 键帽',[25.2,-22.25,-.6],1)
  label('01_UI','面盖内侧',[11.7,-10,3.65])
  break
 case 'cover':
  set(back);set(mic);zset(face,17*(1-u))
  def.angles=[.63,-.62]
  label('01_UI','面盖',[4,1,4.9],1);label(pc,'USB-C',[11.7,-30.66,1.35]);label(caps[1],'右侧键帽',[26.22,-22,.92])
  break
 case 'batt':
  set('06_Bay')
  zset('Strip1',5*(1-select(.06,.35)));zset('Strip2',5*(1-select(.1,.4)))
  zset(['Cell',...jWire,bp],15*(1-select(.38,.88)))
  def.angles=[.63,-.67]
  label('Cell','103035',[22,-14,-21.08],1);label(bp,'PHR-3',[11.4,-5.55,-8.6])
  label('06_Bay','06 托盘',[28,-37,-20.2])
  break
 case 'j1':{
  set(closed);def.xray=true
  const t=select(.10,.72)
  shots(path.battery,true,10*t)
  def.angles=[1.94,-.46]
  const s=pos[bp].v[2]
  if(time<.94){
   set(fork,-12*select(.89,.94),0,s-10*(1-select(.02,.16))-19*select(.76,.89))
   label(fork,'绝缘推具',[14.63,-5.55,-24])
  }
  label(pc,'J1 电池座',[11.4,-5.55,-6.7],1)
  label(bp,'PHR-3',[11.4,-5.6,-9.2],1)
  label('Cell','竖起托盘',[21,-25,-26])
  break}
 case 'shut':
  set(closed)
  shots(path.battery,true,10+44*select(.06,.92))
  def.angles=[2.28,-.34]
  label('06_Bay','电池托',[27.1,-38.5,-33.8],1);label(deck,'出声隔板',[30.8,-20,-18.9])
  break
 case 'stand':
  set(closed);set(stand,-18*(1-u))
  def.angles=[-.62,-.54]
  label(stand,'侧立底托',[-4,-8,-19],1);label(caps[0],'避开 RST',[-3.02,-22.25,.95])
  label(pc,'USB-C',[11.7,-30.65,1.35])
  break
 }
 return {...def,pos,tag}
}
