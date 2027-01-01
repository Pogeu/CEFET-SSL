const fs=require('fs'),z=require('zlib'),{Packet}=require('./ponte')
const data=z.gunzipSync(fs.readFileSync(process.argv[2]),{finishFlush:z.constants.Z_SYNC_FLUSH})
if(data.toString('ascii',0,12)!=='SSL_LOG_FILE')throw Error('Formato inválido')
const inicio=data.readBigInt64BE(16), robos=new Map(), quadros=[]
const exportarBolas=process.argv[3]==='--bolas-jsonl'
let anterior=-1
for(let i=16;i+16<=data.length;){
 const t=Number(data.readBigInt64BE(i)-inicio)/1e9
 const tipo=data.readInt32BE(i+8),n=data.readUInt32BE(i+12)
 i+=16+n
 if(i>data.length||tipo!==2)continue
 const d=Packet.decode(data.subarray(i-n,i)).detection
 if(!d)continue
 const xy=o=>[Math.round(o.x)/1000,Math.round(o.y)/1000]
 for(const [cor,time] of [d.robotsBlue,d.robotsYellow].entries())
   for(const o of time)if(Object.hasOwn(o,'robotId'))robos.set(cor+'-'+o.robotId,[t,cor,o.robotId,...xy(o)])
 if(!d.balls.length||t-anterior<.045)continue
 anterior=t
 if(exportarBolas){
  const bolas=d.balls.map(b=>({x:Math.round(b.x),y:Math.round(b.y),confianca:b.confidence}))
  console.log(JSON.stringify({ms:Math.round(t*1000),camera:d.cameraId,bolas}))
  continue
 }
 quadros.push([+t.toFixed(3),xy(d.balls[0]),[...robos.values()].filter(o=>t-o[0]<.15).map(o=>o.slice(1))])
}
if(process.argv.length===3){
 for(const [t,b] of quadros.filter((q,i)=>i%16===0))console.log(t,...b)
}else if(!exportarBolas){
 const clips=process.argv.slice(3).map(a=>quadros.filter(q=>q[0]>=+a&&q[0]<=+a+6))
 fs.writeFileSync('lances.js','const clips='+JSON.stringify(clips)+';if(typeof module!=="undefined")module.exports=clips')
}
