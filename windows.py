from pathlib import Path
import json
def edit(p,a,b):
 t=p.read_text()
 assert t.count(a)==1,(p,a)
 p.write_text(t.replace(a,b))
p=Path('out/link.cjs')
edit(p,"async function route(c,save){",r"""
let retryTimer, recovering=false
function scopedProxy(c,player) {
 const kind={http:'PROXY',https:'HTTPS',socks5:'SOCKS5'}[c.type]
 const server=kind+' '+(net.isIPv6(c.host)?'['+c.host+']':c.host)+':'+Number(c.port)
 const code='function FindProxyForURL(url,h){var p='+JSON.stringify(['music.youtube.com','www.youtube.com','youtube.com','youtubei.googleapis.com','youtube.googleapis.com'])+';return url.indexOf("https:")===0 && (dnsDomainIs(h,".googlevideo.com") || ('+Boolean(player)+' && p.indexOf(h)>=0)) ? '+JSON.stringify(server)+' : "DIRECT";}'
 return {mode:'pac_script',pacScript:'data:application/x-ns-proxy-autoconfig;base64,'+Buffer.from(code).toString('base64')}
}
async function retryPlayer(){
 const cfg=active
 if(busy||!cfg?.selective||cfg.mode!=='manual')return {}
 busy=true
 try{
  await s.setProxy(scopedProxy(cfg,true))
  clearTimeout(retryTimer)
  recovering=true
  retryTimer=setTimeout(async function restore(){
   if(active!==cfg)return
   if(busy){retryTimer=setTimeout(restore,500);return}
   busy=true
   try{
    await s.setProxy(scopedProxy(cfg,false))
    retryTimer=setTimeout(async function finish(){
     if(active!==cfg)return
     if(busy){retryTimer=setTimeout(finish,500);return}
     busy=true
     try{await s.setProxy({mode:'direct'});recovering=false}
     catch{warning='자동 연결 해제 실패 · 설정을 다시 적용하세요.'}
     finally{busy=false}
    },21600000)
   }catch{warning='자동 연결 복원 실패 · 설정을 다시 적용하세요.'}
   finally{busy=false}
  },15000)
  return {retry:true}
 }catch{return {error:'프록시 연결 실패'}}
 finally{busy=false}
}
async function route(c,save){""")
edit(p,'await s.setProxy(opt)',"""await s.setProxy(c.mode==='manual'&&c.selective?{mode:'direct'}:opt)
 clearTimeout(retryTimer);recovering=false""")
edit(p,"['read','save','pick','test'", "['retryPlayer','read','save','pick','test'")
edit(p,"if(cmd==='read')return state()", "if(cmd==='retryPlayer')return retryPlayer()\n if(cmd==='read')return state()")
edit(p,"c.pass=v.pass||","c.selective=v.selective===true&&c.mode==='manual'\n c.pass=v.pass||")
p=Path('renderer/assets/NetworkPage.js')
edit(p,'h("label",{className:ui.controlRow},"유형",','''h("label",{className:ui.controlRow},line("지역 제한 시 자동 재시도","평소 직접 연결 · 감지 시 YouTube 호스트 15초, 미디어 최대 6시간 중계 · 신뢰하는 서버만 사용하세요."),h("input",{type:"checkbox",className:ui.switch,disabled:locked,checked:!!draft.selective,onChange:e=>change({selective:e.target.checked})})),
    h("label",{className:ui.controlRow},"유형",''')
p=Path('renderer/assets/index-DGJuLob5.js')
assert p.exists()
p.write_text(r"""
;(()=>{
 const send=window.fetch.bind(window)
 window.fetch=async(input,init)=>{
  let u
  try{u=new URL(input instanceof Request?input.url:input,location.href)}catch{return send(input,init)}
  if(u.protocol!=='https:'||!['music.youtube.com','www.youtube.com','youtube.com','youtubei.googleapis.com','youtube.googleapis.com'].includes(u.hostname)||u.pathname!=='/youtubei/v1/player')return send(input,init)
  const req=new Request(input,init)
  if(req.method!=='POST')return send(req)
  const copy=req.clone(),r=await send(req)
  if(![200,403,451].includes(r.status)||req.signal.aborted)return r
  try{
   if(r.status!==451){
    const status=(await r.clone().json()).playabilityStatus
    if(!status||status.status!=='UNPLAYABLE'||!/not available in your (country|region)|unavailable in your country|해당 국가에서|거주 국가에서|이 지역에서는|현재 국가에서/i.test(JSON.stringify(status)))return r
   }
   if((await window.bitNetwork.run('retryPlayer'))?.retry&&!req.signal.aborted)return await send(copy)
  }catch(e){if(req.signal.aborted)throw e}
  return r
 }
})();
"""+p.read_text())
p=Path('package.json')
data=json.loads(p.read_text())
data['version']='1.11.0.7'
p.write_text(json.dumps(data,ensure_ascii=False))

