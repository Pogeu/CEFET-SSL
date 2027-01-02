// Sobreposição da partida inteira. O relógio e o placar continuam no instante do replay.
const reasons = {
  interceptado:"Interceptação", desarme:"Desarme", lateral:"Lateral",
  tiro_meta:"Tiro de meta", escanteio:"Escanteio", parada_area:"Bola parada na área",
  drible_longo:"Drible longo", toque_duplo:"Toque duplo", bola_parada:"Bola parada",
  inconclusivo:"Sem desfecho", recuperado:"Recuperação da equipe",
  gol:"Gol", gol_contra:"Gol adversário"
};
function updateAnalysis(){
  $("analysis").hidden=!row.heat;
  if(!row.heat)return;
  const events=row.events.filter(e=>e.team===$("side").value);
  const passes=events.filter(e=>e.event==="pass");
  const shots=events.filter(e=>e.xg!=null);
  const ok=passes.filter(e=>e.result==="recebido").length;
  const xg=shots.reduce((sum,e)=>sum+e.xg,0).toFixed(2).replace(".",",");
  $("numbers").textContent=`Partida inteira · ${ok}/${passes.length} passes recebidos · ${shots.length} chutes avaliados · ${xg} xG`;
  $("legend").textContent={
    none:"Selecione uma perda ou passe falho para rever os dois segundos anteriores.",
    heat:"Mais claro indica maior ocupação pelos jogadores de linha desta equipe. Escala relativa ao máximo da equipe.",
    passes:"Trajetórias planejadas até o alvo. Verde com ponto indica domínio do destinatário. Vermelho tracejado indica passe sem confirmação.",
    shots:"O tamanho do círculo representa a probabilidade de gol direto estimada no Webots. Verde indica gol. Modelo experimental."
  }[$("overlay").value];
  $("loss").replaceChildren(new Option("Rever perdas e passes falhos",""));
  for(const e of events){
    if(e.event!=="loss" && !(e.event==="pass"&&e.result!=="recebido")) continue;
    const sec=Math.floor(e.tick*.008);
    const time=Math.floor(sec/60)+":"+String(sec%60).padStart(2,"0");
    const action=e.event==="loss"?"Domínio perdido":"Passe";
    $("loss").add(new Option(`${time} · ${action} #${e.player} · ${reasons[e.result]||e.result}`,e.tick));
  }
}
function drawMap(){
  const side=$("side").value, mode=$("overlay").value;
  if(!row.heat||mode==="none")return;
  ctx.save();
  if(mode==="heat"){
    const cells=row.heat[side], peak=Math.max(1,...cells);
    cells.forEach((n,i)=>{
      if(!n)return;
      ctx.fillStyle=`rgba(255,223,95,${Math.sqrt(n/peak)*.92})`;
      ctx.fillRect(75+45*(i%30),45+45*Math.floor(i/30),45,45);
    });
  }else{
    for(const e of row.events){
      if(e.team!==side||!e.origin)continue;
      const x=750+150*e.origin[0],y=495-150*e.origin[1];
      if(mode==="passes"&&e.event==="pass"){
        const ok=e.result==="recebido", color=ok?"#76ffd7":"#ff947c";
        const a=750+150*e.target[0],b=495-150*e.target[1];
        ctx.setLineDash(ok?[]:[12,8]);
        ctx.strokeStyle=color;ctx.lineWidth=5;
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.stroke();
        if(ok)circle(a,b,8,color);
      }else if(mode==="shots"&&e.xg!=null){
        circle(x,y,9+32*Math.sqrt(e.xg),e.result==="gol"?"#76ffd7bb":"#ffc17abb","#102531");
      }
    }
  }
  ctx.restore();
}
for(const id of ["side","overlay"])$(id).onchange=()=>{updateAnalysis();draw()};
$("loss").onchange=e=>{
  if(e.target.value==="")return;
  seek(Number(e.target.value)*.008-2);
  if(!running)$("play").click();
};
