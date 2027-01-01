const {decidir:decidirPreditivo}=require('./src/estrategia-preditiva')
const criarControleBola=require('./src/controle-bola')
const defenderPreditivo=require('./src/goleiro-preditivo')
const interceptar=require('./src/prever')
const udp=require('node:dgram'), pb=require('protobufjs')
const root=pb.loadSync([__dirname+'/protocolos/control.proto',__dirname+'/protocolos/detection.proto'])
pb.parse('syntax="proto2"; message Packet {optional SSL_DetectionFrame detection=1;}',root)
const Packet=root.lookupType('Packet'), Control=root.lookupType('RobotControl')
const {decidir}=require('./src/estrategia')
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
const clip=(n,m)=>Math.min(m,Math.max(-m,n))
const normal=a=>Math.atan2(Math.sin(a),Math.cos(a))
function comando(id,forward=0,left=0,angular=0,kickSpeed=0,dribblerSpeed=0){
 return {id,moveCommand:{localVelocity:{forward,left,angular}},kickSpeed,dribblerSpeed}
}
const parada=()=>Array.from({length:6},(_,i)=>comando(i))
function plano(s,ang,anterior,contexto){
 const usarPreditivo=s.v04===true
 const base=decidir(s,anterior)
 let dominio=null
 if(usarPreditivo&&base.ativo!==undefined&&contexto?.dominio){
  const i=base.ativo,p=s.azul[i],b=s.bola
  if(contexto.dono!==i){contexto.dominio.reset();contexto.dono=i}
  const frente=normal(Math.atan2(b[1]-p[1],b[0]-p[0])-ang[i])
  const vr=s.velAzul?.[i]||[0,0],vb=s.v||[0,0]
  const rival=s.amarelo.length?Math.min(...s.amarelo.map(q=>dist(q,b))):Infinity
  dominio=contexto.dominio.atualizar({t:s.t,distancia:dist(p,b),
   alinhamento:frente,velocidadeRelativa:Math.hypot(vb[0]-vr[0],vb[1]-vr[1]),
   rivalDistancia:rival,visivel:true})
 }
 const r=usarPreditivo?decidirPreditivo(s,anterior,dominio):base
 if(s.goleiroPreditivo&&s.v&&r.ativo!==undefined){
  const goleiro=usarPreditivo?defenderPreditivo:require('./src/goleiro')
  r.alvos[0]=goleiro(s.bola,s.v,r.alvos[0])
 }
 if(r.ativo===undefined)return {r,cmd:parada()}
 const cmd=s.azul.map((p,i)=>{
  const ativo=i===r.ativo,b=s.bola,t=r.alvos[i].slice()
  const mira=ativo?(r.destino||[4.5,0]):b
  const origem=ativo?b:p
  const rumo=Math.atan2(mira[1]-origem[1],mira[0]-origem[0])
  const erro=normal(rumo-ang[i])
  const frente=normal(Math.atan2(b[1]-p[1],b[0]-p[0])-ang[i])
  const contato=dist(p,b)<.115&&Math.abs(frente)<.18
  if(ativo&&s.v&&dist(p,b)>.35&&Math.hypot(...s.v)>.4){
   const alvo=interceptar(p,b,s.v)
   t[0]=alvo[0];t[1]=alvo[1]
  }else if(ativo){
   const perto=dist(p,b)<.24&&Math.abs(normal(frente-erro))<.36
   const recuo=perto?.078:.19
   t[0]=b[0]-recuo*Math.cos(rumo)
   t[1]=b[1]-recuo*Math.sin(rumo)
  }
  t[0]=clip(t[0],4.39);t[1]=clip(t[1],2.89)
  if(i&&Math.abs(t[1])<1.12)t[0]=clip(t[0],3.38)
  let vx=3*(t[0]-p[0]),vy=3*(t[1]-p[1])
  for(const q of [...s.azul,...s.amarelo]){
   const d=dist(p,q)
   if(q===p||d>=.36||!d)continue
   const x=(p[0]-q[0])/d,y=(p[1]-q[1])/d
   const f=Math.max(0,4*(.23-d)-vx*x-vy*y)
   vx+=x*f;vy+=y*f
  }
  const scale=Math.max(1,Math.hypot(vx,vy)/1.6)
  const c=Math.cos(ang[i]),h=Math.sin(ang[i])
  const chutar=ativo&&contato&&Math.abs(erro)<.1&&r.destino
  return comando(i,(vx*c+vy*h)/scale,(vy*c-vx*h)/scale,clip(5*erro,5),
   chutar?(r.acao==='Finalização inteligente'||r.acao==='Chutar'?5:3):0,
   ativo&&!chutar?1000:0)
 })
 return {r,cmd}
}
function camera(){
 const times=[new Map(),new Map()]
 let bola,ref,v=[0,0]
 return (buf,agora)=>{
  const d=Packet.decode(buf).detection
  if(d){
   const ponto=o=>[o.x/1000,o.y/1000]
   for(const [k,lista] of [d.robotsBlue,d.robotsYellow].entries()){
    for(const o of lista)if(Object.hasOwn(o,'robotId')&&Object.hasOwn(o,'orientation')&&
      [o.x,o.y,o.orientation].every(Number.isFinite)){
     const p=ponto(o),ant=times[k].get(o.robotId)
     let velocidade=[0,0]
     if(ant&&agora-ant.t>=10&&agora-ant.t<=150){
      const dt=(agora-ant.t)/1000
      velocidade=p.map((x,i)=>(x-ant.p[i])/dt)
      if(Math.hypot(...velocidade)>3)velocidade=[0,0]
     }
     times[k].set(o.robotId,{p,a:o.orientation,t:agora,v:velocidade})
    }
   }
   const b=d.balls[0]
   if(b&&Number.isFinite(b.x)&&Number.isFinite(b.y)){
    bola={p:ponto(b),t:agora}
    if(!ref||agora-ref.t>150){ref=bola;v=[0,0]}
    if(agora-ref.t>=50){
     v=bola.p.map((x,i)=>(x-ref.p[i])*1000/(agora-ref.t))
     if(Math.hypot(...v)>7)v=[0,0]
     ref=bola
    }
   }
  }
  const fresco=o=>o&&agora-o.t<150
  const az=parada().map(o=>times[0].get(o.id))
  const am=parada().map(o=>times[1].get(o.id))
  if(!fresco(bola)||!az.every(fresco)||!am.every(fresco))return null
  return {v,t:agora,velAzul:az.map(o=>o.v),velAmarelo:am.map(o=>o.v),
   angAm:am.map(o=>o.a),azul:az.map(o=>o.p),ang:az.map(o=>o.a),
   amarelo:am.map(o=>o.p),bola:bola.p,estado:'RUN'}
 }
}
const codificar=cmd=>Control.encode({robotCommands:cmd}).finish()
module.exports={plano,camera,codificar,Packet,Control}
if(require.main===module){
 const rx=udp.createSocket({type:'udp4',reuseAddr:true}),tx=udp.createSocket('udp4')
 const ler=camera(), executar=process.argv.includes('--jogar')
 const v04=process.argv.includes('--v04')
 const contexto={dominio:v04?criarControleBola():null,dono:null}
 let mundo,ultimo=0,ativo,n=0
 rx.on('message',buf=>{
   try{ultimo=Date.now();mundo=ler(buf,ultimo)}catch{mundo=null}
 })
 rx.bind(Number(process.env.VISAO||10020),()=>rx.addMembership('224.5.23.2'))
 function enviar(cmd){
   if(executar)tx.send(codificar(cmd),10301,'127.0.0.1')
 }
 const loop=setInterval(()=>{
   if(Date.now()-ultimo>150)mundo=null
   const estado=mundo?{...mundo,goleiroPreditivo:process.argv.includes("--goleiro"),v04}:null
   const {r,cmd}=estado?plano(estado,mundo.ang,ativo,contexto):{r:{acao:'Sem visão completa'},cmd:parada()}
   ativo=r.ativo;enviar(cmd)
   if(n++%25===0){
    const registro=[r.acao,ativo,mundo?.bola,mundo?.azul]
    if(v04)registro.push(r.dominio)
    console.log(JSON.stringify(registro))
   }
 },20)
 function parar(){clearInterval(loop);enviar(parada());rx.close();tx.close()}
 process.once('SIGINT',parar);process.once('SIGTERM',parar)
}
