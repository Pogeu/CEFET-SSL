const fs=require('fs'),assert=require('node:assert/strict')
const dados=fs.readFileSync('treinos.jsonl','utf8').trim().split('\n').map(l=>JSON.parse(l))
assert.equal(dados.length,60)
const tabela=[],pares=[]
for(let k=0;k<30;k++){
 const p=dados.filter(d=>d.k===k).sort((a,b)=>a.prever-b.prever)
 assert.equal(p.length,2)
 assert.equal(p[0].prever,false);assert.equal(p[1].prever,true)
 for(const d of p){
  assert.ok(d.amostra.length>2)
  assert.ok(d.amostra.every(row=>row.length===14&&row.flat().every(Number.isFinite)))
  assert.equal(d.amostra.at(-1)[0],d.ms)
  const [t,b,...r]=d.amostra.at(-1)
  const minimo=lista=>Math.min(...lista.map(([x,y])=>Math.hypot(x-b[0],y-b[1])))
  if(d.fim==='azul')assert.ok(minimo(r.slice(0,6))<.132)
  if(d.fim==='amarelo')assert.ok(minimo(r.slice(6))<.132)
 }
 pares.push(p)
}
for(const prever of [false,true]){
 const grupo=dados.filter(d=>d.prever===prever)
 const n=f=>grupo.filter(d=>d.fim===f).length
 const soma=c=>grupo.reduce((a,d)=>a+d[c],0)
 const tempos=grupo.filter(d=>d.fim==='azul').map(d=>d.ms)
 tabela.push({prever,azul:n('azul'),amarelo:n('amarelo'),tempo:n('tempo'),empate:n('empate'),fora:n('fora'),
 mediaAzul:Math.round(tempos.reduce((a,b)=>a+b,0)/tempos.length),contatos:soma('contatos'),trocas:soma('trocas')})
}
console.table(tabela)
const ganhou=d=>d.fim==='azul'
const comuns=pares.filter(p=>p.every(ganhou))
console.log('Só sem',pares.filter(([a,b])=>ganhou(a)&&!ganhou(b)).length,'Só com',pares.filter(([a,b])=>!ganhou(a)&&ganhou(b)).length,'Ambas',comuns.length,'Ganho médio em ms nas comuns',Math.round(comuns.reduce((s,[a,b])=>s+a.ms-b.ms,0)/comuns.length))
const campos=['k','prever','fim','ms','contatos','trocas']
fs.writeFileSync('resultados.csv',[campos,...dados.map(d=>campos.map(c=>d[c]))].map(l=>l.join(',')).join('\n')+'\n')
const js='const dados='+JSON.stringify(dados)
fs.writeFileSync('dados.js',js)
fs.writeFileSync('comparacao-ssl.html',fs.readFileSync('comparar.html','utf8').replace(' src="dados.js">','>'+js))
// Limiares maiores podem ser reavaliados antes da parada, com coordenadas arredondadas.
for(const raio of [.14,.15,.16]){
 const ganhos=[0,0]
 for(const d of dados){
  for(const [t,b,...ps] of d.amostra){
   const perto=p=>Math.hypot(p[0]-b[0],p[1]-b[1])<raio
   const a=ps.slice(0,6).some(perto),m=ps.slice(6).some(perto)
   if(a&&!m)ganhos[+d.prever]++
   if(a||m)break
  }
 }
 console.log(raio,ganhos)
}
