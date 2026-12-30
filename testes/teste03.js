const assert=require('node:assert/strict')
const {inicio,rival,proximo}=require('../treino')
const defender=require('../src/goleiro')
const {plano}=require('../ponte')
const base=[-4.32,0]
assert.deepEqual(defender([-3,0],[1,1],base),base)
assert.deepEqual(defender([-3,0],[-2,2],base),base)
assert.deepEqual(defender([-1,0],[-1,0],base),base)
assert.ok(Math.abs(defender([-3,0],[-2,.5],base)[1]-.33)<1e-6)
assert.equal(defender([-3,.45],[-2,0],base)[1],.4)
for(let i=0;i<30;i++){
 const {robots,ball}=inicio(i)
 const grupo=team=>robots.filter(o=>o.id.team===team).map(o=>[o.x,o.y])
 const s={azul:grupo(2),amarelo:grupo(1),angAm:Array(6).fill(Math.PI),bola:[ball.x,ball.y],estado:'RUN'}
 const outro=rival(s)
 assert.equal(outro.azul.length,6)
 assert.deepEqual(proximo(outro),proximo(s).reverse())
 const {cmd}=plano(outro,outro.ang)
 assert.ok(cmd.every(c=>Math.hypot(c.moveCommand.localVelocity.forward,c.moveCommand.localVelocity.left)<=1.600001))
}
console.log('Goleiro e 30 formações validados')
