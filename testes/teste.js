const assert=require('node:assert/strict')
const {decidir,livre}=require('../src/estrategia')
const s={azul:[[-4,0],[-3,-1],[-3,1],[1.9,0],[3,1],[0,-1]],amarelo:[[0,2]],bola:[2,0]}
assert.equal(decidir(s).acao,'Chutar')
s.amarelo=[[3,0]]
assert.equal(decidir(s).acao,'Passar para 4')
assert.deepEqual(decidir(s).alvos[4],s.azul[4])
s.amarelo.push([2.5,.5])
assert.match(decidir(s).acao,/Proteger/)
s.amarelo.push([2.01,0])
assert.match(decidir(s).acao,/Pressionar/)
assert.equal(decidir({...s,estado:'HALT'}).destino,undefined)
assert.equal(livre([0,0],[1,0],[[2,0]]),true)
s.azul[5]=[2,.3]
assert.equal(decidir(s,5).ativo,3)
s.bola=[2.2,0]
assert.equal(decidir(s,5).ativo,5)
assert.equal(decidir(s).ativo,3)
console.log('10 verificações passaram')
