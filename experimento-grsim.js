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
const relatorio=`# Comparação pareada no grSim: 0.3 x 0.4\n\n${resumo.natureza}.\n\nFormações completas: ${fim}/30; condições completas: ${registros.length}; resumo isolado: ${modoResumo?'sim':'não'}. A tabela completa está em metricas.csv. O CSV registra chegada e tempo de ensaio, não controle sustentado. A versão 0.4 continua estimando posse por geometria.\n\nPróxima etapa: inspecionar todas as divergências no replay e completar a série antes de concluir sobre domínio, passe ou finalização.\n`
fs.writeFileSync(path.join(diretorio,'relatorio.md'),relatorio)
console.log(JSON.stringify({diretorio,formacoes:quantidade,metricas}))
