const assert=require('node:assert/strict')
const criarControleBola=require('../src/controle-bola')
const {decidir,preverReceptor,aberturaDeChute,marcarDinamico}=require('../src/estrategia-preditiva')
const goleiro=require('../src/goleiro-preditivo')

const controle=criarControleBola()
let estado
for(const t of [0,50,100,150,200,250,300,350]){
 const aproximando=t<150
 estado=controle.atualizar({t,distancia:aproximando ? .38 : t===150 ? .12 : .11,
  alinhamento:aproximando ? .9 : t===150 ? .15 : .1,
  velocidadeRelativa:aproximando?1.1:.25,rivalDistancia:.8})
}
assert.equal(estado.fase,'controlar')
assert.equal(estado.dominada,true)
assert.equal(estado.duracaoControle,200)
const repetida=controle.atualizar({t:350,distancia:.3,alinhamento:1,velocidadeRelativa:1,rivalDistancia:.8})
assert.equal(repetida.dominada,true)
estado=controle.atualizar({t:401,distancia:.3,alinhamento:1,velocidadeRelativa:1,rivalDistancia:.8})
assert.equal(estado.dominada,false)
assert.equal(estado.fase,'perdido')

const lacuna=criarControleBola()
lacuna.atualizar({t:0,distancia:.12,alinhamento:.1,velocidadeRelativa:.2,rivalDistancia:.8})
estado=lacuna.atualizar({t:500,distancia:.12,alinhamento:.1,velocidadeRelativa:.2,rivalDistancia:.8})
assert.equal(estado.dominada,false)
assert.equal(estado.fase,'adquirir')
for(const t of [550,600,650,700]){
 estado=lacuna.atualizar({t,distancia:.12,alinhamento:.1,velocidadeRelativa:.2,rivalDistancia:.8})
}
assert.equal(estado.dominada,true)
assert.equal(estado.duracaoControle,200)

const interceptacao=criarControleBola()
assert.equal(interceptacao.atualizar({t:0,distancia:.12,alinhamento:.8,velocidadeRelativa:.2,rivalDistancia:.8}).fase,'alinhar')
assert.equal(interceptacao.atualizar({t:50,distancia:.12,alinhamento:.1,velocidadeRelativa:1.2,rivalDistancia:.8}).fase,'adquirir')
assert.equal(interceptacao.atualizar({t:100,distancia:.12,alinhamento:.1,velocidadeRelativa:.2,rivalDistancia:.1}).fase,'disputar')

const passe={azul:[[-4.32,0],[.05,0],[1,0],[-.5,-1],[-1,1],[-2,0]],
 amarelo:[],bola:[0,0],velAzul:[[0,0],[0,0],[0,1],[0,0],[0,0],[0,0]]}
const decisaoPasse=decidir(passe,undefined,{fase:'controlar',dominada:true,confianca:1})
assert.match(decisaoPasse.acao,/Passe preditivo para 2/)
assert.ok(decisaoPasse.destino[1]>.2)
assert.ok(preverReceptor([0,0],[1,0],[0,1])[1]>.3)

const chute={azul:[[-4.32,0],[2.05,0],[0,-1],[0,1],[-1,-1],[-1,1]],
 amarelo:[[3.7,0]],bola:[2,0]}
const decisaoChute=decidir(chute,undefined,{fase:'controlar',dominada:true,confianca:1})
assert.equal(decisaoChute.acao,'Finalização inteligente')
assert.ok(Math.abs(decisaoChute.destino[1])>.2)
assert.ok(aberturaDeChute(chute.bola,chute.amarelo).abertura>.24)

const bloqueada=decidir(chute,undefined,{fase:'adquirir',dominada:false,confianca:.1})
assert.match(bloqueada.acao,/Dominar/)
assert.equal(bloqueada.destino,undefined)

const alvos=[[-4.32,0],[-3,0],[-2,-1],[-1,1],[1,-1],[2,1]]
const marcas=marcarDinamico(alvos,alvos,[[2,.1],[1,1.2],[-3,0]],1,[0,0])
assert.equal(marcas.length,2)
assert.ok(marcas.every(m=>m.id!==1&&m.alvo[0]<[[2,.1],[1,1.2],[-3,0]][m.rival][0]))

const base=[-4.32,0]
const previsao=goleiro([-3,.1],[-2,.5],base)
assert.deepEqual(previsao,[-4.32,.4])
assert.deepEqual(goleiro([-3,.1],[1,.5],base),base)

console.log('0.4.1: domínio após lacuna de visão, passes, chute, marcação e goleiro validados')
