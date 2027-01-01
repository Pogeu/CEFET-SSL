const {decidir:decidirBase,livre}=require('./estrategia')
const distancia=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
const limite=(n,a,b)=>Math.min(b,Math.max(a,n))
const pontoCampo=p=>[limite(p[0],-4.39,4.39),limite(p[1],-2.89,2.89)]

function distanciaSegmento(p,a,b){
 const dx=b[0]-a[0],dy=b[1]-a[1]
 const t=limite(((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1),0,1)
 return distancia(p,[a[0]+t*dx,a[1]+t*dy])
}

function preverReceptor(bola,receptor,velocidade=[0,0]){
 const distanciaPasse=distancia(bola,receptor)
 const tempo=limite(distanciaPasse/2.6,.12,1.1)
 let [vx,vy]=velocidade
 const modulo=Math.hypot(vx,vy)
 if(modulo>1.6){vx*=1.6/modulo;vy*=1.6/modulo}
 return pontoCampo([receptor[0]+vx*tempo,receptor[1]+vy*tempo])
}

function aberturaDeChute(bola,rivais){
 let melhor=null
 for(let i=0;i<=10;i++){
  const y=-.45+i*.09,alvo=[4.5,y]
  const abertura=rivais.length?Math.min(...rivais.map(p=>distanciaSegmento(p,bola,alvo))):1.2
  const nota=abertura-.08*Math.abs(y)
  if(!melhor||nota>melhor.nota)melhor={alvo,abertura,nota}
 }
 return melhor&&melhor.abertura>=.24?melhor:null
}

function escolherPasse(s,base){
 const {azul,amarelo,bola}=s,ativo=base.ativo
 if(!Array.isArray(azul)||!Array.isArray(amarelo)||!Array.isArray(bola))return null
 const candidatos=[]
 for(let id=1;id<azul.length;id++){
  if(id===ativo||!azul[id]||azul[id][0]<=bola[0]+.25)continue
  const alvo=preverReceptor(bola,azul[id],s.velAzul?.[id]||[0,0])
  const bloqueadores=amarelo.concat(azul.filter((_,i)=>i!==ativo&&i!==id))
  if(!livre(bola,alvo,bloqueadores))continue
  const abertura=amarelo.length?Math.min(...amarelo.map(p=>distanciaSegmento(p,bola,alvo))):1.2
  const progresso=alvo[0]-bola[0]
  candidatos.push({id,alvo,abertura,nota:progresso+.45*abertura-.2*distancia(azul[id],alvo)})
 }
 return candidatos.sort((a,b)=>b.nota-a.nota)[0]||null
}

function marcarDinamico(alvos,azul,amarelo,ativo,bola,velAmarelo=[]){
 if(!Array.isArray(amarelo)||!amarelo.length)return []
 const perigos=amarelo.map((p,i)=>{
  const v=velAmarelo[i]||[0,0]
  const paraGol=Math.max(0,-v[0])/1.6
  const avancado=(4.5-p[0])/9
  const perto=Math.exp(-distancia(p,bola)/2)
  const centro=1-Math.min(1,Math.abs(p[1])/3)
  return {p,i,nota:.45*avancado+.3*perto+.15*centro+.1*paraGol}
 }).sort((a,b)=>b.nota-a.nota).slice(0,2)
 const livres=[1,2,3,4,5].filter(i=>i!==ativo)
 const marcas=[]
 for(const rival of perigos){
  if(!livres.length)break
  const gol=[-4.5,0],dx=gol[0]-rival.p[0],dy=gol[1]-rival.p[1],d=Math.hypot(dx,dy)||1
  let alvo=pontoCampo([rival.p[0]+.38*dx/d,rival.p[1]+.38*dy/d])
  if(Math.abs(alvo[1])<1.12&&alvo[0]<-3.38)alvo[0]=-3.38
  livres.sort((a,b)=>distancia(azul[a],alvo)-distancia(azul[b],alvo))
  const id=livres.shift()
  alvos[id]=alvo
  marcas.push({id,rival:rival.i,alvo,risco:rival.nota})
 }
 return marcas
}

function decidir(s,anterior,dominio){
 const r=decidirBase(s,anterior)
 if(r.ativo===undefined)return r
 r.dominio=dominio||{fase:'interceptar',dominada:false,confianca:0}
 r.marcas=marcarDinamico(r.alvos,s.azul,s.amarelo,r.ativo,s.bola,s.velAmarelo||[])
 if(!r.dominio.dominada){
  r.acao='Dominar: '+r.dominio.fase
  r.destino=undefined
  r.alvos[r.ativo]=s.bola.slice()
  return r
 }
 const chute=s.bola[0]>1?aberturaDeChute(s.bola,s.amarelo):null
 if(chute){
  r.acao='Finalização inteligente'
  r.destino=chute.alvo
  r.abertura=chute.abertura
  return r
 }
 const passe=escolherPasse(s,r)
 if(passe){
  r.acao='Passe preditivo para '+passe.id
  r.destino=passe.alvo
  r.alvos[passe.id]=passe.alvo
  r.abertura=passe.abertura
  return r
 }
 r.acao='Proteger a bola e aguardar apoio'
 r.destino=undefined
 return r
}

module.exports={decidir,preverReceptor,aberturaDeChute,escolherPasse,marcarDinamico,distanciaSegmento}
