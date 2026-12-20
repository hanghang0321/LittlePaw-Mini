import * as T from 'three'
import {gunzipSync,strFromU8} from 'fflate'
import {newPose,clamp} from './kinematics.js'
const $=id=>document.getElementById(id),vec=(...p)=>new T.Vector3(...p)
export function unpack(id){
 const e=$(id),bb=atob(e.textContent.trim())
 e.textContent=''
 const b=new Uint8Array(bb.length)
 for(let i=0;i<b.length;i++)b[i]=bb.charCodeAt(i)
 return gunzipSync(b)
}
export const structured=id=>JSON.parse(strFromU8(unpack(id)))
const coverings=new Set(['01_UI','02_Thin','04_Carrier','05_VentDeck','06_Bay'])
function paint(r){
 const k=r.k,s=r.s
 let color=r.c,specular='#252725',shine=29,side=T.FrontSide,opacity=1,depthWrite=true
 if(k==='Cell'){color='#b5bfc1';specular='#474b48';shine=54}
 if(k==='01_UI'){color='#f7f4e6';specular='#151614';shine=43}
 if(['carrier','deck','tray','stand'].includes(s)){specular='#1c2423';shine=46}
 if(s==='keys'){color='#ed8a4b';specular='#2c251d'}
 if(k==='PCBA'){
  side=T.DoubleSide
  if(s==='soldermask'){opacity=.51;depthWrite=false}
  if(s==='silkscreen'){color='#ffffed'}
  if(s==='component'){specular='#262628';shine=61}
  if(s==='pad'){specular='#655425';shine=46}
 }
 const m=new T.MeshPhongMaterial({color,specular,flatShading:true,shininess:shine,side,transparent:opacity<1,opacity,depthWrite})
 return m
}
const corners=(lo,hi)=>Array.from({length:8},(_,i)=>vec((i&1?lo[0]:hi[0]),(i&2?lo[1]:hi[1]),(i&4?lo[2]:hi[2])))
class Harness{
 constructor(key,origin,r,scene){
  this.source=origin;this.r=r
  const geom=new T.BufferGeometry(),seg=12,ring=65
  const vertices=new Float32Array(seg*ring*3),faces=[]
  for(let i=1;i<ring;i++)for(let a=0;a<seg;a++){
   const u=(i-1)*seg+a,v=(i-1)*seg+(a+1)%seg
   faces.push(u,v,u+seg,v,v+seg,u+seg)
  }
  this.count=seg
  this.attr=new T.BufferAttribute(vertices,3).setUsage(T.DynamicDrawUsage)
  geom.setAttribute('position',this.attr)
  geom.setIndex(faces)
  this.mesh=new T.Mesh(geom,new T.MeshPhongMaterial({color:origin.children[0].material.color,side:T.DoubleSide,flatShading:true,shininess:37,specular:0x272423}))
  this.mesh.frustumCulled=false;this.mesh.castShadow=true;this.mesh.receiveShadow=true
  scene.add(this.mesh);this.mesh.visible=false
 }
 update(ps){
  this.mesh.visible=!!ps
  if(!ps)return
  const n=ps.points.length,p=ps.points.map(k=>vec(...k)),ref=vec(0,1,0)
  if(n!==65)throw Error('Harness samples')
  for(let i=0;i<n;i++){
   const tangent=p[Math.min(i+1,n-1)].clone().sub(p[Math.max(i-1,0)]).normalize()
   if(i===0&&Math.abs(tangent.y)>.94)ref.set(1,0,0)
   const b=tangent.clone().cross(ref).normalize()
   ref.copy(b).cross(tangent).normalize()
   for(let a=0;a<this.count;a++){
    const ang=2*Math.PI*a/this.count
    const q=p[i].clone().addScaledVector(ref,Math.cos(ang)*ps.radius).addScaledVector(b,Math.sin(ang)*ps.radius)
    this.attr.setXYZ(i*this.count+a,q.x,q.y,q.z)
   }
  }
  this.attr.needsUpdate=true
 }
}
export class Studio{
 constructor(data,manual){
  this.data=data;data.byId=Object.fromEntries(data.parts.map(i=>[i.id,i]))
  this.canvas=$('gl');this.manual=manual;this.rot=null;this.zoom=1;this.pan=[0,0];this.showTags=true;this.transparent=null
  this.scene=new T.Scene();this.camera=new T.OrthographicCamera(-50,50,50,-50,.3,1000)
  const gl=this.canvas.getContext('webgl2',{alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'low-power'})
  if(!gl)throw Error('WebGL2 unavailable')
  const renderer=this.renderer=new T.WebGLRenderer({canvas:this.canvas,context:gl,alpha:true,antialias:true,preserveDrawingBuffer:true})
  renderer.setClearColor(0,0);renderer.outputColorSpace=T.SRGBColorSpace
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFShadowMap
  const scene=this.scene
  scene.add(new T.HemisphereLight(0xfffefa,0xe8f4ff,1.46))
  const sun=this.sun=new T.DirectionalLight(0xfff5e3,1.64)
  sun.castShadow=true;sun.shadow.mapSize.set(1024,1024)
  Object.assign(sun.shadow.camera,{near:8,far:390,left:-81,right:81,top:81,bottom:-81});sun.shadow.camera.updateProjectionMatrix()
  sun.shadow.bias=-.00035;sun.shadow.normalBias=.036;sun.shadow.radius=2
  this.fill=new T.DirectionalLight(0xd9f2fe,.98)
  this.rim=new T.DirectionalLight(0xfffaf2,.97)
  scene.add(sun,sun.target,this.fill,this.rim)
  this.groups={};this.boxes={};this.flex={}
  const model=unpack('models')
  if(model.byteLength!==data.bytes)throw Error('Model bytes')
  const buffer=model.buffer
  let count=0
  for(const r of data.records){
   const positions=new Uint16Array(buffer,model.byteOffset+r.pv,r.nv*3)
   const ids=new (r.iw===2?Uint16Array:Uint32Array)(buffer,model.byteOffset+r.iv,r.ni)
   const f=new Float32Array(positions.length)
   for(let j=0;j<positions.length;j++)f[j]=(positions[j]+r.min[j%3])*.001
   const geo=new T.BufferGeometry()
   geo.setAttribute('position',new T.BufferAttribute(f,3));geo.setIndex(new T.BufferAttribute(ids,1));geo.computeBoundingBox();geo.computeBoundingSphere()
   count+=r.ni/3
   const mesh=new T.Mesh(geo,paint(r))
   mesh.castShadow=!mesh.material.transparent;mesh.receiveShadow=!mesh.material.transparent
   mesh.name=r.k+' '+r.s
   if(!this.groups[r.k]){
    const group=new T.Group()
    group.name=r.k;this.groups[r.k]=group;scene.add(group)
   }
   this.groups[r.k].add(mesh)
  }
  if(count!==data.triangles||Object.keys(this.groups).length!==27)throw Error('Incomplete geometry')
  for(const [k,g] of Object.entries(this.groups)){
   const box=new T.Box3().setFromObject(g)
   this.boxes[k]=corners(box.min.toArray(),box.max.toArray())
   if(/^(SPK_[PN]|BAT_[PTN])$/.test(k))this.flex[k]=new Harness(k,g,null,scene)
  }
  this.canvas.dataset.triangles=count
  this.interactions()
 }
 setCam(id){
  this.rot=({front:[0,0],rear:[Math.PI,0],side:[Math.PI*.5,-.09],iso:[.66,-.64]})[id]||null
  this.zoom=1;this.pan=[0,0];this.camId=id
  this.redraw()
 }
 reset(){this.transparent=null;this.rot=null;this.pan=[0,0];this.camId=null;this.zoom=1}
 scale(factor){
  this.zoom=clamp(this.zoom*factor,.63,4.5)
  this.redraw()
 }
 interactions(){
  const c=this.canvas,points=new Map()
  let lastTap=0,begin=0,moved=false
  const spans=()=>{
   const p=Array.from(points.values())
   if(p.length<2)return null
   return {d:Math.max(1,Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y)),mx:(p[0].x+p[1].x)*.5,my:(p[0].y+p[1].y)*.5}
  }
  c.addEventListener('contextmenu',e=>e.preventDefault())
  c.addEventListener('pointerdown',e=>{
   e.preventDefault()
   c.setPointerCapture(e.pointerId);points.set(e.pointerId,{x:e.clientX,y:e.clientY})
   if(points.size===1){begin=performance.now();moved=false}
  })
  c.addEventListener('pointermove',e=>{
   const last=points.get(e.pointerId);if(!last)return
   const dx=e.clientX-last.x,dy=e.clientY-last.y
   if(!moved&&Math.hypot(dx,dy)<1.0)return
   if(!moved){this.manual();moved=true}
   const before=spans()
   points.set(e.pointerId,{x:e.clientX,y:e.clientY})
   if(points.size>1){
    const after=spans()
    this.zoom=clamp(this.zoom*after.d/before.d,.63,4.5)
    this.pan[0]+=after.mx-before.mx;this.pan[1]+=after.my-before.my
   }else if(e.buttons===2||e.shiftKey){
    this.pan[0]+=dx;this.pan[1]+=dy
   }else{
    this.rot=this.rot||[...this.pose.angles]
    this.rot[0]-=dx*.009;this.rot[1]=clamp(this.rot[1]+dy*.009,-1.53,1.53)
    this.camId=null
   }
   this.redraw()
  })
  const release=e=>{
   points.delete(e.pointerId)
   if(!points.size&&!moved&&performance.now()-begin<260){
    if(performance.now()-lastTap<320)this.setCam(null)
    lastTap=performance.now()
   }
  }
  for(const ev of ['pointerup','pointercancel','lostpointercapture'])c.addEventListener(ev,e=>{if(points.has(e.pointerId))release(e)})
  c.addEventListener('wheel',e=>{e.preventDefault();this.manual();this.scale(Math.exp(clamp(-e.deltaY*.0013,-.36,.36)))},{passive:false})
 }
 resize(){
  const r=this.canvas.parentElement.getBoundingClientRect()
  const w=this.w=Math.max(1,Math.round(r.width)),h=this.h=Math.max(1,Math.round(r.height))
  const ratio=Math.min(2,window.devicePixelRatio||1,Math.sqrt(1850000/(w*h)))
  this.renderer.setPixelRatio(ratio)
  this.renderer.setSize(w,h,false)
  $('wires').setAttribute('viewBox','0 0 '+w+' '+h)
  this.redraw()
 }
 draw(k,b,t){
  if(!this.w)this.resize()
  const pose=newPose(this.data,k,b,t)
  if(k==='explode'&&this.w<this.h*1.2)pose.angles=[.42,-1.08]
  this.k=k;this.pose=pose;this.batt=b;this.tick=t
  const visible=[]
  for(const [id,o]of Object.entries(this.groups)){
   const p=pose.pos[id]
   o.visible=!!p
   if(!p)continue
   const v=p.v
   o.position.set(...v);o.rotation.set(p.rx,0,0);o.updateMatrix()
   if(id!=='08_PH_Fork'||k!=='j1'){
    for(const h of this.boxes[id])visible.push(h.clone().applyMatrix4(o.matrix))
   }
  }
  this.vertices=visible
  for(const [key,line] of Object.entries(this.flex))line.update(pose.wires[key])
  this.redraw()
 }
 redraw(){
  if(!this.pose||!this.w||!this.vertices.length)return
  const {k,pose,w,h,camera,renderer}=this
  const transparent=this.transparent??pose.xray
  const xrayBtn=$('xray')
  if(xrayBtn){xrayBtn.setAttribute('aria-pressed',String(transparent));xrayBtn.disabled=!Array.from(coverings).some(id=>this.groups[id]?.visible)}
  for(const id of coverings){
   const obj=this.groups[id]
   if(!obj?.visible)continue
   const m=obj.children[0].material
   if(m.transparent!==transparent){
    m.transparent=transparent;m.opacity=transparent?.17:1
    m.depthWrite=!transparent;m.needsUpdate=true;obj.children[0].castShadow=!transparent
   }
  }
  const [yaw,pitch]=this.rot||pose.angles
  const z=vec(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch))
  const x=vec(Math.cos(yaw),0,-Math.sin(yaw)),y=z.clone().cross(x)
  const stats=q=>{
   const v=this.vertices.map(p=>p.dot(q)),lo=Math.min(...v),hi=Math.max(...v)
   return {mid:(lo+hi)/2,span:hi-lo}
  }
  const hor=stats(x),ver=stats(y),deep=stats(z)
  const center=x.clone().multiplyScalar(hor.mid).addScaledVector(y,ver.mid).addScaledVector(z,deep.mid)
  const cond=!this.rot&&this.zoom===1
  if(pose.pivot&&cond)center.lerp(vec(...pose.pivot),.86)
  const small=w<600
  const availWidth=w-(small?64:120),availHeight=h-(small?99:135)
  let unit=Math.min(availWidth/Math.max(hor.span,2),availHeight/Math.max(ver.span,2))
  unit*=this.zoom*(pose.pivot&&cond?pose.magnify:1)
  const manual=this.pan
  const w2=w/(2*unit),h2=h/(2*unit)
  center.addScaledVector(x,-clamp(manual[0],-.75*w,.75*w)/unit)
  center.addScaledVector(y,(clamp(manual[1],-.72*h,.72*h)+(small?4:6))/unit)
  camera.position.copy(center).addScaledVector(z,240);camera.up.copy(y);camera.lookAt(center)
  Object.assign(camera,{left:-w2,right:w2,bottom:-h2,top:h2})
  camera.updateProjectionMatrix();camera.updateMatrixWorld()
  this.sun.position.copy(center).addScaledVector(z,95).addScaledVector(x,-88).addScaledVector(y,115)
  this.sun.target.position.copy(center)
  this.fill.position.copy(z).multiplyScalar(50).addScaledVector(x,87).addScaledVector(y,25)
  this.rim.position.copy(z).multiplyScalar(-75).addScaledVector(x,29).addScaledVector(y,55)
  this.renderer.render(this.scene,camera)
  this.canvas.dataset.step=k
  this.canvas.dataset.time=String(this.tick)
  this.canvas.dataset.parts=Object.values(this.groups).filter(g=>g.visible).length
  document.querySelectorAll('[data-c]').forEach(e=>e.setAttribute('aria-pressed',String(this.camId===e.dataset.c)))
  this.annotate(yaw)
 }
 annotate(yaw){
  const {k,w,h,pose}=this
  const tags=$('annotations'),lines=$('wires')
  let notes=pose.tag
  if(!this.showTags){tags.replaceChildren();lines.replaceChildren();return}
  const front=Math.cos(yaw)>.02
  if(['pcb','inspect'].includes(k))notes=notes.filter((t,i)=>i===2||(front?i>=5:i<5))
  if(['whole','done'].includes(k)){
   notes=notes.filter((t,i)=>i===0||(i===1&&front)||(i===2&&Math.sin(yaw)>-.22)||(i===3&&Math.sin(yaw)<.22)||(i===4&&(this.batt||!front))||i===5)
   if(this.transparent){
    notes=[]
    notes.push({id:'PCBA',anchor:[11.7,-12,0],title:'主板',priority:1},{id:'SPK_HR',anchor:[9,-23,-12.5],title:'带腔喇叭',priority:1})
    if(this.batt)notes.push({id:'Cell',anchor:[13,-24,-27],title:'成品电池',priority:1})
   }
  }
  const compact=w<575
  const items=[]
  for(const {id,title,anchor,priority} of notes){
   const obj=this.groups[id]
   if(!obj||!obj.visible)continue
   const p=vec(...anchor).applyMatrix4(obj.matrixWorld).project(this.camera)
   const px=(1+p.x)*w/2,py=(1-p.y)*h/2
   if(px<6||px>w-6||py<8||py>h-10)continue
   items.push({id,title,px,py,priority})
  }
  const result=[],text=[]
  let selected=items.sort((a,b)=>b.priority-a.priority).slice(0,compact?4:7)
  selected.sort((a,b)=>a.px-b.px)
  const mid=selected.length===1?Number(selected[0].px<w/2):Math.ceil(selected.length/2)
  const vspace=compact?36:45,low=compact?70:91,high=h-(compact?62:78)
  for(let side=0;side<=1;side++){
   const col=side?selected.slice(mid):selected.slice(0,mid)
   col.sort((a,b)=>a.py-b.py)
   let last=-999
   for(let i=0;i<col.length;i++){
    const {px,py,title,priority}=col[i]
    let destY=clamp(py+(py<h/2?-22:20),Math.max(last+vspace,low),high-vspace*(col.length-i-1))
    if(side&&Math.abs(h/2-destY)<(compact?43:55)&&col.length===1)destY=py<=h/2?h/2-58:h/2+58
    last=destY
    const zone=compact?42:55
    const edge=side&&Math.abs(h/2-destY)<zone+15?(compact?47:69):(compact?10:24)
    const extra=compact?16:24
    const width=Math.ceil(Array.from(title).reduce((s,c)=>s+(c.charCodeAt(0)>255?1:.585),0)*(compact?11:13)+extra)
    const endX=side?w-edge-width+4:edge+width-4
    const bendX=endX+(side?-1:1)*Math.min(26,Math.abs(px-endX)*.42)
    const colr=priority?'#09735c':'#547f72'
    result.push('<path d="M'+px.toFixed(2)+' '+py.toFixed(2)+' L'+bendX.toFixed(1)+' '+destY.toFixed(1)+' H'+endX+'" fill="none" stroke="white" opacity=".86" stroke-width="3.2"/><path d="M'+px.toFixed(2)+' '+py.toFixed(2)+' L'+bendX.toFixed(1)+' '+destY.toFixed(1)+' H'+endX+'" fill="none" stroke="'+colr+'" stroke-width="1.1"/><circle cx="'+px+'" cy="'+py+'" r="3.85" fill="'+colr+'" stroke="white" stroke-width="1.5"/>')
    text.push('<span class="tag'+(priority?' hot':'')+'" style="top:'+destY+'px;'+(side?'right':'left')+':'+edge+'px">'+title+'</span>')
   }
  }
  lines.innerHTML=result.join('');tags.innerHTML=text.join('')
 }
}
