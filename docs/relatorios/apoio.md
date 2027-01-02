# Passes preditivos e jogo coletivo no Webots

2 de janeiro de 2027 · Simulação · [Protocolo](../validacao/APOIO.md) · [Diagnóstico por equipe](../validacao/diagnostico.json)

**O Ofensivo permanece como referência.** O passe lento piorou o ataque em 100 partidas. O Triângulo com o ator anterior foi a alternativa mais promissora nos pilotos. Foram quatro vitórias, quatro empates e quatro gols em jogo aberto contra zero do adversário. São apenas duas sementes. Nenhuma das novas políticas atingiu as três metas iniciais.

## O que testamos

Na [bateria anterior](jogo_aberto.md), o alvo lateral de coordenadas absolutas (0,45, 2,65) recebeu apenas 3 de 80 passes do Corredor. Houve 72 tiros de meta adversários. A velocidade era fixa em 4,5 m/s. A hipótese era que a recepção melhoraria se o passador considerasse a posição futura do companheiro, o tempo de frenagem e o risco de interceptação.

A [liga](../validacao/liga-apoio.json) usou 25 sementes e quatro combinações de cor e saída por semente. Cada jogo durou 300 s ativos. Os [pilotos Ritmo](../validacao/pilotos-ritmo.json) e [Triângulo](../validacao/pilotos-triangulo.json) duraram 120 s. No total foram 548 minutos ativos em 124 partidas. Um teste de inicialização de 45 s ficou fora da análise.

| Candidata contra Ofensivo | Jogos | Vitórias / empates / derrotas | Placar agregado | Gols em jogo aberto | Passes recebidos | Infrações por 120 s |
|---|---:|---:|---:|---:|---:|---:|
| Apoio | 100 | 3 / 7 / 90 | 113 × 468 | 53 × 174 | 344/3.237 (10,6%) | 1,49 |
| Ritmo | 4 | 1 / 0 / 3 | 3 × 6 | 1 × 1 | 5/7 (71,4%) | 0,75 |
| Ritmo RL | 4 | 1 / 0 / 3 | 5 × 6 | 1 × 1 | 5/7 (71,4%) | 0,75 |
| Triângulo | 8 | 4 / 4 / 0 | 9 × 5 | 4 × 0 | 12/19 (63,2%) | 1,00 |
| Triângulo RL | 8 | 4 / 4 / 0 | 7 × 3 | 3 × 0 | 14/21 (66,7%) | 0,88 |

Cada placar traz a candidata primeiro. Os passes e infrações são da candidata. Compare os dois lados dentro da mesma linha. A liga não compartilha sementes nem duração com os pilotos. As versões RL compartilham a tática e as sementes da respectiva variante sem sufixo, mas usam pesos novos.

Na liga, Apoio fez 0,106 gol em jogo aberto por minuto contra 0,348 do Ofensivo. A diferença foi −0,242, com intervalo de 95% de −0,288 a −0,196, por 10 mil reamostragens dos 25 blocos de quatro jogos. A referência completou 611/784 passes (77,9%) e teve 3,51 infrações por 120 s. O Triângulo chegou a 0,25 gol aberto por minuto no piloto. As metas eram 0,60 gol aberto por minuto, 75% de passes recebidos e até 0,75 infração por 120 s.

O [classificador](../../simulador/webots/jogo_aberto.py) exige domínio de outro jogador após o primeiro toque e chute da equipe que marcou. Inclui cobrança com passe recebido. Exigindo também domínio adversário no lance, o placar da liga fica em 34 × 155. O árbitro local identifica saídas, gols, toque duplo, condução longa e bola parada. O SSL Game Controller confirma as transições. A auditoria cobre os comandos, os quadros, os ciclos, o placar e a posição no disparo. Outras violações ao longo da trajetória podem passar despercebidas. A mediana dos percentis 95 do ciclo de decisão foi 4,24 ms sob carga.

## O que falhou e como corrigimos

- **Apoio.** O [planejador](../../simulador/webots/apoio.py) calcula a velocidade inicial pela raiz de v_final² + 2ad, com desaceleração de 0,6 m/s², chegada desejada de 1,65 m/s e duração de voo limitada a 1,25 s. Projeta a parada do aliado com frenagem de 6 m/s², testa uma corrida curta e rejeita alvos inalcançáveis ou cobertos. O passe lento deu tempo aos adversários. Em 1.771 tentativas, o domínio seguinte foi do rival. A equipe tentou mais de quatro vezes o número de passes do Ofensivo e chutou apenas 115 vezes em jogo aberto contra 847.
- **Ritmo.** A velocidade desejada de chegada subiu para 3,8 m/s, limitada a 4,5 m/s no disparo. O teste do segmento foi complementado por dez amostras de alcance defensivo, com reação de 140 ms e velocidade máxima de 1,65 m/s. O passador inicia a corrida para a devolução durante o voo. O piloto teve poucos passes. Como as regras de seleção e a velocidade mudaram juntas, o resultado não isola o efeito de cada uma.
- **Triângulo.** A equipe oferece dois apoios perto da área e admite passe para trás na ponta. Quando o caminho está livre e a condução está abaixo de 38 cm, o atacante pode se aproximar antes do chute. O [posicionamento](../../simulador/webots/partida_arbitrada.py) minimiza o deslocamento dos quatro companheiros de linha entre as funções. Os alvos ofensivos buscam espaço lateral e dois jogadores fazem a cobertura. Após recuperar a bola há uma janela de dois segundos para alongar a corrida de ataque.
- **Tabelas.** O [teste isolado](../../simulador/webots/test_apoio.py) verifica a escolha do passe, a preferência pela devolução após uma recepção presumida e o cancelamento se o rival bloqueia o caminho. Nenhuma candidata completou dois passes de ida e volta em partida. O Ofensivo completou 11 na liga. O teste cobre a decisão e não comprova a execução sob pressão.

O [controle do simulador](../../simulador/webots/jogo.py) mantém a exigência de 200 ms de domínio e o veto ao disparo do jogador de linha dentro da área. Nenhuma interface de visão ou de controle externo foi implementada.

## Dois treinos na RTX 5060

A [medição anterior](../validacao/MAPPO.md) encontrou ganho de 4,86× na GPU contra oito threads de CPU. Cada bateria executou três sementes, 200 atualizações, 4.096 ambientes e 20 decisões por ambiente. Foram 49.152.000 passos por bateria, 98.304.000 no total. Os tempos acumulados das atualizações foram 135,75 s e 150,92 s com Webots em paralelo.

O [treinador MAPPO](../../treinamento/mappo/treinar.py) começa com adversário programado e inclui progressivamente formações em diagonal e transição. Depois mistura estratégias programadas, atores Ofensivo e Coletivo congelados e cópias do próprio ator a cada dez atualizações. Em cada bateria, 47 das 600 atualizações usaram um dos dois rivais históricos externos. A [arena](../../treinamento/mappo/arena.py) varia o atrito em até 25%, a potência em até 8% e fornece a observação anterior às duas equipes em até 15% das decisões. Cada decisão tem duração variável. O crítico vê o estado atual.

O bônus de gol assistido caiu de 0,65 para 0,10 e o de progressão de 0,10 para 0,035. Há crédito único por posse para chance criada, considerando avanço, distância ao gol, centralidade e espaço. Perder a bola sem chutar gera penalidade adicional de 0,055. Os dois treinos partem de Ofensivo e compartilham sementes. A única mudança entre eles foi a velocidade de chegada durante o treino.

### Arena 3 × 3, ruptura e inversão

Cada linha tem 24.576 episódios contra pressão e misto. Os pesos são avaliados com a mesma física nominal. A referência é compartilhada.

| Pesos | Vitórias | Gols | Sofridos | Recebidos / tentados |
|---|---:|---:|---:|---:|
| Ofensivo | 15.056 | 28.364 | 10.006 | 28.262 / 32.926 |
| [Lento](../../execucoes/mappo-apoio-20270102T045213047987Z/avaliacao.json) | 14.978 | 25.545 | 10.333 | 10.404 / 11.919 |
| [Rápido](../../execucoes/mappo-ritmo-20270102T045906519992Z/avaliacao.json) | 15.695 | 25.269 | 8.098 | 11.772 / 14.113 |

O rápido teve 639 vitórias adicionais, sofreu 1.908 gols a menos e marcou 3.095 a menos. As diferenças de saldo diante do Ofensivo foram −1.564, +337 e +40 nas sementes 601, 602 e 603. Os pilotos usaram a semente 601 definida antes da avaliação. Ritmo RL recebeu os pesos lentos, Triângulo RL recebeu os rápidos.

### Generalização

O [painel separado](../validacao/robustez.json) usa alas e estreito contra marcação e bloco, com 24.576 episódios por condição e política. A condição perturbada combina passe rápido, atraso e variação de potência e atrito. Comparar políticas dentro de cada condição. Os episódios compartilham três atores por linha.

| Pesos | Vitórias nominais | Gols nominais | Vitórias com perturbações | Gols com perturbações | Sofridos com perturbações |
|---|---:|---:|---:|---:|---:|
| Ofensivo | 10.932 | 17.740 | 10.883 | 17.232 | 9.144 |
| Lento | 12.376 | 20.299 | 12.439 | 20.322 | 8.281 |
| Rápido | 12.730 | 18.134 | 12.482 | 18.026 | 6.559 |

O ranking varia com a formação e o adversário. No Webots o ator sugere a ação do portador. Na arena reduzida o ator compartilhado controla três jogadores. A diferença limita a transferência dos resultados.

## Visualizador e xG

Execute `python3 -m simulador.webots.visualizar` e abra o HTML indicado. Em **Jogo aberto**, selecione **ofensivo × triangulo · 32001 · 4** e clique em **Gol em jogo aberto**. O Triângulo joga de amarelo, marca em jogo aberto aos 64,488 e 115,504 s e vence por 3 a 2. Em **Liga** ficam as 100 partidas de cinco minutos.

O [visualizador único](../../simulador/webots/README.md) mostra ocupação por células de 30 cm, sem goleiros, linhas até o alvo planejado de cada passe e chutes com expectativa de gol. Os mapas cobrem o jogo inteiro. O menu de perdas classifica o desfecho observável seguinte, inclusive interrupções e recuperações. A primeira implementação enviava todos os quadros de uma vez. No servidor, os jogos longos agora carregam sob demanda. O HTML autônomo incorpora os quadros compactados.

O [modelo de xG](../validacao/xg.json) estima gol direto antes da próxima posse ou interrupção. Uma regressão logística regularizada usa distância, abertura da meta, afastamento do goleiro e posição lateral. Nenhum quadro posterior ao chute entra nas variáveis. Foram 608 chutes antigos para ajuste e 127 nas sementes reservadas 11101 e 12101. O erro de Brier foi 0,0345 contra 0,0999 para a taxa fixa do treino. A estimativa é experimental e vale para este simulador. A soma das probabilidades exclui gols sem chute identificado.

## Como conferir

Os manifestos registram mudanças locais prévias e seis commits de base ao longo da liga. A regra de Apoio foi mantida durante a inclusão dos pilotos. Os arquivos JSONL, manifestos e resumos estão no Git. Os logs locais do Docker ficaram fora. A reanálise confere os registros sem repetir o Webots. Para uma nova bateria, use o [protocolo](../validacao/APOIO.md) com `--lote repeticao_01`. O executor reutiliza casos finalizados e protege os painéis existentes de sobrescrita.

```bash
python3 -m simulador.webots.campeonato --conferir
python3 -m simulador.webots.campeonato --pilotos ritmo --conferir
python3 -m simulador.webots.campeonato --pilotos triangulo --conferir
python3 -m simulador.webots.diagnostico --conferir
python3 -m simulador.webots.analise
.venv/bin/python -m treinamento.mappo.continuar_ataque --conferir execucoes/mappo-apoio-20270102T045213047987Z
.venv/bin/python -m treinamento.mappo.continuar_ataque --conferir execucoes/mappo-ritmo-20270102T045906519992Z
.venv/bin/python -m treinamento.mappo.robustez --conferir
python3 -m unittest discover -s simulador/webots
.venv/bin/python -m unittest discover -s treinamento
npm test
npm run verificar
npm run experimento:dominio
```

Para repetir os treinos na GPU use `.venv/bin/python -m treinamento.mappo.continuar_ataque --apoio` e depois `.venv/bin/python -m treinamento.mappo.continuar_ataque --ritmo`. Os pesos novos ficam em diretórios exclusivos. Os atores usados nas partidas permanecem congelados.

Passaram 62 testes do simulador e 42 do treinamento, testes Node, reprodução dos CSVs e ensaio sintético de domínio. A reavaliação CUDA reproduziu os dois painéis com amostras e o painel de generalização. O Chromium abriu as oito fontes, os três mapas, a navegação para perdas e o salto ao gol. O arquivo autônomo foi testado via HTTP em loopback porque o navegador automatizado bloqueou file://.

## Próxima decisão

Validar o Triângulo com 25 sementes novas e jogos de cinco minutos antes de promover a tática. Separar, em ensaios pareados, o efeito da corrida de apoio, da velocidade do passe e do critério de chute. Medir o tempo entre o passe e o retorno do passador à linha livre para explicar por que as tabelas não se completaram.
