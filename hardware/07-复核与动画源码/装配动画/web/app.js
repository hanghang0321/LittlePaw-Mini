import {Studio,structured} from './studio.js'
import {itinerary,partsList} from './guide.js'
const $=id=>document.getElementById(id), all=s=>Array.from(document.querySelectorAll(s))
const paths={
 battery:'M3 6h15q2 0 2 2v8q0 2-2 2H3q-2 0-2-2V8q0-2 2-2M23 10v4 M5 10v4m4-4v4m4-4v4',
 usb:'M4 7h16a3 3 0 0 1 3 3v4a3 3 0 0 1-3 3H4a3 3 0 0 1-3-3v-4a3 3 0 0 1 3-3M8 12h8',
 list:'M9 5h12M9 12h12M9 19h12M2 5l1 1 2-2M2 12l1 1 2-2M2 19l1 1 2-2',
 pin:'M12 4a7 7 0 1 0 .001 0M12 8a3 3 0 1 1-.001 0M12 18v4',
 home:'M4 10a8 8 0 1 1 1.5 7M4 4v6h6M12 9v6M9 12h6',
 expand:'M3 9V4h6M15 4h6v5M21 15v5h-6M9 20H3v-5',
 exit:'M9 4v6H3M21 10h-6V4M15 20v-6h6M3 14h6v6',
 plus:'M5 12h14M12 5v14',minus:'M5 12h14',
 move:'M3 12h18M12 3v18M6 9l-3 3 3 3m12-6 3 3-3 3M9 6l3-3 3 3m-6 12 3 3 3-3',
 restart:'M4 10a8 8 0 1 1 1.5 7M4 4v6h6',
 prev:'M5 5v14M19 5 8 12l11 7z',next:'M19 5v14M5 5l11 7-11 7z',
 play:'M6 4Q6 2 8 3l13 8q1.5 1 0 2L8 21q-2 1-2-1z',
 pause:'M5 4h5v16H5zM15 4h5v16h-5z',
 steps:'M4 6h16M4 12h16M4 18h16',down:'M6 9l6 6 6-6',
 box:'m12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
 close:'m6 6 12 12M6 18 18 6',arrow:'M4 12h16M14 6l6 6-6 6',check:'M12 2a10 10 0 1 0 .001 0M7 12l3 3 7-7',
 warn:'M3 21q-2 0-1-2L11 3q1-2 2 0l9 16q1 2-1 2zM12 9v5M12 17v.02',
 xray:'M2 12q10-16 20 0-10 16-20 0M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0'
}
function ic(n){return '<i><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[n]+'"/></svg></i>'}
function puticons(){all('i[data-i]').forEach(i=>{i.outerHTML=ic(i.dataset.i)})}
const two=n=>String(Math.floor(n)).padStart(2,'0')
const clock=n=>two(n/60)+':'+two(n%60)
const check=(x,w=false)=>'<div class="check'+(w?' warn':'')+'"><h3>'+ic(w?'warn':'check')+x[0]+'</h3>'+x[1]+'</div>'
const pins=x=>'<div class="pins">'+x.map(([s,c])=>'<span><b style="background:'+c+'"></b>'+s+'</span>').join('')+'</div>'
const specs=x=>'<dl class="specs">'+x.map(([a,b,c])=>'<div><dt>'+a+'</dt><dd>'+b+(c?'<small>'+c+'</small>':'')+'</dd></div>').join('')+'</dl>'
const mast=(kind,title,text)=>'<div class="over">'+kind+'</div><h1>'+title+'</h1><p class="lead">'+text+'</p>'
const single=(a,b)=>'<button class="wide" data-to="'+a+'"><span>'+b+'</span>'+ic('arrow')+'</button>'
let large=true,mode='whole',index=0,time=0,last=0,playing=false,seq=[],total=0,frame=0,rate=1,studio,meta,limited=false
let lastMode='',hold=false
const defaults=[32,39,11,12.1],measure=['成品宽','成品长','满电厚','寿命末厚上限']
let inputs=defaults.slice()
function sheetSize(){
 return '<p class="fithead">填入供应商确认的成品包络，单位 mm。宽和长取全寿命最大值，含包膜、保护板及封边。初始值为设计上限。</p><div class="fitfields">'+measure.map((v,i)=>'<label>'+v+'<input type="number" inputmode="decimal" min="0.01" step="0.01" max="200" id="mm'+i+'" aria-label="'+v+'，毫米"></label>').join('')+'</div><div id="readfit" aria-live="polite"></div><button id="refit">恢复设计上限</button><p>内腔净宽 34.44，净长 46.95，净高 13.80。按左右居中、USB-C 端留 1.00、底贴厚 0.42 计算。正值只表示名义间隙。不得靠压紧电池消除间隙。</p><details class="cross" open><summary>查看兼容壳体剖面与无电试装规</summary><a aria-label="电池仓余量静态示意"><img alt="原设计电池仓、固定贴与量规示意" src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjQwIiBoZWlnaHQ9Ijg3MiIgdmlld0JveD0iMCAwIDEyNDAgODcyIiByb2xlPSJpbWciIGFyaWEtbGFiZWxsZWRieT0idCBkIj4KPHRpdGxlIGlkPSJ0Ij7lsI/niKogTWluaSBNMSDnlLXmsaDku5PkvZnph4/kuI7or5Xoo4U8L3RpdGxlPjxkZXNjIGlkPSJkIj7npLrmhI/lm77mmL7npLrmiJDlk4HljIXjgIHmiZjnm5jlkoznu53nvJjotLTnmoTlsLrlr7jlhbPns7vlj4rpgILphY3kvY3nva7jgILml6DnlLXor5Xoo4Xop4TnlKjlkI7lj5blh7rjgII8L2Rlc2M+CjxkZWZzPgo8cGF0dGVybiBpZD0iaCIgcGF0dGVyblVuaXRzPSJ1c2VyU3BhY2VPblVzZSIgd2lkdGg9IjYiIGhlaWdodD0iNiIgcGF0dGVyblRyYW5zZm9ybT0icm90YXRlKDM1KSI+PHJlY3Qgd2lkdGg9IjYiIGhlaWdodD0iNiIgZmlsbD0iI2ZmZjNkZiIvPjxwYXRoIGQ9Ik0wIDBWNiIgc3Ryb2tlPSIjZDg5MjM1IiBzdHJva2Utd2lkdGg9IjIiLz48L3BhdHRlcm4+CjxzdHlsZT50ZXh0e2ZvbnQtZmFtaWx5OidNaWNyb3NvZnQgWWFIZWknLCdOb3RvIFNhbnMgQ0pLIFNDJyxzYW5zLXNlcmlmO2ZpbGw6IzE3M2UzOH0gLmVue2ZvbnQtZmFtaWx5OidDb25zb2xhcycsJ1NGTW9uby1SZWd1bGFyJyxtb25vc3BhY2U7bGV0dGVyLXNwYWNpbmc6MXB4fSAubm90ZXtmaWxsOiM1MDY3NjN9IC5hY2NlbnR7ZmlsbDojMDg3NTVlfSAub3Jhbmdle2ZpbGw6I2FhNTkwZn0gLmlua3tmaWxsOiNmZmZ9IC5kaW17c3Ryb2tlOiM0NzZlNjk7c3Ryb2tlLXdpZHRoOjEuMztmaWxsOm5vbmV9IC5kYXNoe3N0cm9rZS1kYXNoYXJyYXk6NSA0fTwvc3R5bGU+CjxyZWN0IGlkPSJ0YWciIHg9Ii00LjQiIHk9Ii00LjQiIHdpZHRoPSI4LjgiIGhlaWdodD0iOC44IiByeD0iNCIgZmlsbD0iIzE4Nzk2NiIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjIiLz4KPC9kZWZzPjxyZWN0IHdpZHRoPSIxMjQwIiBoZWlnaHQ9Ijg3MiIgZmlsbD0iI2Y1ZjdmMyIvPgo8dGV4dCB4PSI0NiIgeT0iNDEiIGNsYXNzPSJlbiBhY2NlbnQiIGZvbnQtc2l6ZT0iMTYiIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJzdGFydCI+TElUVExFUEFXICAgIC8gICAgTUlOSSBNMSAgICAvICAgIE0xMjwvdGV4dD4KPHRleHQgeD0iNDQiIHk9Ijg5IiBjbGFzcz0iIiBmb250LXNpemU9IjM1IiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPueUteaxoOS7k+S9memHj+S4juivleijhTwvdGV4dD4KPHRleHQgeD0iMTE5NiIgeT0iNDMiIGNsYXNzPSJub3RlIiBmb250LXNpemU9IjE3IiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0iZW5kIj4wNiAgIOeUteaxoOaJmCAgICAgKyAgICAgMDUgICDlh7rlo7DpmpTmnb88L3RleHQ+Cjx0ZXh0IHg9IjExOTYiIHk9Ijg2IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNiIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9ImVuZCI+5bC65a+45Y2V5L2NIG1tICAgIMK3ICAgIOWQjeS5ieWMhee7nOekuuaEjyAgICDCtyAgICDor7fli7/mjInlm77nvKnmlL7oo4HliIc8L3RleHQ+CjxyZWN0IHg9IjM5IiB5PSIxMTciIHdpZHRoPSI1MjAiIGhlaWdodD0iNTQ2IiByeD0iMjAiIGZpbGw9IiNmZmYiIC8+CjxyZWN0IHg9IjU3NiIgeT0iMTE3IiB3aWR0aD0iNjI1IiBoZWlnaHQ9IjU0NiIgcng9IjIwIiBmaWxsPSIjZmZmIiAvPgo8dGV4dCB4PSI2NyIgeT0iMTU5IiBjbGFzcz0iIiBmb250LXNpemU9IjIxIiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPjAxICAg5bGF5Lit5pS+572u77yM5pyd5aSp57q/56uv5Ye657q/PC90ZXh0Pgo8dGV4dCB4PSI2MDYiIHk9IjE1OSIgY2xhc3M9IiIgZm9udC1zaXplPSIyMSIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij4wMiAgIOWQiOS4iumalOadv+WQju+8jOeUteaxoOS4iuaWueS7jeacieepuumamTwvdGV4dD4KPHBhdGggZD0iTTE0OCAyMDV2MTJtMCAtNkg0MjAuMDc2bTAgLTZ2MTIiIGNsYXNzPSJkaW0iIC8+Cjx0ZXh0IHg9IjI4NC4wMzgiIHk9IjIwMiIgY2xhc3M9Im5vdGUiIGZvbnQtc2l6ZT0iMTYiIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJtaWRkbGUiPuWGheWuvSAzNC40NDwvdGV4dD4KPHBhdGggZD0iTTk3IDIyOWgxMm0tNiAwVjU5OS45MDVtLTYgMGgxMiIgY2xhc3M9ImRpbSIgLz4KPHRleHQgeD0iOTQiIHk9IjQxNC40NTI1IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNiIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSIgdHJhbnNmb3JtPSJyb3RhdGUoLTkwIDk0IDQxNC40NTI1KSI+5YaF6ZW/IDQ2Ljk1PC90ZXh0Pgo8cmVjdCB4PSIxNDAiIHk9IjIyMSIgd2lkdGg9IjI4OC4wNzYiIGhlaWdodD0iMzg2LjkwNTAwMDAwMDAwMDAzIiByeD0iMTMiIGZpbGw9IiMyODY2NWUiIC8+CjxyZWN0IHg9IjE0OCIgeT0iMjI5IiB3aWR0aD0iMjcyLjA3NiIgaGVpZ2h0PSIzNzAuOTA1MDAwMDAwMDAwMDMiIHJ4PSI3IiBmaWxsPSIjZWNmM2VlIiAvPgo8cmVjdCB4PSIxNTcuNjM4IiB5PSIyODMuOTA1IiB3aWR0aD0iMjUyLjgiIGhlaWdodD0iMzA4LjEiIHJ4PSI1IiBmaWxsPSIjY2JlOWRhIiBzdHJva2U9IiMyNDdhNjciIHN0cm9rZS13aWR0aD0iMS40IiAvPgo8cmVjdCB4PSIyMDMuNDU4MDAwMDAwMDAwMDMiIHk9IjMzMC4xMTk5OTk5OTk5OTk5NSIgd2lkdGg9IjQ3LjQwMDAwMDAwMDAwMDAwNiIgaGVpZ2h0PSIyMjEuMjAwMDAwMDAwMDAwMDIiIHJ4PSIyIiBmaWxsPSIjYTRkNWMyIiBzdHJva2U9IiM2Mjk5ODciIHN0cm9rZS13aWR0aD0iMS40IiBzdHJva2UtZGFzaGFycmF5PSI0IDQiLz4KPHJlY3QgeD0iMzE3LjIxOCIgeT0iMzMwLjExOTk5OTk5OTk5OTk1IiB3aWR0aD0iNDcuNDAwMDAwMDAwMDAwMDA2IiBoZWlnaHQ9IjIyMS4yMDAwMDAwMDAwMDAwMiIgcng9IjIiIGZpbGw9IiNhNGQ1YzIiIHN0cm9rZT0iIzYyOTk4NyIgc3Ryb2tlLXdpZHRoPSIxLjQiIHN0cm9rZS1kYXNoYXJyYXk9IjQgNCIvPgo8cGF0aCBkPSJNMjY1Ljg2OCAyODMuOTA1di0yMHEwIC05IDUgLTE4IiBjbGFzcz0iIiBmaWxsPSJub25lIiBzdHJva2U9IiM1NTg0NzYiIHN0cm9rZS13aWR0aD0iNSIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIi8+CjxwYXRoIGQ9Ik0yODEuNjY4IDI4My45MDV2LTIwcTAgLTkgNSAtMTgiIGNsYXNzPSIiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzU1ODQ3NiIgc3Ryb2tlLXdpZHRoPSI1IiBzdHJva2UtbGluZWNhcD0icm91bmQiLz4KPHBhdGggZD0iTTI5Ny40NjggMjgzLjkwNXYtMjBxMCAtOSA1IC0xOCIgY2xhc3M9IiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjNTU4NDc2IiBzdHJva2Utd2lkdGg9IjUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIvPgo8cmVjdCB4PSIyMDQuMDM4IiB5PSIzNzUuOTA1IiB3aWR0aD0iMTYwIiBoZWlnaHQ9IjExMSIgcng9IjciIGZpbGw9IiNjYmU5ZGEiIC8+Cjx0ZXh0IHg9IjI4NC4wMzgiIHk9IjQwOS45MDUiIGNsYXNzPSIiIGZvbnQtc2l6ZT0iMjMiIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJtaWRkbGUiPuaIkOWTgeWMhTwvdGV4dD4KPHRleHQgeD0iMjg0LjAzOCIgeT0iNDM5LjkwNSIgY2xhc3M9IiIgZm9udC1zaXplPSIyMSIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+MzIgw5cgMzk8L3RleHQ+Cjx0ZXh0IHg9IjI4NC4wMzgiIHk9IjQ2OC45MDUiIGNsYXNzPSJub3RlIiBmb250LXNpemU9IjE1IiBmb250LXdlaWdodD0iNDAwIiB0ZXh0LWFuY2hvcj0ibWlkZGxlIj7lkKvkv53miqTmnb/lkozljIXohpw8L3RleHQ+Cjx0ZXh0IHg9IjI4NC4wMzgiIHk9IjU3Mi45MDUiIGNsYXNzPSJub3RlIiBmb250LXNpemU9IjE0IiBmb250LXdlaWdodD0iNDAwIiB0ZXh0LWFuY2hvcj0ibWlkZGxlIj7omZrnur/kuLrkuIvmlrnlm7rlrprotLQ8L3RleHQ+Cjx0ZXh0IHg9IjI4NC4wMzgiIHk9IjY0MSIgY2xhc3M9Im5vdGUiIGZvbnQtc2l6ZT0iMTciIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJtaWRkbGUiPlVTQi1DIOerrzwvdGV4dD4KPHBhdGggZD0iTTM4NS4wNzYgMjUzTDQzNiAyNDhINDQ2IiBjbGFzcz0iZGltIiAvPgo8dXNlIGhyZWY9IiN0YWciIHg9IjM4NS4wNzYiIHk9IjI1MyIvPgo8dGV4dCB4PSI0NTMiIHk9IjI1MyIgY2xhc3M9ImFjY2VudCIgZm9udC1zaXplPSIyMCIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij42Ljk1PC90ZXh0Pgo8dGV4dCB4PSI0NTMiIHk9IjI3NCIgY2xhc3M9Im5vdGUiIGZvbnQtc2l6ZT0iMTUiIGZvbnQtd2VpZ2h0PSI0MDAiIHRleHQtYW5jaG9yPSJzdGFydCI+5Ye657q/56uvPC90ZXh0Pgo8cGF0aCBkPSJNNDE1LjA3NiAzOTJMNDM2IDM4OUg0NDYiIGNsYXNzPSJkaW0iIC8+Cjx1c2UgaHJlZj0iI3RhZyIgeD0iNDE1LjA3NiIgeT0iMzkyIi8+Cjx0ZXh0IHg9IjQ1MyIgeT0iMzk0IiBjbGFzcz0iYWNjZW50IiBmb250LXNpemU9IjIwIiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPjEuMjI8L3RleHQ+Cjx0ZXh0IHg9IjQ1MyIgeT0iNDE1IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNSIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7lt6blj7PlkITnlZk8L3RleHQ+CjxwYXRoIGQ9Ik00MDIuMDc2IDU5NS45MDVMNDM2IDU3MUg0NDYiIGNsYXNzPSJkaW0iIC8+Cjx1c2UgaHJlZj0iI3RhZyIgeD0iNDAyLjA3NiIgeT0iNTk1LjkwNSIvPgo8dGV4dCB4PSI0NTMiIHk9IjU3NiIgY2xhc3M9ImFjY2VudCIgZm9udC1zaXplPSIyMCIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij4xLjAwPC90ZXh0Pgo8dGV4dCB4PSI0NTMiIHk9IjU5NyIgY2xhc3M9Im5vdGUiIGZvbnQtc2l6ZT0iMTUiIGZvbnQtd2VpZ2h0PSI0MDAiIHRleHQtYW5jaG9yPSJzdGFydCI+5o6l5Y+j56uvPC90ZXh0Pgo8cmVjdCB4PSI2NjUiIHk9IjI2NSIgd2lkdGg9IjQxNi42MTYiIGhlaWdodD0iMTcxLjMyMDAwMDAwMDAwMDAyIiByeD0iNiIgZmlsbD0iIzI4NjY1ZSIgLz4KPHJlY3QgeD0iNjc3IiB5PSIyNjQiIHdpZHRoPSIzOTIuNjE2IiBoZWlnaHQ9IjE1OC4zMjAwMDAwMDAwMDAwMiIgcng9IjAiIGZpbGw9IiNmY2ZjZjciIC8+CjxyZWN0IHg9IjY2NSIgeT0iMjUzIiB3aWR0aD0iNDE2LjYxNiIgaGVpZ2h0PSIxMiIgcng9IjMiIGZpbGw9IiM3MDdmODAiIC8+Cjx0ZXh0IHg9Ijg3My4zMDgiIHk9IjIzNyIgY2xhc3M9Im5vdGUiIGZvbnQtc2l6ZT0iMTciIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJtaWRkbGUiPjA1IOWHuuWjsOmalOadvzwvdGV4dD4KPHBhdGggZD0iTTYzNCAyNjVoMTJtLTYgMFY0MjIuMzIwMDAwMDAwMDAwMDVtLTYgMGgxMiIgY2xhc3M9ImRpbSIgLz4KPHRleHQgeD0iNjMxIiB5PSIzNDMuNjYiIGNsYXNzPSJub3RlIiBmb250LXNpemU9IjE2IiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ibWlkZGxlIiB0cmFuc2Zvcm09InJvdGF0ZSgtOTAgNjMxIDM0My42NikiPuWHgOmrmCAxMy44MDwvdGV4dD4KPHJlY3QgeD0iNzU3LjAyOCIgeT0iNDE3LjUzMjAwMDAwMDAwMDA0IiB3aWR0aD0iNjguNCIgaGVpZ2h0PSI0Ljc4OCIgcng9IjAiIGZpbGw9IiMzMDgwNmMiIC8+CjxyZWN0IHg9IjkyMS4xODgiIHk9IjQxNy41MzIwMDAwMDAwMDAwNCIgd2lkdGg9IjY4LjQiIGhlaWdodD0iNC43ODgiIHJ4PSIwIiBmaWxsPSIjMzA4MDZjIiAvPgo8cmVjdCB4PSI2OTAuOTA4IiB5PSIyNzkuNTkyMDAwMDAwMDAwMDQiIHdpZHRoPSIzNjQuOCIgaGVpZ2h0PSIxMi41NDAwMDAwMDAwMDAwMDEiIHJ4PSIwIiBmaWxsPSJ1cmwoI2gpIiBzdHJva2U9IiNkODljNTEiIHN0cm9rZS13aWR0aD0iMS40IiAvPgo8cmVjdCB4PSI2OTAuOTA4IiB5PSIyOTIuMTMyMDAwMDAwMDAwMDYiIHdpZHRoPSIzNjQuOCIgaGVpZ2h0PSIxMjUuNCIgcng9IjMiIGZpbGw9IiNjYmU5ZGEiIHN0cm9rZT0iIzI0N2E2NyIgc3Ryb2tlLXdpZHRoPSIxLjQiIC8+Cjx0ZXh0IHg9Ijg3My4zMDgiIHk9IjM0Ny4xMzIwMDAwMDAwMDAwNiIgY2xhc3M9IiIgZm9udC1zaXplPSIxOSIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+5paw5Lu25ruh55S15Y6a5bqmIOKJpCAxMS4wMDwvdGV4dD4KPHRleHQgeD0iODczLjMwOCIgeT0iMzc5LjEzMjAwMDAwMDAwMDA2IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNiIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+5ZCr5Zu65a6a6LS05YWxIDExLjQyPC90ZXh0Pgo8cGF0aCBkPSJNMTAzMS43MDggMjc5LjU5MjAwMDAwMDAwMDA0SDEwOTRWMjEyaDEyTTk5OS43MDgwMDAwMDAwMDAxIDI5Mi4xMzIwMDAwMDAwMDAwNkgxMDg5VjMyOWgyNiIgY2xhc3M9ImRpbSIgLz4KPHVzZSBocmVmPSIjdGFnIiB4PSIxMDMxLjcwOCIgeT0iMjc5LjU5MjAwMDAwMDAwMDA0Ii8+Cjx1c2UgaHJlZj0iI3RhZyIgeD0iOTk5LjcwODAwMDAwMDAwMDEiIHk9IjI5Mi4xMzIwMDAwMDAwMDAwNiIvPgo8dGV4dCB4PSIxMTEwIiB5PSIyMTciIGNsYXNzPSJvcmFuZ2UiIGZvbnQtc2l6ZT0iMjAiIGZvbnQtd2VpZ2h0PSI3MDAiIHRleHQtYW5jaG9yPSJzdGFydCI+MS4yODwvdGV4dD4KPHRleHQgeD0iMTExMCIgeT0iMjM4IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNSIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7lr7/lkb3kvZnph488L3RleHQ+Cjx0ZXh0IHg9IjExMTAiIHk9IjMzNSIgY2xhc3M9ImFjY2VudCIgZm9udC1zaXplPSIyMCIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij4yLjM4PC90ZXh0Pgo8dGV4dCB4PSIxMTEwIiB5PSIzNTYiIGNsYXNzPSJub3RlIiBmb250LXNpemU9IjE1IiBmb250LXdlaWdodD0iNDAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPuaWsOS7tuS9memHjzwvdGV4dD4KPHRleHQgeD0iODczLjMwOCIgeT0iNDYyIiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNiIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+MDYg5omY5bqV77yM6LS05Lik5p2hIDYgw5cgMjggw5cgMC40MiDnu53nvJjotLQ8L3RleHQ+CjxyZWN0IHg9IjYwNCIgeT0iNDkxIiB3aWR0aD0iNTY3IiBoZWlnaHQ9IjY4IiByeD0iMTEiIGZpbGw9IiNmOGYzZTkiIC8+CjxyZWN0IHg9IjYyMyIgeT0iNTEwIiB3aWR0aD0iMjciIGhlaWdodD0iMjAiIHJ4PSIyIiBmaWxsPSJ1cmwoI2gpIiBzdHJva2U9IiNkODljNTEiIHN0cm9rZS13aWR0aD0iMS40IiAvPgo8dGV4dCB4PSI2NjUiIHk9IjUxOSIgY2xhc3M9Im9yYW5nZSIgZm9udC1zaXplPSIxNyIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7mlpznurnooajnpLrmnLrmorDmoKHmoLjlop7liqDnmoQgMS4xMCDljprluqY8L3RleHQ+Cjx0ZXh0IHg9IjY2NSIgeT0iNTQ0IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNiIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij4xMi4xMCDmmK/orqLotKfkuIrpmZDvvIzlvILluLjpvJPog4Dpobvnq4vljbPlgZznlKjjgII8L3RleHQ+Cjx0ZXh0IHg9IjYwNyIgeT0iNTk1IiBjbGFzcz0iYWNjZW50IiBmb250LXNpemU9IjIzIiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPjEzLjgwIOKIkiAxMi4xMCDiiJIgMC40MiA9IDEuMjg8L3RleHQ+Cjx0ZXh0IHg9IjYwNyIgeT0iNjMyIiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxNyIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7ku6Xor5XljbDlsLrlr7jlkozkvpvmlrnnoa7orqTnmoTmiJDlk4HljIXlrp7mtYvlgLzkuLrlh4bjgII8L3RleHQ+CjxyZWN0IHg9IjM5IiB5PSI2NzkiIHdpZHRoPSIxMTYyIiBoZWlnaHQ9IjE1MyIgcng9IjIwIiBmaWxsPSIjMTYzZjM4IiAvPgo8dGV4dCB4PSI2NiIgeT0iNzIwIiBjbGFzcz0iaW5rIiBmb250LXNpemU9IjIyIiBmb250LXdlaWdodD0iNzAwIiB0ZXh0LWFuY2hvcj0ic3RhcnQiPjAzICAg5YWI55SoIDA5IOivleijheinhOajgOafpTwvdGV4dD4KPHRleHQgeD0iNjYiIHk9Ijc1NyIgY2xhc3M9ImluayIgZm9udC1zaXplPSIxOCIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7kuKTmnaHlh7jnrYvmnJ3kuIvvvIzkuInpgZPliLvmp73mjIflkJHlpKnnur/nq6/jgILlt6blj7PlsYXkuK3vvIxVU0ItQyDnq6/nlZkgMSBtbeOAgjwvdGV4dD4KPHRleHQgeD0iNjYiIHk9Ijc5MyIgY2xhc3M9ImluayIgZm9udC1zaXplPSIxNyIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9InN0YXJ0Ij7ph4/op4Tlt7LlkKvlm7rlrprotLTpq5jluqbvvIzkuI3lho3liqDlnqvjgILpmpTmnb/oh6rnhLblkIjmi6LlkI7lj5blh7rph4/op4TvvIzlho3mjInoo4XphY3liqjnlLvmk43kvZzjgII8L3RleHQ+CjxyZWN0IHg9IjkyOSIgeT0iNzEwIiB3aWR0aD0iMjQyIiBoZWlnaHQ9IjkwIiByeD0iMTIiIGZpbGw9IiMyNDU5NGUiIC8+Cjx0ZXh0IHg9IjEwNTAiIHk9Ijc0NCIgY2xhc3M9ImluayIgZm9udC1zaXplPSIyMCIgZm9udC13ZWlnaHQ9IjcwMCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+6YeP6KeE5oC75Y6aIDEyLjUyPC90ZXh0Pgo8dGV4dCB4PSIxMDUwIiB5PSI3NzgiIGNsYXNzPSJpbmsiIGZvbnQtc2l6ZT0iMTciIGZvbnQtd2VpZ2h0PSI0MDAiIHRleHQtYW5jaG9yPSJtaWRkbGUiPuemgeatouaMpOWOi+i9r+WMheivleWQiOebljwvdGV4dD4KPHRleHQgeD0iMTE5OSIgeT0iODU2IiBjbGFzcz0ibm90ZSIgZm9udC1zaXplPSIxMyIgZm9udC13ZWlnaHQ9IjQwMCIgdGV4dC1hbmNob3I9ImVuZCI+TTEgICAvICAg55S15rGg5qy+ICAgICDCtyAgICAg5bC65a+45qCh5qC456S65oSP77yM5pyq5qih5ouf57q/5p2f5by55Yqb5oiW5omT5Y2w5pS257ypPC90ZXh0Pgo8L3N2Zz4="></a></details><p>厚度取供应商的验证值，勿夹压电芯测量。尺寸变化还要复核固定贴、线长、弯曲和装配路径。先做无电试装，再审查充电条件、温感和极性。</p>'
}
function initFit(){
 const fields=measure.map((_,i)=>$('mm'+i))
 function calc(){
  inputs=fields.map(n=>n.value)
  let [w,l,h,a]=fields.map(n=>n.valueAsNumber)
  const out=$('readfit')
  out.dataset.stop='yes'
  if(fields.some(n=>!n.value||!n.validity.valid)||a<h){out.textContent='请填写四个正数，最多两位小数。寿命末上限不能小于满电厚度。';return}
  let v=[(34.44-w)/2,45.95-l,13.38-h,13.38-a],key=['左、右各','天线端','满电上方','寿命末上方']
  const fail=w>32||l>39||h>11||a>12.10
  const data=fail?'超出设计上限，停止装配。':'尺寸在设计上限内，仍需供方签认与试装。'
  out.dataset.stop=fail?'yes':'no'
  out.innerHTML='<strong>'+data+'</strong><div class="clearance">'+v.map((x,i)=>'<span>'+key[i]+'<b>'+(x<0?'−':'')+(Math.abs(x)+1e-9).toFixed(2)+' mm</b></span>').join('')+'</div>'
 }
 function set(a){fields.forEach((n,i)=>{n.value=a[i];n.oninput=calc});calc()}
 set(inputs);$('refit').onclick=()=>set(defaults)
}
function follow(){
 const [v,k]=location.hash.slice(1).split('/')
 if(v==='fit'){updateVariant('battery');jump(seq.findIndex(s=>s.k==='gauge'));dialog('fit');return}
 if(!['battery','thin'].includes(v))return
 if($('sheet').open)$('sheet').close()
 updateVariant(v)
 if(['whole','pcb','explode','steps'].includes(k))openMode(k)
 else if(seq.some(s=>s.k===k))jump(seq.findIndex(s=>s.k===k))
}


function refresh(){
 const cur=seq[index]
 const label=mode==='steps'?(two(index+1)+' / '+two(seq.length)+'　装配步骤'):mode==='pcb'?'主板与接口':mode==='explode'?'结构分解':'装配导览'
 $('section').textContent=label
 all('[data-v]').forEach(b=>b.setAttribute('aria-pressed',String(large===(b.dataset.v==='battery'))))
 all('[data-m]').forEach(b=>b.setAttribute('aria-pressed',String(mode===b.dataset.m)))
 let html='',button=''
 if(mode==='whole'){
  html=mast('LITTLEPAW  /  M13',large?'续航版语音盒':'USB 轻薄版',large?'电池独立放在下层，隔板三侧出声。从双麦密封到最后合盖，逐步查看装配方法。':'保留双麦和带腔扬声器，使用 USB-C 供电。可配侧立底托，给背面格栅留出空间。')
  html+=specs([['整机尺寸',large?'38.6 × 49.5 × 39.55 mm':'29.65 × 41 × 21.75 mm',large?'包含侧键':'含键帽，不含底托'],['主板','23.4 × 30 mm · 四层'],['扬声器','8 Ω / 1 W · 独立音腔'],['电源',large?'103035 · 1000 mAh':'USB-C · 5 V',large?'指定保护板、热敏电阻和插头':'无需安装电池'],['装配步骤',seq.length+' 步 · '+clock(total)]])
  html+=check(['开始前先看','先验收并分板。装配全程断开 USB-C。'+(large?'接电池前先核对极性。':'轻薄版不接 J1。')])
  button=large?single('gauge','查看电池仓余量与试装'):single('explode','查看零件分层')
 }else if(mode==='explode'){
  html=mast('EXPLODED VIEW','盒内结构',large?'从面盖往后，双麦、主板、音腔、隔板和电池托分层装配。':'两片壳包住主板和独立音腔。两枚键帽装在面盖内侧，喇叭向后发声。')
  html+=specs([['面盖','01 面盖，03 键帽 × 2'],['收音','顶进音麦克风 × 2','两块独立泡棉垫'],['音频','主板，带腔喇叭，密封胶框'],['后壳',large?'04 托架，05 隔板，06 电池托':'02 后壳，07 底托可选']])
  html+=check(['看清层次','分解视图刻意拉开了部件间距，线束随零件分组显示。真正的插线顺序见装配动画。'])
  button=single('steps','从第一步开始')
 }else if(mode==='pcb'){
  html=mast('PCBA  /  M13','认清两种插座','先看主板背面。H3 只接喇叭，J1 只接符合规格的单节成品电池。两个插头间距不同。')
  html+='<b>H3 · 1.25 mm / 2P</b>'+pins([['1  黑  SPK−','#25282b'],['2  红  SPK+','#ca422b']])
  html+='<b>J1 · PH 2.0 mm / 3P</b>'+pins([['1  红  +','#ca422b'],['2  黄  NTC','#dba22f'],['3  黑  −','#25282b']])
  html+=check(['以针脚编号和实测为准','相同插头可能线序相反。接入前按板端和插壳编号逐脚确认。喇叭两线都不能接地。'+(!large?'本版 J1 留空。':'' )],true)
  button=single('h3','跳到 H3 插接演示')
 }else{
  html=mast('STEP  '+two(index+1)+'   /   '+two(seq.length),cur.title,cur.lead)
  if(cur.pins)html+=pins(cur.pins)
  html+='<ol class="actions">'+cur.a.map(a=>'<li><div>'+a+'</div></li>').join('')+'</ol>'+check(cur.check,cur.warn)
  button=index===seq.length-1?single('whole','回到整机'):single('next','<small>下一步　</small>'+seq[index+1].title)
 }
 if(large&&mode==='steps'&&['gauge','batt','j1','shut'].includes(cur.k))html+='<button type="button" id="fitopen">算一算电池余量 '+ic('arrow')+'</button>'
 if(large&&mode==='whole')button='<button type="button" id="fitopen">计算电池余量</button>'+single('gauge','演示试装')
 $('details').innerHTML=html;document.querySelector('aside').scrollTop=0;$('asidefoot').innerHTML=button
 $('liveStep').hidden=mode!=='steps';$('hint').hidden=mode==='steps'
 if(limited){$('hint').hidden=mode==='steps';$('hint').textContent='静态兼容模式'}
 if(mode==='steps')$('liveStep').textContent=two(index+1)+' · '+cur.title
 document.documentElement.dataset.mode=mode
 document.documentElement.dataset.variant=large?'battery':'thin'
 document.documentElement.dataset.index=index
}
function syncTime(){
 const p=mode==='steps'?time/total:0
 $('scrub').value=Math.round(p*1000)
 $('scrub').style.setProperty('--seek',(p*100).toFixed(3)+'%')
 $('partidx').textContent=two(mode==='steps'?index+1:0)
 $('stepcount').textContent=two(seq.length)
 $('clock').textContent=clock(mode==='steps'?time:0)+' / '+clock(total)
 $('prev').disabled=mode==='steps'&&index===0&&time<.001
 $('next').disabled=mode==='steps'&&index===seq.length-1
 const e=$('play'),label=playing?'暂停':mode!=='steps'||time===0?'播放装配':time>=total-.001?'重新播放':'继续播放'
 if(e.dataset.play!==label){e.innerHTML=ic(playing?'pause':'play')+'<span>'+label+'</span>';e.dataset.play=label;e.setAttribute('aria-label',label)}
 document.documentElement.dataset.playing=playing?'1':'0'
}
function paint(force=false){
 if(mode==='steps'){
  let i=seq.findIndex(s=>time<s.last)
  if(i===-1)i=seq.length-1
  if(i!==index){index=i;force=true}
 }
 const state=mode==='steps'?seq[index].k:mode
 if(force||state!==lastMode){refresh();studio.reset();lastMode=state}
 const t=mode==='steps'?Math.max(0,Math.min(1,(time-seq[index].first)/seq[index].sec)):1
 studio.draw(state,large,t);syncTime()
}
function updateVariant(v){
 stop();large=v==='battery'
 seq=itinerary(large);total=seq.at(-1).last
 mode=mode==='steps'?'whole':mode
 index=0;time=0
 paint(true)
}
function stop(){
 if(frame)cancelAnimationFrame(frame)
 frame=0;playing=false
 if(seq.length)syncTime()
}
function loop(now){
 if(!playing)return
 if(last&&now-last<30){frame=requestAnimationFrame(loop);return}
 if(last)time=Math.min(total,time+Math.min(.35,(now-last)/1000)*rate)
 last=now
 if(hold&&index<seq.length-1&&time>=seq[index].last-.000001){time=seq[index].last-.000001;playing=false;frame=0}
 if(time>=total){playing=false;time=total}
 paint()
 if(playing)frame=requestAnimationFrame(loop)
}
function play(){
 if(playing){stop();return}
 if(mode!=='steps'||time>=total-.001){mode='steps';time=0;index=0;paint(true)}
 if(index<seq.length-1&&time>=seq[index].last-.0000015){time=seq[index].last;paint(true)}
 last=0;playing=true;syncTime()
 frame=requestAnimationFrame(loop)
}
function jump(i,auto=false,progress=0){
 stop();mode='steps';index=Math.min(seq.length-1,Math.max(0,i))
 time=seq[index].first+progress*seq[index].sec
 paint(true)
 if(auto)play()
}
function openMode(m){
 if(m==='steps'){jump(mode==='steps'?index:0);return}
 stop();time=0;mode=m;index=0;paint(true)
}
function dialog(kind){
 stop()
 let title,text
 if(kind==='fit'){title='电池余量 · 续航版';text=sheetSize()}else if(kind==='directory'){
  title=large?'续航版 · 装配步骤':'轻薄版 · 装配步骤'
  text=seq.map((s,i)=>'<button class="rowbtn" data-step="'+i+'" aria-current="'+(mode==='steps'&&i===index)+'"><span>'+two(i+1)+'</span>'+s.title+'<small>'+clock(s.first)+'</small></button>').join('')
 }else if(kind==='parts'){
  title=large?'续航版 · 零件清单':'轻薄版 · 零件清单'
  text=specs(partsList(large))+check(['按目录选件','STL 用毫米和原比例打印。两枚键帽来自同一个 03 文件。'+(large?'08 推具和 09 量规均为辅助件，装机时取出。':'07 可不打印。')])
 }else{
  title='模型与安全说明'
  text='<h3>操作手册</h3><p>拖动模型可旋转，滚轮或双指可缩放。按住 Shift 拖动或双指平移，双击复位。眼睛按钮可把外壳切换为半透明。在任何步骤拖动模型会暂停播放，方便看清细节。</p>'+
  '<p>开启“每步停”可在动作结束后定格。按“继续播放”或空格进入下一步。续航版的整机页可按供方给出的成品尺寸计算电池仓间隙。输入只在当前页面保留。</p><h3>数据来源</h3><p>模型内嵌了本版 KiCad 主板、131 个贴装件和装配坐标下的实际外壳模型。喇叭振膜、电池及若干器件本体为安装包络示意。颜色仅供辨识。线束插接和翻盖路径按标称尺寸插值，未模拟胶层挤压、卡扣弹性或插拔力。</p>'+
  '<h3>安全边界</h3><p>本手册面向装配，不代表工厂审单或首件上电通过。先读随包验收文档。只用符合规格的带保护成品电池，严禁裸电芯或反接。不得挤压软包、拉扯导线或遮蔽麦克风。设备异常请停止供电。</p>'+
  '<h3>离线使用</h3><p>整页无需联网。WebGL 2 可用时支持三维交互。兼容模式提供静态步骤图。浏览器关闭后不会保存操作记录。</p><details><summary>开源组件许可</summary><pre id="notices" style="font-size:11px;white-space:pre-wrap;overflow-wrap:anywhere"></pre></details>'
 }
 $('sheettitle').textContent=title;$('sheetcontent').innerHTML=text
 if($('notices'))$('notices').textContent=meta.notices
 $('sheet').classList.toggle('fitting',kind==='fit');if(kind==='fit')initFit()
 $('sheet').showModal();$('sheet').scrollTop=0
}
function expand(){
 const big=document.body.classList.toggle('big')
 const e=$('expand')
 e.title=big?'退出放大':'放大三维视图';e.setAttribute('aria-label',e.title);e.innerHTML=ic(big?'exit':'expand')
 requestAnimationFrame(()=>{studio.resize();paint()})
}
function bind(){
 all('[data-v]').forEach(b=>b.onclick=()=>updateVariant(b.dataset.v))
 all('[data-m]').forEach(b=>b.onclick=()=>openMode(b.dataset.m))
 all('[data-c]').forEach(b=>b.onclick=()=>{stop();studio.setCam(b.dataset.c)})
 $('tags').onclick=()=>{studio.showTags=!studio.showTags;$('tags').setAttribute('aria-pressed',String(studio.showTags));studio.redraw()}
 $('xray').onclick=()=>{studio.transparent=!(studio.transparent??studio.pose?.xray);studio.redraw()}
 $('expand').onclick=expand
 $('home').onclick=()=>{stop();studio.reset();studio.redraw()}
 $('in').onclick=()=>{stop();studio.scale(1.24)}
 $('out').onclick=()=>{stop();studio.scale(1/1.24)}
 $('prev').onclick=()=>jump(mode!=='steps'?0:index-1)
 $('next').onclick=()=>jump(mode!=='steps'?0:index+1)
 $('restart').onclick=()=>jump(0,true)
 $('play').onclick=play
 $('hold').onclick=()=>{hold=!hold;$('hold').setAttribute('aria-pressed',String(hold))}
 $('details').onclick=e=>{if(e.target.closest('#fitopen'))dialog('fit')}
 $('scrub').oninput=e=>{const v=+e.target.value;stop();mode='steps';time=v/1000*total;paint()}
 $('speed').onclick=()=>{
  const rates=[.5,.75,1,1.5,2]
  rate=rates[(rates.indexOf(rate)+1)%rates.length]
  $('speed').textContent=rate+'×'
 }
 ;['parts','about','directory'].forEach(k=>$(k).onclick=()=>dialog(k))
 $('sheet').addEventListener('click',e=>{
  if(e.target===$('sheet')){
   const r=e.target.getBoundingClientRect()
   if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('sheet').close()
  }
  const entry=e.target.closest('[data-step]')
  if(entry){$('sheet').close();jump(+entry.dataset.step)}
 })
 $('close').onclick=()=>$('sheet').close()
 $('asidefoot').onclick=e=>{
  if(e.target.closest('#fitopen')){dialog('fit');return}
  const target=e.target.closest('[data-to]')?.dataset.to
  if(target==='next')jump(index+1)
  else if(target==='h3'||target==='gauge')jump(seq.findIndex(q=>q.k===target))
  else if(target)openMode(target)
  if(window.innerWidth<=960)document.getElementById('viewer').scrollIntoView({block:'start',behavior:'smooth'})
 }
 document.addEventListener('keydown',e=>{
  if($('sheet').open||e.ctrlKey||e.metaKey||e.altKey)return
  if(e.code==='Escape'&&document.body.classList.contains('big')){expand();return}
  if(e.target.tagName==='INPUT'&&e.code!=='Space')return
  if(e.code==='Space'&&e.target.id==='hold')return
  if(e.code==='Space'){e.preventDefault();play()}
  if(e.code==='ArrowRight'){e.preventDefault();$('next').click()}
  if(e.code==='ArrowLeft'){e.preventDefault();$('prev').click()}
  if(e.code==='KeyR')$('home').click()
 })
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
 window.addEventListener('resize',()=>{studio.resize();paint()})
 const obs=new ResizeObserver(()=>{if(studio&&seq.length)studio.resize()})
 obs.observe($('viewport'))
}
class Compatible{
 constructor(){
  const payload=$('images').textContent.trim()
  if(!payload||payload==='-')throw Error('No previews')
  this.images=structured('images')
  $('fallback').hidden=false
  for(const id of ['gl','tags','wires','annotations','orient','in','out','home','xray'])$(id).hidden=true
  document.querySelector('.vertical').hidden=true
  all('[data-c]').forEach(e=>e.hidden=!['front','rear'].includes(e.dataset.c))
  this.view='rear';this.key=null;limited=true
 }
 draw(k,b,t){
  const name=(b?'B':'T')+k
  const src=this.images[name]
  this.args=[k,b,t]
  $('gl').dataset.step=k
  $('orient').hidden=k!=='pcb'
  all('[data-c]').forEach(e=>e.setAttribute('aria-pressed',String(e.dataset.c===this.view)))
  const idx=k==='pcb'?(this.view==='front'?1:0):Math.min(src.length-1,Math.floor(t*src.length)),key=name+':'+idx
  if(key===this.key)return
  this.key=key
  const i=$('fallback').firstElementChild;i.src='data:image/webp;base64,'+src[idx]
  $('fallback').dataset.key=key
 }
 setCam(c){this.view=c;this.draw(...this.args)}
 resize(){}reset(){this.view='rear'}redraw(){}
}
function launch(){
 puticons()
 meta=structured('data')
 try{studio=new Studio(meta,stop)}
 catch(e){if(e.message!=='WebGL2 unavailable')console.warn(e);studio=new Compatible()}
 bind()
 studio.resize()
 updateVariant('battery')
 window.addEventListener('hashchange',follow);follow()
 $('load').hidden=true
 document.documentElement.dataset.ready=limited?'compat':'3d'
 $('gl').addEventListener('webglcontextlost',e=>{
  e.preventDefault();if(limited)return;stop()
  try{studio=new Compatible();paint(true);document.documentElement.dataset.ready='compat'}catch(e){$('load').textContent='三维渲染已中断，请重新打开文件。';$('load').hidden=false}
 })
}
try{launch()}catch(e){$('load').textContent='无法初始化装配视图，请使用支持 WebGL 2 的浏览器打开完整文件。';console.error(e);document.documentElement.dataset.ready='error'}
