// Estima um ponto alcançável antes da saída de campo.
function interceptar(p,b,v,vel=1.6){
 for(let k=1;k<=20;k++){
   const t=k*.05,x=b[0]+v[0]*t,y=b[1]+v[1]*t
   if(Math.abs(x)>4.39||Math.abs(y)>2.89)break
   if(Math.abs(x)>3.38&&Math.abs(y)<1.12)continue
   if(Math.hypot(p[0]-x,p[1]-y)<=vel*t)return [x,y]
 }
 return b
}
module.exports=interceptar
