const fs=require('node:fs')
const path=require('node:path')
const {execFileSync}=require('node:child_process')

const saida=process.env.SSL_OUT_DIR||path.join(__dirname,'execucoes')
const modoResumo=process.argv[2]==='--resumir'
let fim,inicio,quantidade,anteriores=[],texto
if(modoResumo){
 const arquivo=process.argv[3]
 if(!arquivo)throw Error('Uso: experimento-grsim.js --resumir arquivo.jsonl')
 texto=fs.readFileSync(arquivo,'utf8')
 const linhas=texto.split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x))
 if(!linhas.length)throw Error('O JSONL não contém ensaios')
 fim=Math.max(...linhas.map(r=>r.k))+1;inicio=0;quantidade=fim
}else{
 fim=Number(process.argv[2]||30);inicio=Number(process.argv[3]||0)
 if(!Number.isInteger(fim)||fim<1||fim>30||!Number.isInteger(inicio)||inicio<0||inicio>=fim)
  throw Error('Informe fim entre 1 e 30 e início entre 0 e fim-1')
 quantidade=fim-inicio
 const arquivoAnterior=process.argv[4]
 if(inicio>0&&!arquivoAnterior)throw Error('Retomada exige o caminho do ensaios-parciais.jsonl anterior')
 anteriores=arquivoAnterior?fs.readFileSync(arquivoAnterior,'utf8').split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x)):[]
 if(anteriores.length!==inicio*4)throw Error(`O arquivo anterior deve conter ${inicio*4} condições; contém ${anteriores.length}`)
 for(let k=0;k<inicio;k++)if(anteriores.filter(r=>r.k===k).length!==4)
  throw Error(`Arquivo anterior incompleto na formação ${k}`)
 try{
  texto=execFileSync(process.execPath,[path.join(__dirname,'treino.js'),String(fim),String(inicio),'--comparar-versoes'],
   {cwd:__dirname,encoding:'utf8',maxBuffer:256*1024*1024,timeout:600000})
 }catch(e){
  const erro=String(e.stderr||e.message),parcial=String(e.stdout||'')
  const atuais=parcial.split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x))
  fs.mkdirSync(saida,{recursive:true})
  const stamp=new Date().toISOString().replace(/[-:.TZ]/g,'')
  const dir=path.join(saida,'grsim-dominio-falha-'+stamp)
  fs.mkdirSync(dir)
  fs.writeFileSync(path.join(dir,'falha.log'),erro)
  const acumulados=anteriores.concat(atuais)
  if(acumulados.length)fs.writeFileSync(path.join(dir,'ensaios-parciais.jsonl'),acumulados.map(r=>JSON.stringify(r)).join('\n')+'\n')
  fs.writeFileSync(path.join(dir,'relatorio.md'),`# Ensaio grSim interrompido\n\nFaixa solicitada: formações ${inicio+1} a ${fim}. Foram preservadas ${acumulados.length} condições completas em ensaios-parciais.jsonl. A causa pode ser inspecionada em falha.log. Nenhum arquivo de referência foi sobrescrito.\n`)
  console.error('Falha no ensaio grSim. Registro salvo em '+dir+'\n'+erro.slice(-1800))
  process.exit(1)
 }
}

const novas=texto.split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x))
const registros=anteriores.concat(novas)
const esperado=fim*4
if(registros.length!==esperado)throw Error(`Esperadas ${esperado} condições, recebidas ${registros.length}`)
const metricas=[]
for(const versao of ['v03','v04'])for(const prever of [false,true]){
 const grupo=registros.filter(r=>r.versao===versao&&r.prever===prever)
 const contar=fim=>grupo.filter(r=>r.fim===fim).length
 metricas.push({versao,prever,azul:contar('azul'),amarelo:contar('amarelo'),
  empate:contar('empate'),fora:contar('fora'),tempo:contar('tempo'),
  msMedio:grupo.reduce((s,r)=>s+r.ms,0)/grupo.length,
  contatos:grupo.reduce((s,r)=>s+r.contatos,0),trocas:grupo.reduce((s,r)=>s+r.trocas,0)})
}
const pareados=Array.from({length:fim},(_,k)=>{
 const v03=registros.find(r=>r.k===k&&r.versao==='v03'&&r.prever)
 const v04=registros.find(r=>r.k===k&&r.versao==='v04'&&r.prever)
 return {k,v03:v03.fim,v04:v04.fim,tempo03:v03.ms,tempo04:v04.ms,
  min03:v03.min,min04:v04.min}
})
const resumo={natureza:'grSim; chegada a menos de 13 cm, não posse confirmada',
 formacoes:fim,objetivo:30,completo:fim===30,retomadoDe:inicio,condicoes:registros.length,metricas,pareados}
fs.mkdirSync(saida,{recursive:true})
const base='grsim-dominio-'+new Date().toISOString().replace(/[-:.TZ]/g,'')
let diretorio
for(let i=0;;i++){
 diretorio=path.join(saida,i?`${base}-${i}`:base)
 try{fs.mkdirSync(diretorio);break}catch(e){if(e.code!=='EEXIST')throw e}
}
fs.writeFileSync(path.join(diretorio,'ensaios.jsonl'),registros.map(r=>JSON.stringify(r)).join('\n')+'\n')
fs.writeFileSync(path.join(diretorio,'resumo.json'),JSON.stringify(resumo,null,2)+'\n')
fs.writeFileSync(path.join(diretorio,'metricas.csv'),[
 'versao,prever,azul,amarelo,empate,fora,tempo,msMedio,contatos,trocas',
 ...metricas.map(m=>[m.versao,m.prever,m.azul,m.amarelo,m.empate,m.fora,m.tempo,m.msMedio,m.contatos,m.trocas].join(','))
].join('\n')+'\n')
const dados=JSON.stringify(registros.filter(r=>r.prever))
const replay=`<!doctype html><meta charset="utf-8"><title>Replay grSim v0.3 x v0.4</title>
<style>body{font:16px system-ui;margin:2rem;color:#17202a}canvas{width:min(100%,900px);border:1px solid #555;background:#187747}label{margin-right:1rem}</style>
<h1>Replay pareado grSim</h1><p>Trajetórias de azul com previsão ligada; 0.3 e 0.4 usam a mesma formação.</p>
<label>Formação <select id="formacao"></select></label><label>Versão <select id="versao"><option>v03</option><option>v04</option></select></label>
<button id="play">▶</button> <input id="quadro" type="range" min="0" max="0" value="0"><span id="info"></span><br>
<canvas id="campo" width="900" height="600"></canvas>
<script>const registros=${dados};const k=document.querySelector('#formacao'),versao=document.querySelector('#versao'),range=document.querySelector('#quadro'),info=document.querySelector('#info'),canvas=document.querySelector('#campo'),ctx=canvas.getContext('2d');[...new Set(registros.map(r=>r.k))].forEach(x=>{const o=document.createElement('option');o.value=x;o.textContent=x+1;k.append(o)});function atual(){return registros.find(r=>r.k===Number(k.value)&&r.versao===versao.value)}function desenhar(){const r=atual();if(!r)return;range.max=Math.max(0,r.amostra.length-1);const f=r.amostra[Number(range.value)]||r.amostra[0];ctx.clearRect(0,0,900,600);ctx.strokeStyle='white';ctx.lineWidth=2;ctx.strokeRect(3,3,894,594);ctx.beginPath();ctx.moveTo(450,0);ctx.lineTo(450,600);ctx.stroke();ctx.beginPath();ctx.arc(450,300,75,0,Math.PI*2);ctx.stroke();for(let i=0;i<12;i++){const p=f[i+2];if(!p)continue;const x=(p[0]+4.5)*100,y=(3-p[1])*100;ctx.beginPath();ctx.fillStyle=i<6?'#2387ff':'#f6d743';ctx.arc(x,y,11,0,Math.PI*2);ctx.fill();ctx.fillStyle='#111';ctx.font='12px sans-serif';ctx.fillText(String(i%6),x-3,y+4)}const b=f[1];if(b){ctx.beginPath();ctx.fillStyle='white';ctx.arc((b[0]+4.5)*100,(3-b[1])*100,6,0,Math.PI*2);ctx.fill()}info.textContent=' k='+r.k+' '+r.fim+' · '+f[0]+' ms'}k.addEventListener('change',()=>{range.value=0;desenhar()});versao.addEventListener('change',()=>{range.value=0;desenhar()});range.addEventListener('input',desenhar);let timer;document.querySelector('#play').onclick=()=>{if(timer){clearInterval(timer);timer=null;return}timer=setInterval(()=>{if(+range.value>=+range.max){clearInterval(timer);timer=null}else{range.value=+range.value+1;desenhar()}},50)};desenhar()</script>`
fs.writeFileSync(path.join(diretorio,'replay.html'),replay+'\n')
const relatorio=`# Comparação pareada no grSim: 0.3 x 0.4\n\n${resumo.natureza}.\n\nFormações completas: ${fim}/30; condições completas: ${registros.length}; resumo isolado: ${modoResumo?'sim':'não'}. A tabela completa está em metricas.csv. O CSV registra chegada e tempo de ensaio, não controle sustentado. A versão 0.4 continua estimando posse por geometria.\n\nPróxima etapa: inspecionar todas as divergências no replay e completar a série antes de concluir sobre domínio, passe ou finalização.\n`
fs.writeFileSync(path.join(diretorio,'relatorio.md'),relatorio)
console.log(JSON.stringify({diretorio,formacoes:quantidade,metricas}))
