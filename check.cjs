const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict")
const read=p=>fs.readFileSync(process.argv[2]+'/'+p,'utf8')
const main=read('out/link.cjs')
const make=vm.runInNewContext('('+main.slice(main.indexOf('function scopedProxy'),main.indexOf('async function retryPlayer'))+')',{net:require('net'),Buffer})
for(const player of [true,false]){
 const rule=make({type:'socks5',host:'proxy.example',port:1080},player)
 const pac=Buffer.from(rule.pacScript.split(',')[1],'base64').toString()
 const select=vm.runInNewContext(pac+';FindProxyForURL',{dnsDomainIs:(h,t)=>h.endsWith(t)})
 for(const h of ['music.youtube.com','rr1.googlevideo.com','googlevideo.com.example','accounts.google.com','youtube.com.example','example.org']){
  assert.equal(select('https://'+h,h),h==='rr1.googlevideo.com'||(player&&h==='music.youtube.com')?'SOCKS5 proxy.example:1080':'DIRECT')
 }
}
const wrapper=read('renderer/assets/index-DGJuLob5.js').split('})();')[0]+'})();'
async function check(host,status,reason,code,enabled,count){
 let calls=0
 const window={fetch:async (req,init)=>{calls++;assert.equal(await new Request(req,init).text(),'{}');return Response.json({playabilityStatus:{status,reason}},{status:code})},bitNetwork:{run:async()=>({retry:enabled})}}
 vm.runInNewContext(wrapper,{window,Request,URL,location:{href:'https://music.youtube.com/'}})
 await window.fetch('https://'+host+'/youtubei/v1/player',{method:'POST',body:'{}'})
 assert.equal(calls,count)
}
;(async()=>{
 const h='music.youtube.com',r='Not available in your country'
 await check(h,'UNPLAYABLE',r,200,true,2)
 await check(h,'UNPLAYABLE','거주 국가에서 사용할 수 없습니다',403,true,2)
 await check(h,'LOGIN_REQUIRED',r,200,true,1)
 await check(h,'UNPLAYABLE',r,200,false,1)
 await check(h,'UNPLAYABLE','',451,true,2)
 await check(h,'UNPLAYABLE',r,429,true,1)
 await check(h+'.example','UNPLAYABLE',r,200,true,1)
 console.log('12 PAC + 7 fetch checks passed')
})().catch(e=>{console.error(e);process.exitCode=1})

