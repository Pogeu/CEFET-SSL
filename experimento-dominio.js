const fs=require('node:fs')
const path=require('node:path')
const {performance}=require('node:perf_hooks')
const criarControleBola=require('./src/controle-bola')
const {decidir,preverReceptor,aberturaDeChute,distanciaSegmento}=require('./src/estrategia-preditiva')

function cenarios(){
 const saida=[]
 for(let id=0;id<30;id++){
  const positivo=id<15,tipo=id%3,controle=criarControleBola(),amostras=[]
  for(let t=0;t<=600;t+=50){
   let distancia,alinhamento,velocidadeRelativa,rivalDistancia
   if(positivo){
    distancia=t<150?.38-(t/150)*.26:.12-(t-150)*.00004
    alinhamento=t<150?.9-(t/150)*.75:.15
    velocidadeRelativa=t<150?1.1-(t/150)*.8:.25
    rivalDistancia=.8
   }else if(tipo===0){
    distancia=t===200?.12:t<200?.3:.25
    alinhamento=.1;velocidadeRelativa=.2;rivalDistancia=.8
   }else if(tipo===1){
    distancia=.1;alinhamento=.75;velocidadeRelativa=.2;rivalDistancia=.9
   }else{
    distancia=.11;alinhamento=.1;velocidadeRelativa=1.2;rivalDistancia=.08
   }
   const dominio=controle.atualizar({t,distancia,alinhamento,velocidadeRelativa,rivalDistancia})
   amostras.push({t,distancia,alinhamento,velocidadeRelativa,rivalDistancia,
    v03:distancia<=.16&&distancia<rivalDistancia,v04:dominio.dominada,fase:dominio.fase})
  }
  const marcou=(campo)=>amostras.find(a=>a[campo])?.t??null
  saida.push({id:id+1,rotulo:positivo?'controle sustentado':'sem controle sustentado',positivo,
   amostras,v03:marcou('v03')!==null,v04:marcou('v04')!==null,
   atraso03:marcou('v03'),atraso04:marcou('v04')})
 }
 return saida
}

function classificar(casos,versao){
 const pred=c=>c[versao],tp=casos.filter(c=>c.positivo&&pred(c)).length
 const fp=casos.filter(c=>!c.positivo&&pred(c)).length
 const fn=casos.filter(c=>c.positivo&&!pred(c)).length
 const tn=casos.filter(c=>!c.positivo&&!pred(c)).length
 const precisao=tp/(tp+fp)||0,revocacao=tp/(tp+fn)||0
 const f1=precisao+revocacao?2*precisao*revocacao/(precisao+revocacao):0
 const atrasos=casos.filter(c=>c.positivo&&pred(c)).map(c=>c[`atraso${versao.slice(1)}`])
 return {tp,fp,fn,tn,precisao,revocacao,f1,atrasoMedioMs:atrasos.length?atrasos.reduce((a,b)=>a+b,0)/atrasos.length:null}
}

function avaliarPasses(){
 let erro03=0,erro04=0,n=30
 for(let i=0;i<n;i++){
  const bola=[-1+(i%3)*.18,-.35+(i%5)*.14]
  const receptor=[.7+(i%7)*.16,-.8+(i%9)*.17]
  const velocidade=[.25+(i%4)*.18,-.45+(i%6)*.13]
  const estimado=Math.max(.12,Math.min(1.1,Math.hypot(receptor[0]-bola[0],receptor[1]-bola[1])/2.6))
  const real=estimado*(.76+(i%6)*.08)
  const futuro=[receptor[0]+velocidade[0]*real,receptor[1]+velocidade[1]*real]
  const previsto=preverReceptor(bola,receptor,velocidade)
  erro03+=Math.hypot(receptor[0]-futuro[0],receptor[1]-futuro[1])
  erro04+=Math.hypot(previsto[0]-futuro[0],previsto[1]-futuro[1])
 }
 return {casos:n,erroMedio03:erro03/n,erroMedio04:erro04/n}
}

function avaliarChutes(){
 let bloqueios03=0,bloqueios04=0,n=30
 for(let i=0;i<n;i++){
  const bola=[2+(i%3)*.05,-.1+(i%5)*.04]
  const rivais=[[3.65,0],[3.85,(i%2?-.08:.08)]]
  const antigo=rivais.some(p=>distanciaSegmento(p,bola,[4.5,0])<=.22)
  const novo=aberturaDeChute(bola,rivais)
  const atual=novo&&rivais.every(p=>distanciaSegmento(p,bola,novo.alvo)>.22)
  if(antigo)bloqueios03++
  if(!atual)bloqueios04++
 }
 return {casos:n,bloqueadosCentro03:bloqueios03,bloqueados04:bloqueios04}
}

function avaliarLacunas(){
 const registros=[]
 let falsosPositivos040=0,falsosPositivos041=0
 const recuperacoes=[]
 for(let id=0;id<30;id++){
  const controle=criarControleBola()
  const intervaloSemVisao=500+(id%5)*100
  const tempos=[0,intervaloSemVisao,...[50,100,150,200].map(dt=>intervaloSemVisao+dt)]
  let marcou=null
  for(const t of tempos){
   const dominio=controle.atualizar({t,distancia:.12,alinhamento:.1,
    velocidadeRelativa:.2,rivalDistancia:.8})
   const v040=t>=200
   const v041=dominio.dominada
   if(t===intervaloSemVisao){
    if(v040)falsosPositivos040++
    if(v041)falsosPositivos041++
   }
   if(v041&&marcou===null)marcou=t
   registros.push({caso:id+1,intervaloSemVisaoMs:intervaloSemVisao,t,
    fase:dominio.fase,v040,v041})
  }
  if(marcou!==null)recuperacoes.push(marcou-intervaloSemVisao)
 }
 return {resumo:{casos:30,intervaloSemVisaoMinMs:500,intervaloSemVisaoMaxMs:900,
  falsosPositivos040,falsosPositivos041,recuperacoes041:recuperacoes.length,
  latenciaMediaRecuperacaoMs:recuperacoes.length?
   recuperacoes.reduce((a,b)=>a+b,0)/recuperacoes.length:null},registros}
}

function medirCpu(){
 const s={azul:[[-4.32,0],[2.05,0],[0,-1],[0,1],[-1,-1],[-1,1]],
  amarelo:[[3.7,0],[1,1]],bola:[2,0]}
 const dominio={fase:'controlar',dominada:true,confianca:1}
 for(let i=0;i<1000;i++)decidir(s,undefined,dominio)
 const n=20000,inicio=performance.now()
 for(let i=0;i<n;i++)decidir(s,undefined,dominio)
 return (performance.now()-inicio)/n
}

function criarDiretorio(){
 const raiz=path.join(__dirname,'execucoes')
 fs.mkdirSync(raiz,{recursive:true})
 const base='dominio-'+new Date().toISOString().replace(/[-:.TZ]/g,'')
 for(let i=0;;i++){
  const dir=path.join(raiz,i?`${base}-${i}`:base)
  try{fs.mkdirSync(dir);return dir}catch(e){if(e.code!=='EEXIST')throw e}
 }
}

const casos=cenarios()
const lacunas=avaliarLacunas()
const resumo={natureza:'cenários sintéticos; estimativas geométricas sem sensor de contato',
 casos:casos.length,controle:{v03:classificar(casos,'v03'),v04:classificar(casos,'v04')},
 passes:avaliarPasses(),chutes:avaliarChutes(),lacunas: lacunas.resumo,
 cpuMsPorDecisao:medirCpu()}
const diretorio=criarDiretorio()
fs.writeFileSync(path.join(diretorio,'eventos.jsonl'),casos.flatMap(c=>c.amostras.map(a=>
 JSON.stringify({caso:c.id,rotulo:c.rotulo,...a}))).join('\n')+'\n')
fs.writeFileSync(path.join(diretorio,'lacunas.jsonl'),lacunas.registros.map(a=>JSON.stringify(a)).join('\n')+'\n')
fs.writeFileSync(path.join(diretorio,'resumo.json'),JSON.stringify(resumo,null,2)+'\n')
fs.writeFileSync(path.join(diretorio,'metricas.csv'),[
 'métrica,v0.3,v0.4',
 `verdadeiros positivos,${resumo.controle.v03.tp},${resumo.controle.v04.tp}`,
 `falsos positivos,${resumo.controle.v03.fp},${resumo.controle.v04.fp}`,
 `falsos negativos,${resumo.controle.v03.fn},${resumo.controle.v04.fn}`,
 `verdadeiros negativos,${resumo.controle.v03.tn},${resumo.controle.v04.tn}`,
 `precisão,${resumo.controle.v03.precisao},${resumo.controle.v04.precisao}`,
 `revocação,${resumo.controle.v03.revocacao},${resumo.controle.v04.revocacao}`,
 `F1,${resumo.controle.v03.f1},${resumo.controle.v04.f1}`,
 `latência média de posse (ms),${resumo.controle.v03.atrasoMedioMs},${resumo.controle.v04.atrasoMedioMs}`,
 `erro médio de passe (m),${resumo.passes.erroMedio03},${resumo.passes.erroMedio04}`,
 `chutes bloqueados,${resumo.chutes.bloqueadosCentro03},${resumo.chutes.bloqueados04}`
].join('\n')+'\n')
fs.writeFileSync(path.join(diretorio,'lacunas.csv'),[
 'métrica,v0.4.0,v0.4.1',
 `falsas posses após lacuna,${resumo.lacunas.falsosPositivos040},${resumo.lacunas.falsosPositivos041}`,
 `readquisições válidas após lacuna,,${resumo.lacunas.recuperacoes041}`,
 `latência média de readquisição (ms),,${resumo.lacunas.latenciaMediaRecuperacaoMs}`
].join('\n')+'\n')
const dados=JSON.stringify(casos)
const html=`<!doctype html><meta charset="utf-8"><title>Replay experimental 0.4.1</title>
<style>body{font:16px system-ui;margin:2rem;max-width:1100px;color:#17202a}table{border-collapse:collapse;width:100%}td,th{padding:.45rem;border-bottom:1px solid #ddd;text-align:right}td:first-child,th:first-child{text-align:left}pre{background:#f4f6f7;padding:1rem;overflow:auto}</style>
<h1>Replay sintético de domínio de bola</h1><p>30 cenários programados; estimativa geométrica. Não representa contato físico medido.</p>
<label>Cenário <select id="caso"></select></label><p id="resultado"></p>
 <table><thead><tr><th>t (ms)</th><th>distância (m)</th><th>alinhamento (rad)</th><th>vel. relativa (m/s)</th><th>rival (m)</th><th>v0.3</th><th>fase v0.4.1</th><th>posse v0.4.1</th></tr></thead><tbody id="quadros"></tbody></table>
<script>const casos=${dados};const sel=document.querySelector('#caso');casos.forEach(c=>{const o=document.createElement('option');o.value=c.id;o.textContent=c.id+' — '+c.rotulo;sel.append(o)});function mostrar(){const c=casos.find(x=>x.id===Number(sel.value));document.querySelector('#resultado').textContent='Rótulo: '+c.rotulo+' | v0.3: '+c.v03+' | v0.4: '+c.v04;document.querySelector('#quadros').replaceChildren(...c.amostras.map(a=>{const tr=document.createElement('tr');[a.t,a.distancia.toFixed(3),a.alinhamento.toFixed(2),a.velocidadeRelativa.toFixed(2),a.rivalDistancia.toFixed(2),a.v03?'sim':'não',a.fase,a.v04?'sim':'não'].forEach(v=>{const td=document.createElement('td');td.textContent=v;tr.append(td)});return tr}))}sel.addEventListener('change',mostrar);mostrar()</script>`
fs.writeFileSync(path.join(diretorio,'replay.html'),html+'\n')
const relatorio=`# Experimento automatizado 0.4.1\n\nNatureza: ${resumo.natureza}.\n\n- Casos de domínio: ${resumo.casos} (15 positivos e 15 negativos).\n- F1 de posse geométrica: v0.3 ${(resumo.controle.v03.f1*100).toFixed(1)}%; v0.4 ${(resumo.controle.v04.f1*100).toFixed(1)}%.\n- Erro médio de passe: v0.3 ${resumo.passes.erroMedio03.toFixed(3)} m; v0.4 ${resumo.passes.erroMedio04.toFixed(3)} m.\n- Chutes bloqueados: v0.3 ${resumo.chutes.bloqueadosCentro03}/${resumo.chutes.casos}; v0.4 ${resumo.chutes.bloqueados04}/${resumo.chutes.casos}.\n- Após lacunas de visão de 500–900 ms, falsas posses: ${resumo.lacunas.falsosPositivos040}/30 em v0.4.0 e ${resumo.lacunas.falsosPositivos041}/30 em v0.4.1. A readquisição ocorreu em ${resumo.lacunas.latenciaMediaRecuperacaoMs} ms de evidência contínua nos ${resumo.lacunas.recuperacoes041}/30 casos.\n- Custo CPU médio do seletor v0.4: ${(resumo.cpuMsPorDecisao*1000).toFixed(2)} µs por chamada, medido em Node ${process.version}; o ciclo da ponte é 20 ms.\n\nEsses cenários validam regras e estimativas sob movimento constante. Não substituem partidas pareadas no grSim nem confirmam contato físico. Próxima etapa: executar séries com seed e salvar visões, comandos e replays completos no simulador.\n`
fs.writeFileSync(path.join(diretorio,'relatorio.md'),relatorio)
console.log(JSON.stringify({diretorio,controle:resumo.controle,passes:resumo.passes,chutes:resumo.chutes,lacunas:resumo.lacunas,cpuMsPorDecisao:resumo.cpuMsPorDecisao}))
