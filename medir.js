const clips=require('./lances')
for(const c of clips){
 let atual=0,previsto=0,n=0
 for(let i=2;i<c.length;i++){
  const [t,b]=c[i],[u,p]=c[i-2]
  const futuro=c.find(q=>q[0]>=t+.24)
  if(!futuro||futuro[0]-t>.30||t-u>.15)continue
  const v=b.map((x,k)=>(x-p[k])/(t-u))
  if(Math.hypot(...v)<.4||Math.hypot(...v)>7)continue
  function erro(dt){return Math.hypot(...b.map((x,k)=>x+dt*v[k]-futuro[1][k]))}
  atual+=erro(0);previsto+=erro(futuro[0]-t);n++
 }
 console.log(c[0][0],n,(atual/n).toFixed(3),(previsto/n).toFixed(3))
}
