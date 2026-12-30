# CEFET | SSL 0.2 • Da prancheta ao campo simulado

## Experimento 2 — Reconstruir três lances
Objetivo inicial de observar imagens. O YouTube não forneceu quadros e a tentativa de listar os vídeos brutos da liga exigiu autenticação. Alternativa que funcionou — usar a [coleção oficial](https://ssl.robocup.org/collected-data/) e o [espelho TIGERs](https://download.tigers-mannheim.de/gamelogs/). O arquivo contém posições medidas. Não inclui a intenção das equipes. Não atribuí cores aos nomes.

Fonte [The Bots × ITAndroids, eliminatória da Divisão B, 20/07/2025](https://seafile.tigers-mannheim.de/d/e85851d9bc9944bf95bb/files/?p=/gamelogs/2025/robocup/div-b/2025-07-20_14-31_ELIMINATION_PHASE_The_Bots-vs-ITAndroids.log.gz&dl=1). Primeiros 10.000.000 bytes do gzip. Em Node 24, executar `npm ci`, depois `node recortes.js partida.log.gz 12 18 126` sobre esse prefixo e abrir replay.html. O leitor aceita o último bloco incompleto e aproveita apenas mensagens completas tipo 2. Primeiro candidato de bola, amostras separadas por no mínimo 45 ms, robôs vistos nos últimos 150 ms. Possíveis falsas detecções e oclusões. Os tempos são relativos ao arquivo.

| Trecho | Observação | Hipótese para treino |
|---|---|---|
| 12–18 s | A bola passa do centro a y≈2,06 m aos 16,06 s e volta rumo ao lado oposto perto do amarelo 5. | Quando a direção mudar, recalcular imediatamente o ponto de encontro. |
| 18–24 s | Aos 20,12 s o azul 3 está a cerca de 13 cm da bola. Aos 21,64 s o amarelo 4 está a cerca de 11 cm. | Manter um defensor no centro enquanto o primeiro disputa a lateral. |
| 126–132 s | Entre 127,02 e 130,56 s a bola vai de aproximadamente (−1,88, −1,02) a (2,73, 3,05) m. | Antecipar a diagonal e descartar alvos fora do campo. |

## Experimento 3 — Onde a bola estará?
Rodar `node medir.js`. Comparar a posição atual com extrapolação linear estimada pelos dois extremos de três amostras. Medir distância à detecção seguinte entre 240 e 300 ms à frente. Filtrar intervalos iniciais acima de 150 ms e velocidades fora de 0,4–7 m/s.

| Recorte | Pares | Erro médio sem previsão | Com previsão |
|---|---:|---:|---:|
| Inversão | 60 | 36,6 cm | 7,3 cm |
| Lateral | 53 | 17,0 cm | 2,4 cm |
| Diagonal | 79 | 49,9 cm | 9,2 cm |

A extrapolação acompanha o deslocamento em trechos retilíneos. Mudanças bruscas e desaceleração invalidam a hipótese. Amostras sobrepostas, três recortes escolhidos do mesmo jogo. A avaliação é de posição, sem inferir taxa de defesa ou causalidade. Em prever.js o jogador de linha busca o primeiro ponto alcançável a 1,6 m/s em passos de 50 ms até 1 s. A ponte usa janela de pelo menos 50 ms e proximidade de 35 cm para voltar à abordagem direta. Essa variante em tempo real ainda precisa de comparação controlada.

## Experimento 4 — grSim
Objetivo de fechar o ciclo visão → decisão → atuação → visão. Usamos [SSL-Vision](https://github.com/RoboCup-SSL/ssl-vision/blob/master/src/shared/proto/messages_robocup_ssl_detection.proto) e [SSL Simulation Protocol](https://github.com/RoboCup-SSL/ssl-simulation-protocol/blob/master/proto/ssl_simulation_robot_control.proto), esquemas originais incluídos. Conversão mm para m, velocidades no referencial do robô, aproximação atrás da bola, limitação de velocidade e afastamento local de obstáculos. Chute condicionado a distância e alinhamento geométricos.

Sem grSim instalado, usamos a imagem Docker oficial robocupssl/grsim@sha256:6e366017049ff822d98ce0cbeff04612cd2f95fc08a1185ae8d247eeda808389. Para reproduzir com Docker em Linux, a partir do diretório extraído, após npm ci, use dois terminais.

    docker run --rm --name ssl-teste robocupssl/grsim@sha256:6e366017049ff822d98ce0cbeff04612cd2f95fc08a1185ae8d247eeda808389
    docker run --rm -it --network container:ssl-teste -v "$PWD:/app:ro" -w /app node:24 node ponte.js --jogar

Aqui executamos o Node 24 dentro do próprio contêiner grSim. Com grSim nativo no mesmo computador basta `node ponte.js` para observar ou `node ponte.js --jogar` para comandar. Ctrl+C solicita parada. Visão multicast 224.5.23.2 porta 10020, variável VISAO para trocar a porta. Azul em localhost UDP 10301. Sem visão completa recente a ponte envia zeros. Frequência pretendida de 50 Hz.

Resultado do segundo ensaio de 6 s em ensaio.jsonl, uma linha a cada 25 ciclos [decisão, ativo, bola, azuis]. O 3 se aproximou do centro, escolheu passar ao 2, que depois escolheu o 3. A bola passou de (0,0) para cerca de (1,44,0,65) m. Movimento confirmado, intenção de passe registrada, sem confirmação de recepção por sensor. Amarelos sem controlador adversário. Os 19 testes locais passam com `node teste.js && node validar.js`. O Chromium reproduziu e pausou os três recortes.

## Limites e próximo ensaio
A ponte assume treino contínuo RUN, azuis 0–5, no mínimo seis amarelos visíveis, ataque para +x e campo tático de 9 × 6 m. O replay aceita outros IDs e quantidades. Não lê árbitro, geometria ou estado físico do driblador. Não garante ausência de colisão, respeito às áreas ao longo da trajetória ou limite de aceleração. Só usar no simulador. Próximo teste proposto — comparar previsão ligada e desligada em 30 diagonais idênticas por configuração com adversário ativo, registrar recuperação antes da lateral, tempo e contatos. Depois integrar árbitro e reinícios.
