# CEFET · RoboCup Small Size League
**V0.6 experimental · somente simulação**

Projeto de estratégia e controle para RoboCup Small Size League. Todo controle descrito aqui é executado em simulação.

## Pesquisa e validação

- [Diário da V0.6](docs/versoes/V06.md) apresenta o novo mundo Webots, 124 episódios comparativos, replays, a integração com o árbitro e os resultados da recepção.
- [Treinamento MAPPO em CUDA](docs/validacao/MAPPO.md) registra o autojogo 3 × 3, as seis políticas e as limitações da transferência para 6 × 6.
- Para reproduzir o exercício de passes em formações reservadas com Docker e a imagem do Webots instalada, execute `python3 -m simulador.webots.laboratorio --suite reserva-freio`. Os testes da V0.6 têm controlador próprio. O simulador interativo anterior permanece disponível.
- [Estado da arte em RoboCup SSL](docs/validacao/ESTADO_DA_ARTE.md) reúne os métodos das equipes, as fontes e os critérios para validar interceptação, domínio, passe, chute, defesa e aprendizado.
- [Diário da V0.5.1](docs/versoes/V051.md) explica a correção de passes, o efeito da trava de 350 ms e quando a GPU acelerou a previsão em lote.
- [Protocolo](docs/validacao/PROTOCOLO.md) e [resultados dos 39 episódios](execucoes/duelos-20270101T021806577017Z/relatorio.md) com placares, replays e tempos por ciclo.

Para conferir o CSV contra os replays sem instalar o Webots, execute na raiz do projeto com Python 3.12.

    python3 -m simulador.webots.auditoria execucoes/duelos-20270101T021806577017Z --conferir

## Veja o trabalho sem instalar nada
Abra no navegador os arquivos da pasta offline. São cópias autônomas da entrega, independentes das alterações futuras no código.

1. [Prancheta](offline/Prancheta.html) para arrastar robôs e testar decisões.
2. [Partida de 2025](offline/Replay-SSL.html) com três reconstruções de The Bots × ITAndroids a partir de posições SSL-Vision.
3. [Comparação 6 × 6](offline/comparacao-ssl.html) com 30 pares de disputas do grSim. Comece pelos lances 1, 13 e 29.

## Verifique no computador
Na raiz, com Node.js 24 e npm, execute um comando por vez em PowerShell, macOS ou Linux. A instalação consulta o registro npm.

    npm ci --ignore-scripts
    npm test
    npm run verificar

A verificação gera arquivos em execucoes/ sem modificar os originais. Ela reproduz a análise gravada, sem iniciar outra simulação: 15/30 chegadas azuis sem previsão e 28/30 com previsão. O critério mede chegada a menos de 13 cm, não domínio. Para comparar posse, passe e finalização em cenários sintéticos, execute `npm run experimento:v04`.

## Treino Python e simulador Webots
O treino usa Q-learning tabular em Python 3, sem dependências externas. O exercício de treino ainda é sintético, 1 × 1; sua política e sua heurística compartilham a interface de estado e ação com o controlador Python do Webots. Isso permite avaliar o que a política faz em um campo com 12 robôs, sem afirmar que o treino atual já aprendeu uma equipe 6 × 6.

    python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
    python3 -m unittest discover -s treinamento -p 'test_*.py'
    python3 -m unittest discover -s simulador/webots -p 'test_*.py'

Cada treino cria `execucoes/treinamento-q-<UTC>/` com política, métricas e relatório. O simulador principal agora é Webots R2027a, com execução em Docker e controlador Python. Para validar o ciclo de gols e reinícios, rode `python3 simulador/webots/run.py --smoke-test`; para abrir uma partida, rode `python3 simulador/webots/run.py --gui --mode manual`. Compare a heurística com a política treinada em `python3 simulador/webots/comparar.py --seconds 30`; os replays e relatório são gravados em novas pastas. A primeira execução baixa a imagem oficial do Webots. Não instala nem altera drivers.

No Webots, Azul #2 é controlado por WASD/setas, Espaço finaliza para a faixa livre e P tenta o passe preditivo. A partida automática controla as duas equipes. Cada gol mantém o placar, aguarda um instante e inicia outra rodada para a equipe que sofreu o gol. Cada execução preserva replay e métricas em uma pasta exclusiva de `execucoes/`. O mundo atual é um protótipo: os robôs são corpos cilíndricos movidos pelo Supervisor; ainda não modela rodas omni, kicker, dribbler ou regras oficiais. O antigo `simulador/index.html` continua disponível como protótipo independente e ainda não consome replays do Webots. A avaliação tabular atual cobre 500 episódios sintéticos fixos; consulte [V04](docs/versoes/V04.md) para resultados e limites.

## Estrutura do repositório
- `src/`: módulos de estratégia, previsão, goleiro e controle de bola.
- `ponte.js` e `treino.js`: entradas de controle e treino em simulação; `experimento-*.js`, `analisar.js`, `recortes.js` e `medir.js`: experimentos e análise.
- `testes/`: testes unitários e de integração. Rode todos com `npm test`.
- `protocolos/`: esquemas Protobuf usados pela ponte.
- `docs/versoes/`: diários das versões 0.1–0.5 experimental. `AGENTS.md` na raiz contém as instruções atuais.
- [Colaboração e versões](CONTRIBUTING.md): branches, verificações, dados preservados e tags.
- `dados/`, arquivos JSONL/CSV na raiz e `offline/`: dados preservados e demonstrações independentes.
- `execucoes/`: resultados de novas verificações e experimentos; cada execução usa uma pasta exclusiva.
- `treinamento/`: treino Q-learning legado, planejador tático Python, ensaios determinísticos e testes.
- `simulador/webots/`: núcleo Python compartilhado, mundo 3D Webots, controlador de partida, runner Docker e testes táticos.
- `simulador/`: protótipo web antigo, mantido enquanto o visualizador de replay Webots é desenvolvido.

## Mapa de leitura
- [Versão 0.1](docs/versoes/V01.md) descreve as decisões de ataque e defesa, referências e simuladores.
- [Versão 0.2](docs/versoes/RELATORIO.md) registra a partida, a previsão e o primeiro teste da ponte.
- [Versão 0.3](docs/versoes/V03.md) documenta as 60 disputas, as falhas e a comparação.
- [Versão 0.4](docs/versoes/V04.md) registra domínio sustentado, seletores e experimentos; a seção 0.4.1 documenta a correção de lacunas de visão.
- [Versão 0.5 experimental](docs/versoes/V05.md) registra pesquisa, seletor por utilidade, passes, goleiro, marcação dinâmica, falhas e resultados no Webots.
- [Instruções locais](AGENTS.md) orientam a reprodução e o próximo experimento.
- src/ contém os módulos de decisão; ponte.js liga visão, estratégia e comandos; protocolos/ guarda os esquemas Protobuf.
- treino.js controla as duas equipes. analisar.js gera a tabela e o replay. treinos.jsonl e resultados.csv são as referências. tentativa-incompleta.jsonl fica fora da análise. ensaio.jsonl é o teste da 0.2.
- recortes.js, lances.js e medir.js tratam os dados da partida. dados/ contém os primeiros 10.000.000 bytes do gzip da liga, intencionalmente incompleto. Use o leitor fornecido. Um descompactador convencional pode acusar fim inesperado.
- index.html, replay.html e comparar.html são as interfaces editáveis. Para a última, use a cópia gerada em execucoes/ após a verificação.
- `npm run experimento:v04` executa cenários sintéticos pareados e grava métricas, eventos, relatório e replay em uma nova subpasta de `execucoes/`. A ponte 0.4 é opt-in: `node ponte.js --jogar --v04 --goleiro`.
- `python3 treinamento/experimento_planejador.py` compara a V0.4 heurística e a V0.5 em cenários cinemáticos fixos. No Webots, `python3 simulador/webots/comparar.py --baseline heuristic --candidate planner --seconds 30` gera um par de replays; `--policy-mode planner` habilita a V0.5, que continua experimental.
- Para uma comparação ao vivo, mantenha grSim ativo e use `node treino.js 30 0 --comparar-versoes`; no Docker, monte a raiz como leitura e `execucoes/` como `/out`, com `SSL_OUT_DIR=/out`, e execute `node experimento-grsim-v04.js 30`. Cada série cria uma pasta exclusiva e um replay pareado. Se parar, retome com `node experimento-grsim-v04.js 30 <primeiro-k-incompleto> /out/<pasta-falha>/ensaios-parciais.jsonl`; para apenas analisar um parcial sem grSim, use `node experimento-grsim-v04.js --resumir <caminho-jsonl>`.

## Histórico opcional
O ZIP contém historico.bundle. Para restaurar os commits em outra pasta, execute na raiz extraída antes de iniciar modificações:

    git clone historico.bundle ../ssl-cefet-git

Sem Git, trabalhe diretamente na pasta extraída. O pacote não inclui executáveis do Node, Docker, grSim, drivers ou bibliotecas instaladas. As instruções antigas nos relatórios registram os procedimentos da época. Para novas execuções siga AGENTS.md.
