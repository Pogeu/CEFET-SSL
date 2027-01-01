const limite=(n,a,b)=>Math.min(b,Math.max(a,n))

function defender([x,y],[vx,vy],padrao){
 if(![x,y,vx,vy].every(Number.isFinite)||vx>=-.25)return padrao
 const linha=-4.32
 if(x<=linha)return padrao
 const t=(linha-x)/vx
 if(t<0||t>1.2)return padrao
 const cruzamento=y+vy*t
 if(Math.abs(cruzamento)>.55)return padrao
 return [linha,limite(cruzamento,-.4,.4)]
}

module.exports=defender
