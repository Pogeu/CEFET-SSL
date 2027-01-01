# V0.5.1 · Como separar melhora tática de efeito do simulador

1º de janeiro de 2027 · Exclusivamente em simulação e análise de dados. A política padrão e a publicação do site permanecem inalteradas.

[Revisão e fontes](../validacao/ESTADO_DA_ARTE.md) · [Protocolo dos duelos](../validacao/PROTOCOLO.md) · [Resultados automáticos](../../execucoes/duelos-20270101T021806577017Z/relatorio.md) · [CSV](../../execucoes/duelos-20270101T021806577017Z/duelos.csv) · [Protocolo de calibração](../validacao/PROTOCOLO_GPU.md)

## Decisão

O planejador merece uma bateria mais difícil. Mantê-lo como opção experimental. Nos confrontos com defesa ativa marcou 10 gols e sofreu 6 em cada perfil. No ambiente anterior empatou em 7 a 7. O tamanho e a repetição das formações ainda impedem concluir que a equipe vence de forma consistente. O primeiro trabalho de engenharia é corrigir as condições do teste de defesa e de domínio. A calibração por GPU foi rápida, mas o ajuste perdeu para a previsão linear no trecho posterior do log real.

## 1. Por que refazer a avaliação

A [comparação da V0.5](planejador.md) rodava uma política contra si mesma e depois a outra contra si mesma. Cada partida tinha 30 s. O contador de passes avançava no comando. Corrigimos o relatório ao reconstruir o primeiro evento que encerra cada tentativa, conservando os dados históricos.

| Registro | Chutes → gols | Gols em menos de 350 ms | Mediana até gol | Passes tentados → outro aliado |
|---|---:|---:|---:|---:|
| [Heurística × ela mesma](../../execucoes/webots-20261231T034355Z/replay.json) | 4 → 4 | 4 | 216 ms | 2 → 2 |
| [Planejador × ele mesmo](../../execucoes/webots-20261231T034403Z/replay.json) | 3 → 3 | 2 | 272 ms | 12 → 11 |
| [Treinada × ela mesma](../../execucoes/webots-20261231T234812Z/eventos.jsonl) | 89 → 89 | 89 | 208 ms | 0 → 0 |

- Na rodada 3 do planejador, Azul #4 passou aos 26,656 s e readquiriu a posse 80 ms depois. Contá-lo como passe completo inflava a taxa.
- O [registro longo](../../execucoes/webots-20261231T234812Z/metricas.json) termina com o fechamento do Webots aos 595,536 s, 45 a 44 e 90 rodadas iniciadas. Conferimos os 268 eventos exportados contra o replay local. Todos os gols ocorreram de 208 a 224 ms após o comando de chute. O relógio inclui o intervalo até o Supervisor aplicar a velocidade no passo seguinte.
- Encontramos uma trava de 350 ms após cada chute. Ela zerava comandos de velocidade dos robôs automáticos enquanto impedia nova aquisição de posse. A janela cobria todos os 89 gols. Esse padrão justifica investigar a defesa antes de treinar o ataque com o placar como recompensa. A telemetria antiga não registrava comandos do goleiro. A auditoria mostra `null` quando o campo está ausente.

## 2. Confronto direto e ablações

Fixamos o [protocolo](../validacao/PROTOCOLO.md) em `10bbafb` antes da bateria. O [executor Python](../../simulador/webots/bateria.py) passa a configuração por episódio ao [Supervisor](../../simulador/webots/controllers/partida/partida.py). Os testes usam Webots R2027a em Docker, passo de 16 ms, sem rede no contêiner e com o projeto somente leitura, exceto a pasta de saída própria de cada caso. A [imagem e as condições](../../execucoes/duelos-20270101T021806577017Z/manifesto.json) ficam no manifesto. Para manter a trajetória idêntica ao legado, o modo antigo continua disponível. Os perfis experimentais são restritos à bateria.

Executamos 36 confrontos diretos e 3 controles, em três processos concorrentes. Cada episódio durou 16 s simulados, total de 624 s. Posições laterais iniciais 0 e ±0,8 m, com cor do planejador e saída alternadas. Após gol, pausa de 0,7 s e saída de quem sofreu o gol. A [auditoria](../../simulador/webots/auditoria.py) recusaria casos faltantes, placar divergente, contadores incompatíveis, duração ou série temporal truncada. Conferiu os 39 replays e as 78 linhas de equipe. São 52 gols incluindo os controles.

| Perfil | Gols planejador × heurística | V / E / D do planejador | Saldo com saída própria | Saldo com saída adversária | Gols / chutes do planejador | Gols / chutes da heurística |
|---|---:|---:|---:|---:|---:|---:|
| Legado, trava geral e 8 m/s | 7 × 7 | 3 / 5 / 4 | +4 | −4 | 7/7 | 7/9 |
| Ativo, só aquisição travada e 8 m/s | 10 × 6 | 4 / 7 / 1 | +4 | 0 | 10/10 | 6/10 |
| Limitado, só aquisição travada e 6,5 m/s | 10 × 6 | 4 / 7 / 1 | +3 | +1 | 10/11 | 6/11 |

A troca de saída altera o sinal do saldo legado. No limitado a vantagem concentra-se na formação +0,8 m, com +3 gols em quatro jogos. O saldo foi zero na formação −0,8 m. Um chute do planejador aos 15,952 s no [caso central amarelo](../../execucoes/duelos-20270101T021806577017Z/limitado-+0.0-yellow-yellow/replay.json) ficou sem desfecho. Manter no denominador torna visível o efeito de cortar partidas tão cedo.

**Como ler o passe.** Primeiro evento de posse por outro aliado na mesma rodada é recepção operacional. A posse é atribuída pelo Supervisor ao jogador mais próximo a até 17 cm se a velocidade da bola for menor que 3,8 m/s e a trava tiver acabado. Falta demonstrar contato frontal e controle sustentado. O evento de lançamento `pass` usa IDs de jogador e destinatário de 1 a 6. O campo interno `planner_decision.receiver_id` mantém o índice da estratégia de 0 a 5. A auditoria usa o evento de lançamento. A heurística não declara o destinatário.

| Perfil | Recebidos / tentados pelo planejador | No destinatário indicado | Próprio passador | Interceptados | Sem desfecho | Recebidos / tentados pela heurística |
|---|---:|---:|---:|---:|---:|---:|
| Legado | 69/82 | 64/82 | 4 | 8 | 1 | 7/22 |
| Ativo | 62/76 | 58/76 | 5 | 9 | 0 | 6/22 |
| Limitado | 62/77 | 59/77 | 6 | 8 | 1 | 6/21 |

No limitado, 80,5% foram atribuídos a outro aliado, 76,6% ao destinatário indicado. O planejador circula a bola com mais frequência. Para saber se o passe agrega valor, medir progressão, oportunidade de chute e perda no ataque seguinte sob pressão.

### O que a defesa revelou

| Controle treinada × treinada | Chutes com comando ao goleiro / chutes | Comandos de movimento | Gols | Mediana |
|---|---:|---:|---:|---:|
| Legado | 0/2 | 0 | 2 | 208 ms |
| Ativo | 2/2 | 24 | 2 | 208 ms |
| Limitado | 2/2 | 32 | 2 | 272 ms |

O contador registra ordem não nula ao goleiro adversário durante a trava, após aplicar o chute e antes da linha de gol. O controle comprova que a intervenção permite reagir. A conversão ainda foi total. Nos duelos ativos, quatro chutes da heurística foram seguidos por aquisição de posse do adversário aos 352 ms. Apenas uma dessas posses foi do goleiro. Sem sensor de contato não atribuímos as outras a defesas. Como a intervenção liberou toda a equipe, o ganho de saldo não pode ser atribuído isoladamente ao goleiro.

**Falha reproduzível na lateral.** Em sete dos dez gols do planejador no limitado, o chute saiu de |y| próximo de 2,62 m e entrou em 528 ms sem comando de movimento do goleiro nos primeiros 350 ms. No [exemplo com saída azul](../../execucoes/duelos-20270101T021806577017Z/limitado-+0.8-blue-blue/replay.json), o chute sai aos 4,800 s de (3,928, 2,613). De 4,832 a 5,168 s, o goleiro amarelo permanece em (4,064, 0,421). A heurística segue a bola até y = 0,44. A diferença de 19 mm para o alvo fica dentro da zona de parada de 25 mm. O gol é registrado aos 5,328 s. Esse caso sugere testar projeção no plano de interceptação e cobertura em profundidade, com o mesmo chute contra diferentes goleiros.

### Custo do controlador

Amostramos a execução de `Match.step` em relógio de parede, incluindo as duas políticas, chamadas ao Supervisor, pausa pós-gol e registro de eventos. Excluímos o avanço físico `supervisor.step` e a gravação final. São 999 amostras por episódio antes da saída aos 16 s. Percentis por posto, sem duplicar o tempo nas duas linhas de equipe.

| Grupo | Ciclos | p50 | p95 | p99 | Acima de 16 ms |
|---|---:|---:|---:|---:|---:|
| Duelos, 3 em paralelo | 35.964 | 14,868 ms | 27,653 ms | 32,745 ms | 16.585 |
| Controles, mesma bateria | 2.997 | 3,455 ms | 8,991 ms | 12,882 ms | 6 |
| Duelos, recorte ativo centro azul com saída azul | 999 | 18,972 ms | 31,930 ms | 37,574 ms | 645 |
| [Mesmo caso repetido isoladamente](../../execucoes/repeticao-20270101T023117742879Z/ativo-+0.0-blue-blue/replay.json) | 999 | 10,204 ms | 16,680 ms | 18,487 ms | 89 |
| [Segunda repetição isolada com a opção de linha de comando](../../execucoes/repeticao-20270101T164426518952Z/ativo-+0.0-blue-blue/replay.json) | 999 | 10,070 ms | 16,196 ms | 18,081 ms | 69 |

Nas duas repetições isoladas, o JSON do replay coincidiu em todos os campos exceto `step_us`, inclusive trajetórias, eventos e placar de 1 a 0. A concorrência afeta a comparação do custo. Nos duelos, 46,1% dos ciclos excederam 16 ms em paralelo. Em um caso isolado ainda houve p95 ligeiramente acima do passo. Esse orçamento é uma referência de tempo real. A simulação em passos sincronizados espera o controlador. Não inferir perda de quadros da visão nem atribuir todo o tempo ao planejador. Próxima medição deve separar transferências de estado, decisão, apoio e marcação, em ordem de execução alternada.

## 3. Previsão fora dos recortes de desenvolvimento

O [arquivo original](../../dados/The-Bots-ITAndroids.prefixo.gz) é o prefixo de 10.000.000 bytes de um [jogo da Divisão B, The Bots × ITAndroids, 20/07/2025](https://seafile.tigers-mannheim.de/d/e85851d9bc9944bf95bb/files/?p=/gamelogs/2025/robocup/div-b/2025-07-20_14-31_ELIMINATION_PHASE_The_Bots-vs-ITAndroids.log.gz&dl=1). Preservamos o arquivo e o processamento antigo. A nova saída `--bolas-jsonl` do [decodificador](../../recortes.js) entrega todos os candidatos do pacote selecionado. O [avaliador Python](../../treinamento/validar_previsao.py) registra a seleção, os tempos e o SHA-256 nos [resultados](../validacao/previsao.json).

- Selecionamos 2.316 pacotes com bola, espaçados em pelo menos 45 ms pelo tempo do log. Arredondamos posição para mm e instante para ms desde o primeiro pacote. Dividimos em janelas completas não sobrepostas de 6 s e retiramos as três iniciadas em 12, 18 e 126 s já trabalhadas.
- Usamos o primeiro candidato, com velocidade entre a origem e duas observações antes. Exigimos intervalo de até 150 ms, velocidade aparente de 0,4 a 7 m/s e ponto futuro entre h e h + 60 ms na mesma janela para todos os horizontes. O erro é a distância à primeira detecção elegível no tempo efetivo. Cada alternativa prevê com esse mesmo intervalo. A detecção pode estar errada.
- Restaram 109 origens em 7 das 19 janelas. Históricos e alvos se sobrepõem. Os filtros selecionam trechos de movimento com cobertura e deixam 12 janelas sem origens. Publicamos também o número de janelas com redução do erro médio, para expor a concentração das observações.

| Horizonte | Intervalo médio | Erro médio posição fixa | Erro médio linear | Mediana linear | p90 linear | Janelas com melhora linear |
|---|---:|---:|---:|---:|---:|---:|
| 100 ms | 115,9 ms | 366,8 mm | 307,0 mm | 20,9 mm | 338,8 mm | 5/7 |
| 240 ms | 280,8 ms | 578,4 mm | 483,5 mm | 75,8 mm | 918,6 mm | 5/7 |
| 400 ms | 418,1 ms | 616,0 mm | 536,3 mm | 138,4 mm | 1.394,3 mm | 4/7 |
| 600 ms | 624,4 ms | 716,1 mm | 689,8 mm | 255,9 mm | 1.885,6 mm | 3/7 |

Diagnóstico posterior à inspeção, sem alterar a seleção. Encontramos 48 saltos aparentes acima de 10 m/s entre amostras consecutivas das janelas mantidas, concentrados entre 69,366 e 74,830 s. Oito dos 109 históricos contêm pelo menos um desses saltos. Na câmera 0 o primeiro candidato alterna de (−682, 1.630) mm aos 71,329 s para (395, −2.844) aos 71,396 s e volta a (−656, 1.724) aos 71,444 s. O candidato em (395, −2.844) aparece também como segundo nos instantes externos. Falta uma referência independente para dizer qual bola é a correta. Essa troca pode afetar a entrada e o alvo da avaliação. Priorizar associação entre quadros e separar erros por trecho com ou sem oclusão.

## 4. A GPU ajuda? E o modelo ajustado?

Após a análise inicial fixamos o [protocolo de calibração](../validacao/PROTOCOLO_GPU.md) e implementamos uma [busca vetorizada em PyTorch](../../treinamento/ajustar_previsao.py). O modelo mantém a direção, multiplica a velocidade inicial por k e usa desaceleração a até parar. A função objetivo é o erro euclidiano médio sobre quatro horizontes por origem de ajuste. As 62 origens de antes de 108 s fornecem 248 erros por candidato. Reservamos as 47 posteriores para a comparação temporal. Esse corte foi escolhido após examinar a primeira avaliação, e 39 das 47 origens vêm de uma única janela.

### Custo da mesma operação

Ryzen 7 5700G, GeForce RTX 5060, Python 3.12.3, PyTorch 2.11.0+cu128, CUDA 12.8. Tempos medianos de 15 execuções após 3 aquecimentos. Tensores float32 preparados em RAM, cópias para o dispositivo e retorno de todos os escores à RAM incluídos. Sem custo de leitura, inicialização do dispositivo ou geração da grade. [Amostras individuais, p95, memória e diferença numérica](../validacao/ajuste_gpu.json).

| Operação | CPU 1 thread | CPU 8 threads | RTX 5060 | Melhor tempo de CPU dividido pelo tempo de GPU |
|---|---:|---:|---:|---:|
| 1 previsão, 1 candidato | 50,5 µs | 50,5 µs | 225,1 µs | 0,22× |
| 248 previsões × 1.089 candidatos | 935,7 µs | 339,2 µs | 247,9 µs | 1,37× |
| 248 previsões × 16.641 candidatos | 93,613 ms | 38,314 ms | 1,313 ms | 29,18× |

Na maior grade, o pico de alocação PyTorch CUDA foi 150.865.408 bytes. Maior diferença de escore médio por candidato entre dispositivos abaixo de 0,00024 mm. Os três escolheram o mesmo índice. Repetimos o ajuste com `--cpu` e confirmamos os mesmos parâmetros e erros por horizonte após serialização. O ganho de 29,18× se refere a esse cálculo vetorizado contra o mesmo código PyTorch nas duas configurações de CPU. Não mede a aceleração da partida nem do aprendizado por reforço. Manter a previsão unitária na CPU. Usar a GPU nas grandes buscas em lote.

### Generalização no trecho posterior

A grade selecionou k = 0,59765625 e a = 0 m/s². O erro de ajuste foi 744,9 mm. A grande diferença para os erros posteriores sinaliza que os trechos são distintos. Os saltos de detecção identificados estão todos na parte de ajuste.

| Horizonte | Posição fixa | Linear | Ajustado |
|---|---:|---:|---:|
| 100 ms | 83,8 mm | 20,1 mm | 36,8 mm |
| 240 ms | 190,9 mm | 73,8 mm | 91,1 mm |
| 400 ms | 266,5 mm | 124,4 mm | 138,8 mm |
| 600 ms | 368,1 mm | 218,9 mm | 205,2 mm |
| Média | 227,3 mm | 109,3 mm | 118,0 mm |

O erro aumentou 7,9% em relação à extrapolação linear, com melhora apenas a 600 ms. **Descartar a substituição.** A grade encontrou um redutor de velocidade para os dados de ajuste. Não há evidência de que esse coeficiente represente o atrito físico da bola. Próximo teste deve calibrar a trajetória em lances com identidade verificada e avaliar jogos de outras equipes.

## 5. Como reproduzir

Usar a raiz do projeto, Python 3.12 e Node.js 24. Conferir uma bateria já gravada dispensa Webots e GPU.

```bash
npm ci --ignore-scripts
npm test
npm run verificar
npm run experimento:dominio
python3 -m unittest discover -s treinamento -p 'test_*.py'
python3 -m unittest discover -s simulador/webots -p 'test_*.py'
python3 -m simulador.webots.auditoria execucoes/duelos-20270101T021806577017Z --conferir
python3 -m simulador.webots.auditoria execucoes/webots-20261231T034403Z/replay.json
python3 -m simulador.webots.auditoria execucoes/webots-20261231T234812Z/eventos.jsonl
python3 treinamento/validar_previsao.py | cmp - docs/validacao/previsao.json
```

Para simular, Docker com a imagem local indicada no manifesto. O executor usa o ID da imagem obtido do Docker. Se o identificador mudar, registrar uma nova condição. O último comando repete só um caso, sem somá-lo à bateria.

```bash
docker pull cyberbotics/webots:R2027a-ubuntu26.04
python3 -m simulador.webots.bateria --jobs 3
# Usar o caminho novo impresso pela bateria na variável PASTA.
python3 -m simulador.webots.auditoria "$PASTA"
python3 -m simulador.webots.auditoria "$PASTA" --conferir
python3 -m simulador.webots.bateria --caso ativo-+0.0-blue-blue
```

O relatório só é gerado uma vez por pasta. A opção `--conferir` recalcula o CSV sem escrever e exibe tempos agregados. Os replays ficam ao lado das métricas. Os logs de console ficam locais. A câmera do checkout usado na simulação estava ajustada para a visualização de rede. Essa edição local afeta a vista, sem mudança da geometria ou do passo. O modo de transmissão ficou desligado na bateria.

Para a calibração opcional na mesma plataforma, criar a `.venv` apenas se ainda não existir. O cache local estava incompleto. Instalamos os componentes que faltavam no ambiente do projeto. Nenhum driver foi alterado.

```bash
test -d .venv || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python --index https://download.pytorch.org/whl/cu128 'torch==2.11.0+cu128' 'numpy==2.5.5'
.venv/bin/python -m treinamento.ajustar_previsao
.venv/bin/python -m treinamento.ajustar_previsao --cpu
.venv/bin/python -m unittest discover -s treinamento -p 'test_*.py'
```

**Regressões conferidas.** Passaram 22 testes Python de treinamento, incluindo dois opcionais com PyTorch, e 11 do Webots. A suíte Node passou. A análise das 30 disputas históricas pareadas do grSim reproduziu 15 chegadas azuis sem previsão e 28 com previsão. O recorte e o CSV coincidiram com os originais. São chegadas a 13 cm. O ensaio sintético V0.4.1 reproduziu F1 de posse geométrica de 0,75 para 1,00, erro médio de passe de 0,429 para 0,057 m e zero falsas posses após as 30 lacunas de visão. Essa regressão testa estimadores em cenários construídos.

## 6. O próximo experimento

Repetir o chute lateral descrito acima com goleiro desligado, seguidor, projetado e com movimento sem frenagem no ponto. Registrar trajetória do goleiro, contatos, saída, gol, rebote e recuperação separadamente. Variar os ângulos e espelhar o campo. Repetir em geometria compatível com a Divisão B. Depois substituir posse por proximidade por uma medição de domínio com contato e pressão. Só então usar a recompensa para treinar decisões coletivas. A [revisão técnica](../validacao/ESTADO_DA_ARTE.md) detalha o desenho pareado, a validação em outras partidas e os critérios para promover uma política.
