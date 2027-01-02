# Simulador RoboCup SSL em Webots

## Replays e análise das partidas

O [relatório de passes e jogo coletivo](../../docs/relatorios/apoio.md) compara as táticas, os treinos e os testes. No visualizador, selecione **Liga** para os jogos de 300 segundos do Apoio e do [Triângulo](../../docs/relatorios/triangulo.md) ou **Jogo aberto** para os pilotos Ritmo e Triângulo. O sufixo RL identifica o uso do novo ator. Escolha a equipe e use o seletor abaixo da linha do tempo para exibir ocupação, passes ou chutes com xG. O mapa resume o jogo inteiro. O placar acompanha o relógio. O menu de perdas volta dois segundos antes do evento.

No modo servidor os quadros das partidas longas chegam sob demanda. O HTML autônomo incorpora os replays compactados e requer um navegador com `DecompressionStream`. A abertura inicial do arquivo grande pode levar alguns segundos.

```bash
python3 -m simulador.webots.temporada --exibicao --azul triangulo --amarelo ofensivo --semente 32001 --segundos 300
python3 -m simulador.webots.visualizar
```

**[V0.7 · Partidas com arbitragem automática](../../docs/relatorios/partidas.md)**. Na raiz do projeto, execute `python3 -m simulador.webots.visualizar` e abra o HTML gerado no navegador. Para assistir de outro computador pela rede privada use `python3 -m simulador.webots.visualizar --servir "$(tailscale ip -4)"` e abra o endereço impresso. O servidor exibe replays já gravados. Não é necessário instalar Webots ou CUDA na tela de exibição.

Para a V0.6, consulte o [laboratório de física e duelos](../../docs/relatorios/fisica_e_recepcao.md). O comando `python3 -m simulador.webots.laboratorio --suite fisica` abre uma bateria em Docker sem interface e salva os replays em uma nova pasta de `execucoes/`. As instruções seguintes tratam do simulador interativo anterior.

O Webots passa a ser o simulador principal para o desenvolvimento futuro. O algoritmo e os experimentos ficam em Python; Webots fornece o mundo 3D, colisões e dinâmica da bola. O visualizador local lê os dados gravados e funciona também em modo offline.

## Primeira versão

- Campo 9 × 6 m, bola física e 12 robôs em equipes de seis.
- Controlador Python central para partida automática ou controle manual do Azul #2.
- A política `simulador/politica.json`, treinada pelo Q-learning Python, é lida pelo controlador. Estados ausentes usam a mesma heurística Python do treino.
- Finalização escolhe um ponto da meta com corredor menos obstruído pelo goleiro e pela defesa. O passe escolhe um companheiro adiantado com menor risco no segmento.
- Gol atualiza o placar, pausa brevemente e inicia a rodada seguinte com a equipe que sofreu o gol.
- Cada execução grava `replay.json` e `metricas.json` em uma nova pasta de `execucoes/`.

Este primeiro mundo é um protótipo de estratégia e dinâmica em Webots. As carcaças ainda são corpos cilíndricos controlados pelo Supervisor; não representam rodas omni, câmera, dribbler, kicker de hardware, árbitro SSL nem sensores físicos. Isso mantém o escopo em simulação e deixa a evolução desses modelos explícita.

## Executar

O runner usa a imagem oficial pinada `cyberbotics/webots:R2027a-ubuntu26.04`; Docker baixa a imagem na primeira execução. Não instala nem altera drivers do host.

Partida automática sem interface, com limite de 90 segundos simulados:

```sh
python3 simulador/webots/run.py --mode auto
```

Teste automatizado de duas finalizações, dois gols e início da terceira rodada:

```sh
python3 simulador/webots/run.py --smoke-test
```

Comparação pareada entre heurística e política treinada, usando a mesma cena determinística:

```sh
python3 simulador/webots/comparar.py --seconds 30
```

O comando mantém os replays e logs das duas políticas e grava `comparacao.json` e `relatorio.md` em uma nova pasta de `execucoes/`. É um par reproduzível, não uma amostra estatística de formações diferentes.

Partida gráfica com controle do Azul #2:

```sh
python3 simulador/webots/run.py --gui --mode manual
```

WASD ou setas movem o robô. Espaço finaliza para a melhor faixa livre; P tenta o passe preditivo. No modo automático, os dois times usam o mesmo núcleo tático Python e a política treinada quando disponível.

Treinar e exportar uma política compatível:

```sh
python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
```

## Decisões de arquitetura

- `estrategia.py` é independente do Webots e compartilhado pelo treinador e pelo controlador. O treino conserva os estados, ações e formato de exportação já usados no projeto.
- `partida.py` é o adaptador Webots: lê a cena e teclado, chama o núcleo Python e grava métricas e replay.
- O navegador não decide o movimento nem a física da partida. Os arquivos `replay.json` e `jogos.jsonl` alimentam a mesma tela.
- Treinamento tabular e partidas pequenas seguem na CPU. GPU só entra quando uma medição de carga de visão, dinâmica em lote ou aprendizado profundo demonstrar ganho.

## Falhas conhecidas e próxima etapa

- A física do protótipo ainda não modela rodas omni nem o kicker real. O movimento pelo Supervisor dá um alvo e velocidade ao corpo, enquanto colisões e trajetória da bola ficam no Webots.
- A política anterior foi treinada em um exercício 1 × 1. Ela já pode fornecer ações nos estados compatíveis, mas a avaliação completa 6 × 6 precisa de novos dados e comparação pareada.
- As comparações de jogo aberto e limitações de arbitragem estão no [protocolo](../../docs/validacao/JOGO_ABERTO.md).
