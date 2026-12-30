// Metros. Índice zero reservado ao goleiro. Saídas são intenções.
const dist=([x,y],[u,v])=>Math.hypot(x-u,y-v)
const limite=(v,a,b)=>Math.max(a,Math.min(v,b))
function livre([x,y],[u,v],obstaculos){
  const dx=u-x, dy=v-y
  return obstaculos.every(([a,b])=>{
    const t=limite(((a-x)*dx+(b-y)*dy)/(dx*dx+dy*dy||1),0,1)
    return dist([a,b],[x+t*dx,y+t*dy])>.22
  })
}
function decidir({azul,amarelo,bola,estado='RUN'},anterior){
  const [x,y]=bola, gol=[4.5,0]
  if(estado!=='RUN')return {acao:'Parar',alvos:azul}
  const ids=[1,2,3,4,5], d=i=>dist(azul[i],bola)
  ids.sort((a,b)=>d(a)-d(b))
  const i=d(ids[0])>.16&&ids.includes(anterior)&&d(anterior)<=d(ids[0])+.15?anterior:ids[0]
  const outros=ids.filter(j=>j!==i)
  const rival=Math.min(...amarelo.map(p=>dist(p,bola)))
  const posse=d(i)<=.16&&d(i)<rival
  const defesa=rival<=.16&&!posse
  const alvos=[]
  const linha=X=>y*limite((X+4.5)/Math.max(.01,x+4.5),0,1)
  alvos[0]=[-4.32,limite(linha(-4.32),-.4,.4)]
  alvos[i]=bola
  outros.sort((a,b)=>azul[a][0]-azul[b][0])
  const [a,b,c,e]=outros
  const centro=limite(linha(-3.25),-2,2)
  alvos[a]=[-3.25,centro-.32]
  alvos[b]=[-3.25,centro+.32]
  const X=defesa?limite(x-1,-2.6,-.4):limite(x+1.3,-2,3.1)
  alvos[c]=[X,-1.65]
  alvos[e]=[X,1.65]
  let acao=defesa?'Pressionar e recompor':'Disputar bola', destino
  if(posse){
    const livreAte=(p,j)=>livre(bola,p,amarelo.concat(azul.filter((_,k)=>k!==i&&k!==j)))
    const receptor=outros.filter(j=>azul[j][0]>x+.3&&livreAte(azul[j],j))
      .sort((j,k)=>dist(azul[j],gol)-dist(azul[k],gol))[0]
    if(x>1&&livreAte(gol)){
      acao='Chutar'; destino=gol
    }else if(receptor!==undefined){
      acao='Passar para '+receptor
      destino=alvos[receptor]=azul[receptor]
    }else acao='Proteger e aguardar apoio'
    alvos[i]=azul[i]
  }
  return {acao,alvos,destino,ativo:i}
}
if(typeof module!=='undefined')module.exports={decidir,livre}
