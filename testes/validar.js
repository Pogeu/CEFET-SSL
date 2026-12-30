const assert=require('node:assert/strict')
const {Packet,Control,camera,codificar,plano}=require('../ponte')
const prever=require('../src/prever')
const time=Array.from({length:6},(_,robotId)=>({robotId,x:-3000,y:robotId*320,orientation:0,confidence:1,pixelX:0,pixelY:0}))
time[3]={...time[3],x:1900,y:0}
const pacote=(a,b,x=2000)=>Packet.encode({detection:{frameNumber:1,tCapture:1,tSent:1,cameraId:0,
 balls:[{confidence:1,x,y:0,pixelX:0,pixelY:0}],robotsBlue:time.slice(a,b),
 robotsYellow:time.slice(a,b).map(o=>({...o,x:0}))}}).finish()
const ler=camera()
assert.equal(ler(pacote(0,3),0),null)
const s=ler(pacote(3,6),10)
assert.deepEqual(s.bola,[2,0])
const saida=Control.decode(codificar(plano(s,s.ang).cmd)).robotCommands
assert.equal(saida.length,6)
assert.equal(saida[3].kickSpeed,5)
time[3]={...time[3],x:2000}
const s2=ler(pacote(3,6),60)
assert.ok(Math.abs(s2.velAzul[3][0]-2)<1e-9)
s.ang[3]=1
assert.equal(plano(s,s.ang).cmd[3].kickSpeed,0)
assert.equal(ler(pacote(3,6),200),null)
assert.equal(plano({...s,estado:'STOP'},s.ang).cmd.every(o=>!o.kickSpeed&&!o.moveCommand.localVelocity.forward),true)
assert.ok(prever([1,0],[0,0],[0,1])[1]>.7)
assert.deepEqual(prever([0,0],[0,2.8],[0,2]),[0,2.8])
console.log('10 verificações da ponte e previsão passaram')
