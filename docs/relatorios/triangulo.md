# Triângulo contra Ofensivo em 100 partidas

2 de janeiro de 2027 · Webots 6 × 6 · [Protocolo prévio](../validacao/TRIANGULO.md) · [Partidas e gols](../validacao/liga-triangulo.json) · [Métricas por semente](../validacao/diagnostico-triangulo.json)

**O Triângulo marcou mais gols em jogo aberto nos 25 blocos de quatro partidas.** Foram 68 vitórias, 14 empates e 18 derrotas. A diferença média foi de **+0,394 gol em jogo aberto por minuto**, com intervalo de confiança de 95% de +0,324 a +0,462. O resultado confirma a hipótese para este confronto em simulação. A vantagem diminuiu ao verificar a trajetória do finalizador antes do chute.

## Resultado principal

| Indicador | Triângulo | Ofensivo |
|---|---:|---:|
| Gols totais | 409 | 256 |
| Gols em jogo aberto | 286 | 89 |
| Gols em jogo aberto por minuto | 0,572 | 0,178 |
| Chutes em jogo aberto | 353 | 322 |
| Conversão em jogo aberto | 81,0% | 27,6% |
| Gols após recuperação confirmada | 140 | 50 |
| Recebidos / passes | 585/819 | 526/670 |
| Recepção pelo destinatário | 71,4% | 78,5% |
| Passes seguidos de domínio rival | 121 | 46 |
| Tabelas completadas | 0 | 19 |
| Infrações registradas | 238 | 549 |
| Infrações por 120 s | 0,952 | 2,196 |
| xG estimado, todos os chutes | 379,27 | 203,70 |

O Triângulo criou 31 chutes adicionais em jogo aberto e marcou 197 gols a mais nessa categoria. A maior diferença observada foi na conversão. As mudanças de posicionamento, seleção de passe e aproximação do gol foram avaliadas juntas. O ensaio não separa a contribuição de cada mudança. O [modelo experimental de xG](apoio.md) usa chutes históricos do simulador e estima gol direto.

**As três metas absolutas ainda estão pendentes.** Faltaram 0,028 gol aberto/min e 3,6 pontos percentuais de aproveitamento de passes. Houve 0,202 infração/120 s acima do limite de 0,75. Nenhuma sequência de dois passes consecutivos de ida e volta foi completada pelo Triângulo, mesmo com a preferência por devolução no planejador.

## Trajetória antes do chute

A regra principal usa o [classificador existente](../../simulador/webots/jogo_aberto.py). Ele exige domínio de outro jogador após o primeiro toque e um chute da equipe que marcou. Pode contar uma cobrança seguida de passe recebido. No recorte de recuperação, foi exigido domínio adversário antes do domínio da equipe que marcou, sem nova reposição.

A auditoria de posição no disparo passou nos 100 jogos. Ao examinar os dez primeiros, observamos finalizadores que entraram na zona de exclusão e recuaram antes do chute. Por isso também calculamos uma análise de sensibilidade **exploratória**, definida após o início da bateria. Para os dois times, excluímos da contagem de gols em jogo aberto os lances em que o centro do finalizador de linha apareceu em |x| > 3,4 m e |y| < 1,1 m no segundo anterior ao disparo, limitado à reposição mais recente. É a zona usada no [simulador](../../simulador/webots/jogo.py). As posições gravadas a cada 80 ms podem omitir incursões breves. Essa contagem não constitui decisão de arbitragem oficial.

| Recorte | Triângulo | Ofensivo | Diferença por minuto | IC 95% da diferença |
|---|---:|---:|---:|---:|
| Jogo aberto, critério original | 286 | 89 | +0,394 | +0,324 a +0,462 |
| Jogo aberto após recuperação | 140 | 50 | +0,180 | +0,134 a +0,226 |
| Jogo aberto sem entrada prévia observada | 118 | 57 | +0,122 | +0,072 a +0,172 |
| Todos os gols | 409 | 256 | +0,306 | +0,232 a +0,374 |

O filtro removeu 168 gols do Triângulo e 32 do Ofensivo. A vantagem permaneceu positiva em 19 dos 25 blocos, com dois empates e quatro saldos negativos. Os recortes se sobrepõem. A filtragem não recalcula como o restante da partida teria ocorrido com uma interrupção. Os placares e replays originais foram mantidos.

## Cores e posse inicial

Cada linha corresponde a 25 partidas. As contagens mostram primeiro o Triângulo e depois o Ofensivo.

| Cor do Triângulo | Primeiro a sair | Placar total | Jogo aberto | Sem entrada prévia observada |
|---|---|---:|---:|---:|
| Azul | Triângulo | 109 × 70 | 79 × 21 | 33 × 14 |
| Azul | Ofensivo | 92 × 61 | 54 × 26 | 17 × 18 |
| Amarelo | Triângulo | 97 × 62 | 68 × 23 | 37 × 12 |
| Amarelo | Ofensivo | 111 × 63 | 85 × 19 | 31 × 13 |

A vantagem pelo critério original apareceu nas quatro combinações. Com o filtro exploratório, o Triângulo azul com saída do Ofensivo ficou um gol atrás.

## Execução e auditoria

- Foram 500 minutos ativos, 3.750.000 ciclos de 8 ms e 375.000 quadros. A mediana dos percentis 95 de tempo do ciclo de decisão foi de 4,01 ms. O Webots rodou em Docker sem renderização, com até dez partidas em paralelo. O SSL Game Controller confirmou as transições da arbitragem local.
- Os dois lados usaram os pesos de `politica_ataque.json`. O algoritmo e os pesos ficaram congelados durante a execução. Todos os manifestos apontam para `60f4da0`, com alterações locais pendentes. A comparação manteve o mundo `laboratorio.wbt`. As alterações locais anteriores de streaming e câmera ficaram fora dos commits.
- As 25 sementes inéditas foram de 40001 a 64001 em passos de 1000. A maior rodada observada foi 85. Os intervalos de sementes usados nas reposições não se sobrepõem entre blocos. Os intervalos percentis usam 10 mil reamostragens dos 25 blocos completos, com semente 7391. A inferência cobre este adversário, estas condições de simulação e as variações provocadas pelas sementes.
- A primeira tentativa da semente 43001, jogo 3, encerrou com código 1 e JSONL vazio. O log não permitiu identificar a causa. O executor inicial interrompeu a fila após concluir 24 jogos. Alteramos apenas o tratamento de falhas e o registro da exceção no controlador, preservando a estratégia, a física e a arbitragem. Retomamos 76 casos, repetindo o que falhou com a mesma configuração. A tentativa vazia ficou localmente fora do painel. As 100 gravações válidas têm manifesto, resumo e JSONL no Git.
- Conferimos unicidade, placares, confirmações do árbitro, reposições, posições de disparo, ciclos, quadros, imagem e versão. Uma segunda execução da análise dos mesmos arquivos reproduziu os dois painéis. Passaram 66 testes do simulador, 42 do treinamento, os testes Node, a reprodução dos CSVs, o ensaio de domínio e a conferência da liga anterior.

## Assistir e reproduzir

No [visualizador único](../../simulador/webots/README.md), escolha **Liga → ofensivo × triangulo · 63001 · 4**. O Triângulo joga de amarelo e vence por 7 a 2. Volte a 1:08 para ver o gol aos 70,048 s após recuperação, sem entrada prévia observada na zona. Outro exemplo ocorre aos 101,424 s. Para comparar, o gol aos 176,208 s teve sete amostras dentro da zona antes do disparo. [Replay e resumo](../../execucoes/partida-liga-triangulo-4-20270102T150431145232Z/). O Chromium reconheceu os 100 novos jogos e reproduziu o primeiro exemplo no arquivo gerado, servido em loopback.

```bash
python3 -m simulador.webots.visualizar
python3 -m simulador.webots.campeonato --politica triangulo --conferir
python3 -m simulador.webots.diagnostico --liga triangulo --conferir
python3 -m simulador.webots.campeonato --politica triangulo --lote replica_01 --processos 10
```

Os comandos de conferência leem os registros existentes. Apenas o último inicia novas simulações com as mesmas sementes em um lote separado.

## Decisão

Manter o Ofensivo como padrão por enquanto. A prioridade é testar frenagem antes da zona de exclusão, registrar a trajetória em cada ciclo e repetir o confronto com a restrição aplicada durante o jogo. Depois, comparar contra outros adversários e testar a recepção sob pressão. A vantagem ofensiva medida não basta para validar o comportamento fora do simulador.
