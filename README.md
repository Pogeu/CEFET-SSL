# CEFET · RoboCup Small Size League

Estratégia de futebol de robôs em simulação. O Webots executa a física, os controladores Python decidem as ações e o navegador reproduz as partidas gravadas.

[Histórico e tags](CHANGELOG.md) · [Guia do Webots](simulador/webots/README.md) · [Como contribuir](CONTRIBUTING.md)

## Assistir a uma partida

Na raiz do projeto, execute `python3 -m simulador.webots.visualizar` e abra o HTML indicado. Para assistir de outra máquina na rede privada, use `python3 -m simulador.webots.visualizar --servir "$(tailscale ip -4)"`. A página oferece tela cheia, velocidade de reprodução e salto ao próximo gol.

## Simular e comparar

Com Docker e as imagens do Webots e do SSL Game Controller instaladas, execute uma partida de cinco minutos ou uma rodada com seis jogos de dois minutos.

```bash
python3 -m simulador.webots.temporada --exibicao --segundos 300
python3 -m simulador.webots.temporada --rodada --segundos 120
```

Os diretórios novos ficam em `execucoes/partida-*`. Passe os seis diretórios da mesma rodada para `python3 -m simulador.webots.analise_rodada`. Para conferir os resultados publicados sem Docker, consulte o [relatório de partidas e arbitragem](docs/relatorios/partidas.md).

## Pesquisa e validação

- [Base teórica e equipes da SSL](docs/validacao/ESTADO_DA_ARTE.md)
- [Física da bola, recepção e goleiro](docs/relatorios/fisica_e_recepcao.md)
- [Treinamento MAPPO em CUDA](docs/validacao/MAPPO.md) e [continuação do treino de ataque](treinamento/mappo/continuar_ataque.py)
- [Validação no Webots](docs/relatorios/validacao_webots.md) e [protocolo de comparação](docs/validacao/PROTOCOLO.md)

Para conferir os 39 episódios de referência, execute `python3 -m simulador.webots.auditoria execucoes/duelos-20270101T021806577017Z --conferir`.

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

A verificação gera arquivos em execucoes/ sem modificar os originais. Ela reproduz a análise gravada, sem iniciar outra simulação: 15/30 chegadas azuis sem previsão e 28/30 com previsão. O critério mede chegada a menos de 13 cm, não domínio. Para comparar posse, passe e finalização em cenários sintéticos, execute `npm run experimento:dominio`.

## Controle manual e treino tabular
O exercício de referência usa Q-learning tabular em Python 3, sem dependências externas. O exercício de treino ainda é sintético, 1 × 1; sua política e sua heurística compartilham a interface de estado e ação com o controlador Python do Webots. Isso permite avaliar o que a política faz em um campo com 12 robôs, sem afirmar que o treino atual já aprendeu uma equipe 6 × 6.

    python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
    python3 -m unittest discover -s treinamento -p 'test_*.py'
    python3 -m unittest discover -s simulador/webots -p 'test_*.py'

Cada treino cria `execucoes/treinamento-q-<UTC>/` com política, métricas e relatório. O simulador principal agora é Webots R2027a, com execução em Docker e controlador Python. Para validar o ciclo de gols e reinícios, rode `python3 simulador/webots/run.py --smoke-test`; para abrir uma partida, rode `python3 simulador/webots/run.py --gui --mode manual`. Compare a heurística com a política treinada em `python3 simulador/webots/comparar.py --seconds 30`; os replays e relatório são gravados em novas pastas. A primeira execução baixa a imagem oficial do Webots. Não instala nem altera drivers.

No Webots, Azul #2 é controlado por WASD/setas, Espaço finaliza para a faixa livre e P tenta o passe preditivo. A partida automática controla as duas equipes. Cada gol mantém o placar, aguarda um instante e inicia outra rodada para a equipe que sofreu o gol. Cada execução preserva replay e métricas em uma pasta exclusiva de `execucoes/`. O mundo atual é um protótipo: os robôs são corpos cilíndricos movidos pelo Supervisor; ainda não modela rodas omni, kicker, dribbler ou regras oficiais. O antigo `simulador/index.html` continua disponível como protótipo independente e ainda não consome replays do Webots. A avaliação tabular atual cobre 500 episódios sintéticos fixos; consulte [o relatório de domínio](docs/relatorios/dominio.md) para resultados e limites.

## Estrutura do repositório
- `src/`: módulos de estratégia, previsão, goleiro e controle de bola.
- `ponte.js` e `treino.js`: entradas de controle e treino em simulação; `experimento-*.js`, `analisar.js`, `recortes.js` e `medir.js`: experimentos e análise.
- `testes/`: testes unitários e de integração. Rode todos com `npm test`.
- `protocolos/`: esquemas Protobuf usados pela ponte.
- `docs/relatorios/`: resultados e métodos por tema. `AGENTS.md` na raiz contém as instruções atuais.
- [Colaboração e versões](CONTRIBUTING.md): branches, verificações, dados preservados e tags.
- `dados/`, arquivos JSONL/CSV na raiz e `offline/`: dados preservados e demonstrações independentes.
- `execucoes/`: resultados de novas verificações e experimentos; cada execução usa uma pasta exclusiva.
- `treinamento/`: treino Q-learning legado, planejador tático Python, ensaios determinísticos e testes.
- `simulador/webots/`: núcleo Python compartilhado, mundo 3D Webots, controlador de partida, runner Docker e testes táticos.
- `simulador/`: protótipo web independente e laboratório Webots.

## Dados preservados e ensaios de referência

- [Instruções locais](AGENTS.md) orientam a reprodução e o próximo experimento.
- src/ contém os módulos de decisão; ponte.js liga visão, estratégia e comandos; protocolos/ guarda os esquemas Protobuf.
- treino.js controla as duas equipes. analisar.js gera a tabela e o replay. treinos.jsonl e resultados.csv são as referências. tentativa-incompleta.jsonl fica fora da análise. ensaio.jsonl é o teste da 0.2.
- recortes.js, lances.js e medir.js tratam os dados da partida. dados/ contém os primeiros 10.000.000 bytes do gzip da liga, intencionalmente incompleto. Use o leitor fornecido. Um descompactador convencional pode acusar fim inesperado.
- index.html, replay.html e comparar.html são as interfaces editáveis. Para a última, use a cópia gerada em execucoes/ após a verificação.
- `npm run experimento:dominio` executa cenários sintéticos pareados e grava métricas, eventos, relatório e replay em uma nova subpasta de `execucoes/`. A ponte 0.4 é opt-in: `node ponte.js --jogar --v04 --goleiro`.
- `python3 treinamento/experimento_planejador.py` compara a V0.4 heurística e a V0.5 em cenários cinemáticos fixos. No Webots, `python3 simulador/webots/comparar.py --baseline heuristic --candidate planner --seconds 30` gera um par de replays; `--policy-mode planner` habilita a V0.5, que continua experimental.
- Para uma comparação ao vivo, mantenha grSim ativo e use `node treino.js 30 0 --comparar-versoes`; no Docker, monte a raiz como leitura e `execucoes/` como `/out`, com `SSL_OUT_DIR=/out`, e execute `node experimento-grsim.js 30`. Cada série cria uma pasta exclusiva e um replay pareado. Se parar, retome com `node experimento-grsim.js 30 <primeiro-k-incompleto> /out/<pasta-falha>/ensaios-parciais.jsonl`; para apenas analisar um parcial sem grSim, use `node experimento-grsim.js --resumir <caminho-jsonl>`.
