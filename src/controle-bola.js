const DISTANCIA_CHEGADA=.16
const DISTANCIA_CONTATO=.13
const DISTANCIA_PERDA=.24
const ALINHAMENTO=.22
const VELOCIDADE_RELATIVA=.65
const DURACAO_CONTROLE=200
const TOLERANCIA_PERDA=100
const VISÃO_MAXIMA=150

function criarControleBola(){
 const estado={fase:'interceptar',ultimo:null,bomDesde:null,ruimDesde:null,
   teveContato:false,dominada:false,amostra:null}

 function resposta(a={}){
  const distancia=Number.isFinite(a.distancia)?a.distancia:Infinity
  const alinhamento=Number.isFinite(a.alinhamento)?Math.abs(a.alinhamento):Math.PI
  const velocidade=Number.isFinite(a.velocidadeRelativa)?a.velocidadeRelativa:Infinity
  const rival=Number.isFinite(a.rivalDistancia)?a.rivalDistancia:Infinity
  const proximidade=Math.max(0,1-distancia/.24)
  const frente=Math.max(0,1-alinhamento/.55)
  const estabilidade=Math.max(0,1-velocidade/1.6)
  const disputa=rival>distancia+.02?1:0
  const duracao=estado.bomDesde===null?0:Math.max(0,(estado.ultimo-estado.bomDesde)/DURACAO_CONTROLE)
  const confianca=Math.max(0,Math.min(1,proximidade*frente*estabilidade*disputa*Math.min(1,duracao)))
  return {fase:estado.fase,dominada:estado.dominada,confianca,
    distancia,alinhamento,velocidadeRelativa:velocidade,rivalDistancia:rival,
    duracaoControle:estado.dominada?Math.max(0,estado.ultimo-estado.bomDesde):0}
 }

 function atualizar(a={}){
  const agora=Number.isFinite(a.t)?a.t:Date.now()
  if(estado.ultimo===agora)return resposta(a)
  const intervalo=estado.ultimo===null?0:agora-estado.ultimo
  if(intervalo<0)return resposta(a)
  // Uma lacuna maior que a validade da visão invalida evidência provisória.
  if(intervalo>VISÃO_MAXIMA){
   if(estado.dominada)estado.fase='perdido'
   estado.dominada=false
   estado.bomDesde=null
   estado.ruimDesde=null
  }
  estado.ultimo=agora
  estado.amostra=a
  const distancia=Number.isFinite(a.distancia)?a.distancia:Infinity
  const alinhamento=Number.isFinite(a.alinhamento)?Math.abs(a.alinhamento):Math.PI
  const velocidade=Number.isFinite(a.velocidadeRelativa)?a.velocidadeRelativa:Infinity
  const rival=Number.isFinite(a.rivalDistancia)?a.rivalDistancia:Infinity
  const visivel=a.visivel!==false&&Number.isFinite(distancia)
  const boa=visivel&&distancia<=DISTANCIA_CONTATO&&alinhamento<=ALINHAMENTO&&
    velocidade<=VELOCIDADE_RELATIVA&&rival>distancia+.02

  if(!visivel){
   if(estado.dominada||estado.teveContato)estado.fase='perdido'
   estado.dominada=false;estado.bomDesde=null;estado.ruimDesde=null
   return resposta(a)
  }
  if(boa){
   estado.teveContato=true;estado.ruimDesde=null
   if(estado.bomDesde===null)estado.bomDesde=agora
   estado.dominada=agora-estado.bomDesde>=DURACAO_CONTROLE
   estado.fase=estado.dominada?'controlar':'adquirir'
   return resposta(a)
  }
  if(estado.dominada&&distancia<=DISTANCIA_PERDA&&rival>distancia+.02){
   if(estado.ruimDesde===null)estado.ruimDesde=agora
   if(agora-estado.ruimDesde<TOLERANCIA_PERDA)return resposta(a)
  }
  estado.dominada=false;estado.bomDesde=null;estado.ruimDesde=null
  if(estado.teveContato&&(distancia>DISTANCIA_CHEGADA||rival<=distancia+.02))estado.fase='perdido'
  else if(rival<=distancia+.02)estado.fase='disputar'
  else if(distancia>DISTANCIA_CHEGADA)estado.fase='interceptar'
  else if(alinhamento>ALINHAMENTO)estado.fase='alinhar'
  else estado.fase='adquirir'
  return resposta(a)
 }

 function reset(){
  estado.fase='interceptar';estado.ultimo=null;estado.bomDesde=null;estado.ruimDesde=null
  estado.teveContato=false;estado.dominada=false;estado.amostra=null
 }

 return {atualizar,reset}
}

module.exports=criarControleBola
