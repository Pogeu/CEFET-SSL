# SSL Game Controller em simulação isolada

## Objetivo e alcance

Permitir que um controlador Python consuma os comandos do software oficial da liga e sincronize a simulação com o placar devolvido. O [SSL Game Controller](https://github.com/RoboCup-SSL/ssl-game-controller#integration-into-your-framework) oferece o modo CI por TCP para simulação controlada. O ensaio verifica o intercâmbio de mensagens com o binário oficial. A detecção de gol é responsabilidade do Supervisor ou, no ensaio de integração, do evento gravado no replay. O GC recebe essa indicação, processa a proposta, incrementa o placar e interrompe o jogo. Não há AutoRef independente, validação de todas as infrações ou certificação de uma partida oficial.

## Implementação

O [cliente](../../simulador/webots/arbitro.py) usa a biblioteca padrão do Python, inclusive dentro da imagem do Webots. Usa o contêiner oficial do SSL Game Controller com imagem fixada pelo digest `sha256:18c6b1b47fe994bdd80dd1f3b24e654a557974e46567b64d972ca40e8e8f13e2`, modo CI e interface gráfica desabilitada. O contêiner nasce com `--network=none`. Somente o cliente da mesma simulação compartilha esse espaço de rede. O endereço do árbitro é `127.0.0.1:10009` nesse espaço. Não há portas publicadas. O [arquivo de configuração](../../simulador/webots/arbitragem/ci.yaml) desabilita a difusão UDP. O lançamento encerra o contêiner dedicado mesmo quando o cliente falha.

O [protocolo CI oficial](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/ci/ssl_gc_ci.proto) usa Protobuf com prefixo varint de comprimento. Apenas os campos utilizados são implementados no cliente local. A implementação diferencia os tipos numéricos de comando de entrada e saída. Campos desconhecidos dos tipos usuais são ignorados. O cliente recusa respostas truncadas, tamanhos acima de 1 MiB, comandos desconhecidos, coordenadas não finitas e relógio sem avanço.

| Mensagem | Campos utilizados | Fonte |
|---|---|---|
| CiInput | Instante em ns, tracker, alterações e configuração, geometria | [ssl_gc_ci.proto](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/ci/ssl_gc_ci.proto) |
| TrackedFrame | Número crescente, segundos, posições em m, cor e ID de 0 a 5 | [ssl_vision_detection_tracked.proto](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/tracker/ssl_vision_detection_tracked.proto) |
| SSL_GeometryData | Campo de 9.000 × 6.000 mm, gol de 1.000 mm, área de 1.000 × 2.000 mm, marca de pênalti a 6.000 mm, raio da bola de 21,5 mm | [Geometria](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/vision/ssl_vision_geometry.proto) e [regulamento SSL](https://robocup-ssl.github.io/ssl-rules/sslrules.html) |
| Input.change | Mudança do comando com tipo e equipe, criação de evento observado e divisão B com seis robôs por time | [Mudanças](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/statemachine/ssl_gc_change.proto) e [tipos do jogo](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/state/ssl_gc_state.proto) |
| GameEvent | Tipo GOAL, nome da origem, equipe e local de entrada da bola | [Evento](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/state/ssl_gc_game_event.proto) e [tratamento de propostas](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/internal/app/engine/process_proposals.go) |
| CiOutput.referee_msg | Comando oficial, contador, placar dos dois times e instante de emissão | [ssl_gc_referee_message.proto](https://github.com/RoboCup-SSL/ssl-game-controller/blob/d7bc05a67ae95ad8d3440944bf1a1f3eed702159/proto/state/ssl_gc_referee_message.proto) |

A mesma conexão pode produzir várias respostas por observação. O campo `packet_timestamp` de saída usa o relógio de parede nessa imagem. Para ordenar a simulação usamos o relógio explicitamente enviado pelo cliente e o contador de comandos do árbitro. A leitura espera o comando solicitado e recolhe respostas adicionais já emitidas. Uma nova ordem ou a inicialização usa uma janela de silêncio de 1 ms. Os passos seguintes usam 0,2 ms. Essa janela local evita acumular respostas, mas não demonstra sincronismo perfeito de duas máquinas. O teste fica restrito ao loopback compartilhado.

### Contrato para o Supervisor

- No host, abrir `with controller_container() as name` e iniciar o cliente da mesma partida com `--network container:<name>`. O GC é dedicado a essa execução.
- Dentro do contêiner cliente, criar `ref = RefereeClient()`. Chamar `state = ref.step(t, ball, robots, command)`. O tempo t é dado em segundos simulados crescentes. A bola usa (x, y). Robôs são um dicionário de (cor, id) para (x, y) ou (x, y, orientação em radianos). As cores são `blue` e `yellow`. Sem orientação explícita, o teste usa 0 ou π conforme a cor, uma aproximação.
- Uma ordem explícita é enviada uma vez. Nos passos seguintes usar `command=None`. Fechar com `ref.close()` no final, inclusive após falha. Erros de protocolo ou de conexão devem interromper o ensaio.
- `state.playing` indica que a ordem admite retomada, com as restrições de cada lance ainda sob responsabilidade do controlador. HALT, STOP, preparação, tempo técnico e colocação da bola têm esse sinal falso. NORMAL_START herda a equipe da preparação. Em tiro livre, a equipe do reinício vem do próprio comando. O campo `restart_team` descreve a ordem recebida. Um controlador ainda precisa verificar o movimento da bola para encerrar restrições de reinício.
- `GOAL_BLUE` e `GOAL_YELLOW` na API local enviam um evento de jogo. Os comandos legados de gol do protocolo não são usados para determinar o placar. O GC está configurado para aceitar propostas de gol do ensaio e sem continuação automática. Congele o lance durante a confirmação, continue avançando o relógio e aguarde STOP e incremento de `state.blue` ou `state.yellow`. Depois prepare a saída do adversário. Enviar repetidamente o mesmo evento pode duplicar o gol.

## Verificação e falhas

```bash
python3 -m unittest simulador.webots.test_arbitro
python3 -m simulador.webots.arbitro_experimento
```

O primeiro comando executa oito testes sem Docker. O segundo exige Docker com a imagem do GC e a do Webots R2027a. Ele inicia o Game Controller e usa o Python da imagem Webots para [reproduzir posições e consultar o árbitro](../../simulador/webots/arbitro_experimento.py). Nenhum cliente externo é necessário. Usa os 142 quadros anteriores ao primeiro gol do [replay da V0.5.1](../../execucoes/duelos-20270101T021806577017Z/ativo-+0.0-blue-blue/replay.json), depois os mesmos quadros girados 180° com cores trocadas. A geometria comunicada ao GC é a da divisão B. Os corpos físicos desse replay pertencem ao modelo anterior. A rotação testa a simetria da troca de equipe. As observações são gravadas, e esse ensaio não recalcula a física.

O [registro produzido](../../execucoes/arbitragem-20270101T170430048227Z/resultado.json) contém 422 chamadas, 33,824 s simulados e p95 de 557,05 µs para a chamada de cliente, incluindo espera local. Esse valor depende da carga da máquina. O GC respondeu a HALT, STOP, preparação das duas saídas, NORMAL_START, DIRECT_FREE_YELLOW e FORCE_START. Em ambas as direções o placar mudou após 63 passos de 16 ms, ou 1.008 ms simulados. O placar final foi 1 a 1 com HALT confirmado.

A primeira versão consumia uma resposta por chamada. As respostas se acumulavam e o cliente aplicava estados atrasados. Corrigimos a leitura de várias respostas e a confirmação de comando. A primeira proposta de gol ficou pendente durante a janela de votação. Ajustamos a política de aceitação do ensaio e passamos a verificar a efetiva mudança do placar enquanto o relógio avança. O teste falha se não houver confirmação em dois segundos simulados. O endereço de difusão inicialmente apontava para uma porta UDP local sem leitor e gerou erros de conexão. O arquivo YAML removeu a difusão.

A próxima etapa para arbitragem independente é conectar um AutoRef à mesma simulação, fornecer rastreamento completo e comparar suas decisões com os eventos do Supervisor. O placar atual permite testar comunicação e reinício. Não comprova que o juiz detectaria um gol ilegal, invasão de área ou toque duplo.
