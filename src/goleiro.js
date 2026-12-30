// Projeção linear apenas para trajetórias dirigidas à boca do gol.
function defender([x,y],[vx,vy],padrao){
 if(vx>=-.3||x<=-4.32)return padrao
 const t=(-4.32-x)/vx
 const cruzamento=y+vy*(-4.5-x)/vx
 if(t>1.2||Math.abs(cruzamento)>.55)return padrao
 return [-4.32,Math.max(-.4,Math.min(.4,y+t*vy))]
}
module.exports=defender
