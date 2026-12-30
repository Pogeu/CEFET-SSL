const udp=require('node:dgram')
const {plano,camera,codificar}=require('./ponte')
const criarControleBola=require('./src/controle-bola')
const {setTimeout:esperar}=require('node:timers/promises')
// Subconjunto do ssl_simulation_control.proto
const Sim=require('protobufjs').parse(`syntax="proto2";
message Id {optional uint32 id=1;optional int32 team=2;}
message R {required Id id=1;optional float x=2;optional float y=3;optional float orientation=4;optional float vx=5;optional float vy=6;optional float va=7;optional bool present=8;}
message B {optional float x=1;optional float y=2;optional float z=3;optional float vx=4;optional float vy=5;optional float vz=6;optional bool roll=8;}
message C {optional B ball=1;repeated R robots=2;}
message S {optional C control=1;}`).root.lookupType('S')
const girar=([x,y])=>[-x,-y]
function rival(s){
 return {azul:s.amarelo.map(girar),amarelo:s.azul.map(girar),bola:girar(s.bola),
 ang:s.angAm.map(a=>a+Math.PI),estado:s.estado}
}
function inicio(k){
 const lado=k%2?-1:1
 const a=[[-4.3,0],[-3.15,-.8],[-3.15,.8],[-1.25+.12*(k%5),lado*(.35+.1*(k%3))],[-2,2],[-2,-2]]
 const y=[[4.3,0],[3.15,.8],[3.15,-.8],[.65+.12*(k%3),-lado*.45],[2,-2],[2,2]]
 const robots=[a,y].flatMap((time,j)=>time.map(([x,y],id)=>({id:{team:2-j,id},x,y,orientation:j*Math.PI,vx:0,vy:0,va:0})))
 return {robots,ball:{x:0,y:-lado*1.65,z:0,vx:-.65-.15*(k%5),vy:lado*(1.8+.2*Math.floor(k/10)),vz:0,roll:true}}
}
const d=(p,b)=>Math.hypot(p[0]-b[0],p[1]-b[1])
function proximo(s){return [s.azul,s.amarelo].map(time=>Math.min(...time.map(p=>d(p,s.bola))))}
async function rodar(n){
 const rx=udp.createSocket({type:'udp4',reuseAddr:true}),tx=udp.createSocket('udp4')
 let ler=camera(),s,ultimo=0,contexto=null
 rx.on('message',buf=>{ultimo=performance.now();s=ler(buf,ultimo)})
 await new Promise(ok=>rx.bind(10020,()=>{rx.addMembership('224.5.23.2');ok()}))
 const enviar=(b,p)=>tx.send(b,p,'127.0.0.1')
 const parar=()=>[10301,10302].forEach(p=>enviar(codificar(plano({estado:'STOP',azul:[],bola:[0,0]},[]).cmd),p))
 const reset=control=>enviar(Sim.encode({control}).finish(),10300)
 process.once('SIGINT',()=>{parar();setTimeout(()=>process.exit(1),100)})
 const inicioIndice=Number(process.argv.slice(3).find(x=>/^\d+$/.test(x))||0)
 const versoes=process.argv.includes('--comparar-versoes')?['v03','v04']:
  [process.argv.includes('--v04')?'v04':'v03']
 try{
 for(let k=inicioIndice;k<n;k++)for(const versao of versoes)for(const prever of (k%2?[true,false]:[false,true])){
   parar()
   const {robots,ball}=inicio(k)
   ler=camera();s=null
   contexto=versao==='v04'?{dominio:criarControleBola(),dono:null}:null
   const reservas=[1,2].flatMap(team=>Array.from({length:5},(_,i)=>({id:{team,id:i+6},present:false,x:i-2,y:team===1?4:-4})))
   reset({robots:robots.concat(reservas),ball:{...ball,vx:0,vy:0}})
   await esperar(300)
   if(!s||robots.some(({id,x,y})=>d((id.team===2?s.azul:s.amarelo)[id.id],[x,y])>.055)||d(s.bola,[ball.x,ball.y])>.055)
     throw Error('Falha na reposição '+JSON.stringify(s))
   let a,b,contatos=0,trocas=0,anterior=false,fim='tempo',min=[10,10],amostra=[]
   const inicioMs=performance.now()
   reset({ball})
   while(performance.now()-inicioMs<2500){
     if(!s||performance.now()-ultimo>150)throw Error('Visão incompleta')
     const o=rival(s)
     const estadoAzul={...s,v:prever?s.v:null,v04:versao==='v04'}
     const azul=plano(estadoAzul,s.ang,a,contexto),am=plano(o,o.ang,b)
     if(a!==undefined&&a!==azul.r.ativo)trocas++
     a=azul.r.ativo;b=am.r.ativo
     enviar(codificar(azul.cmd),10301);enviar(codificar(am.cmd),10302)
     const todos=s.azul.concat(s.amarelo)
     const perto=todos.some((p,i)=>todos.slice(i+1).some(q=>d(p,q)<.185))
     if(perto&&!anterior)contatos++
     anterior=perto
     const ds=proximo(s)
     min=min.map((x,i)=>Math.min(x,ds[i]))
     amostra.push([Math.round(performance.now()-inicioMs),s.bola,...todos].map(x=>Array.isArray(x)?x.map(z=>+z.toFixed(3)):x))
     if(Math.abs(s.bola[1])>3||Math.abs(s.bola[0])>4.5){fim='fora';break}
     if(Math.min(...ds)<.13){fim=ds.every(x=>x<.13)?'empate':ds[0]<.13?'azul':'amarelo';break}
     await esperar(20)
   }
   parar()
   console.log(JSON.stringify({k,versao,prever,fim,ms:amostra.at(-1)[0],contatos,trocas,min,amostra}))
 }
 }finally{parar();rx.close();tx.close()}
}
module.exports={rival,inicio,proximo}
if(require.main===module)rodar(Number(process.argv[2]||30)).catch(e=>{console.error(e);process.exitCode=1})
