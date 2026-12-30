# CEFET · RoboCup Small Size League
**Versão experimental 0.4.1 · somente simulação**

Projeto de estratégia e controle para RoboCup Small Size League. Todo controle descrito aqui é executado em simulação.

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

## Treino Python e simulador de partidas
O treino usa Q-learning tabular em Python 3, sem dependências externas. Ele aprende a escolha tática em um exercício sintético 2D de atacante contra defensor e exporta a política JSON lida pelo simulador HTML. Não é treinamento de uma equipe 6 × 6 nem usa grSim.

    python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
    python3 -m unittest discover -s treinamento -p 'test_*.py'

Cada treino cria `execucoes/treinamento-q-<UTC>/` com política, métricas e relatório. Abrir `simulador/index.html` requer servidor estático para o navegador carregar `politica.json`; use `python3 -m http.server 8080` na raiz e acesse `http://localhost:8080/simulador/`.

O simulador oferece controle do Azul #2 por WASD/setas, espaço para chutar na direção do robô e `P` para passe preditivo; o Azul #2 começa com a bola no modo manual. Clique no campo para focar as teclas. A partida é determinística: as mesmas ações produzem o mesmo resultado. Cada gol inicia uma rodada automaticamente, mantendo placar e cronômetro; **Nova partida** zera ambos. O modo de espectador controla as duas equipes. A política treinada seleciona ações do portador da bola; apoio, goleiros e marcação usam regras geométricas. A avaliação atual usa 500 episódios sintéticos fixos; consulte [V04](docs/versoes/V04.md) para resultados e limites.

## Estrutura do repositório
- `src/`: módulos de estratégia, previsão, goleiro e controle de bola.
- `ponte.js` e `treino.js`: entradas de controle e treino em simulação; `experimento-*.js`, `analisar.js`, `recortes.js` e `medir.js`: experimentos e análise.
- `testes/`: testes unitários e de integração. Rode todos com `npm test`.
- `protocolos/`: esquemas Protobuf usados pela ponte.
- `docs/versoes/`: diários das versões 0.1–0.4.1. `AGENTS.md` na raiz contém as instruções atuais.
- [Colaboração e versões](CONTRIBUTING.md): branches, verificações, dados preservados e tags.
- `dados/`, arquivos JSONL/CSV na raiz e `offline/`: dados preservados e demonstrações independentes.
- `execucoes/`: resultados de novas verificações e experimentos; cada execução usa uma pasta exclusiva.
- `treinamento/` e `simulador/`: treinador Python, testes e interface 2D no navegador.

## Mapa de leitura
- [Versão 0.1](docs/versoes/V01.md) descreve as decisões de ataque e defesa, referências e simuladores.
- [Versão 0.2](docs/versoes/RELATORIO.md) registra a partida, a previsão e o primeiro teste da ponte.
- [Versão 0.3](docs/versoes/V03.md) documenta as 60 disputas, as falhas e a comparação.
- [Versão 0.4](docs/versoes/V04.md) registra domínio sustentado, seletores e experimentos; a seção 0.4.1 documenta a correção de lacunas de visão.
- [Instruções locais](AGENTS.md) orientam a reprodução e o próximo experimento.
- src/ contém os módulos de decisão; ponte.js liga visão, estratégia e comandos; protocolos/ guarda os esquemas Protobuf.
- treino.js controla as duas equipes. analisar.js gera a tabela e o replay. treinos.jsonl e resultados.csv são as referências. tentativa-incompleta.jsonl fica fora da análise. ensaio.jsonl é o teste da 0.2.
- recortes.js, lances.js e medir.js tratam os dados da partida. dados/ contém os primeiros 10.000.000 bytes do gzip da liga, intencionalmente incompleto. Use o leitor fornecido. Um descompactador convencional pode acusar fim inesperado.
- index.html, replay.html e comparar.html são as interfaces editáveis. Para a última, use a cópia gerada em execucoes/ após a verificação.
- `npm run experimento:v04` executa cenários sintéticos pareados e grava métricas, eventos, relatório e replay em uma nova subpasta de `execucoes/`. A ponte 0.4 é opt-in: `node ponte.js --jogar --v04 --goleiro`.
- Para uma comparação ao vivo, mantenha grSim ativo e use `node treino.js 30 0 --comparar-versoes`; no Docker, monte a raiz como leitura e `execucoes/` como `/out`, com `SSL_OUT_DIR=/out`, e execute `node experimento-grsim-v04.js 30`. Cada série cria uma pasta exclusiva e um replay pareado. Se parar, retome com `node experimento-grsim-v04.js 30 <primeiro-k-incompleto> /out/<pasta-falha>/ensaios-parciais.jsonl`; para apenas analisar um parcial sem grSim, use `node experimento-grsim-v04.js --resumir <caminho-jsonl>`.

## Histórico opcional
O ZIP contém historico.bundle. Para restaurar os commits em outra pasta, execute na raiz extraída antes de iniciar modificações:

    git clone historico.bundle ../ssl-cefet-git

Sem Git, trabalhe diretamente na pasta extraída. O pacote não inclui executáveis do Node, Docker, grSim, drivers ou bibliotecas instaladas. As instruções antigas nos relatórios registram os procedimentos da época. Para novas execuções siga AGENTS.md.
