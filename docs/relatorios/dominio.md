# CEFET SSL · Versão 0.4 experimental

## Objetivo

Manter a chegada em menos de 13 cm como referência histórica e investigar o que acontece depois da interceptação. A ponte não recebe confirmação de contato do driblador; por isso, a posse nesta versão é uma estimativa geométrica e temporal. A versão 0.4 fica opt-in até ser comparada em uma série pareada maior no grSim.

## Implementação

- `src/controle-bola.js` distingue interceptar, alinhar, adquirir, controlar, disputar e perder. Estima controle quando distância ≤ 13 cm, erro frontal ≤ 0,22 rad, velocidade relativa ≤ 0,65 m/s e vantagem de distância sobre o rival > 2 cm persistem por 200 ms. Uma observação repetida com o mesmo instante não conta como evidência nova; perda de visão por mais de 150 ms invalida o estado.
- `ponte.js` estima velocidade dos robôs por diferenças entre observações de 10 a 150 ms, limitando o valor a 3 m/s. A lógica antiga permanece como padrão. `--v04` ativa a máquina de estados e `--goleiro` habilita o goleiro preditivo.
- `src/estrategia-preditiva.js` prevê o receptor por velocidade constante, com velocidade limitada a 1,6 m/s, velocidade de passe assumida de 2,6 m/s e horizonte de 0,12 a 1,1 s. A finalização escolhe a melhor abertura entre 11 pontos da boca do gol e só tenta o chute quando a abertura estimada é de pelo menos 24 cm.
- A marcação escolhe os dois rivais de maior risco estimado e envia defensores disponíveis para posições entre o rival e o gol azul.
- `src/goleiro-preditivo.js` calcula o cruzamento da linha x = −4,32 m em até 1,2 s e limita a posição lateral a ±0,40 m. `src/goleiro.js` da versão 0.3 não foi alterado.
- `experimento-dominio.js` compara as regras em cenários pareados determinísticos e grava `eventos.jsonl`, `metricas.csv`, `resumo.json`, `relatorio.md` e um replay HTML em uma subpasta nova de `execucoes/`.
- `treino.js --comparar-versoes` mede 0.3 e 0.4, cada uma com previsão ligada e desligada, nas mesmas formações. `experimento-grsim.js` organiza a série em arquivos JSONL, CSV, resumo, relatório e replay pareado; exige o grSim ativo.

## Ambiente e configuração

- Ubuntu 24.04.4 LTS, x86_64; AMD Ryzen 7 5700G, 16 CPUs lógicas; 15 GiB RAM, 6,6 GiB disponíveis na coleta; swap de 4 GiB, com 2,5 GiB usados.
- Node 24.18.0, npm 11.16.0, Git 2.43.0 e Docker 29.6.2.
- NVIDIA GeForce RTX 5060, 8.151 MiB reportados por `nvidia-smi`, driver 595.112.07. Nenhum driver foi alterado.
- `npm ci --ignore-scripts` instalou 2 pacotes e reportou 0 vulnerabilidades. O grSim foi baixado pelo digest fixado no `AGENTS.md`; a imagem Node 24 foi baixada para o cliente com rede compartilhada do simulador.

## Verificações e resultados

`npm test` passou: 10 verificações da estratégia, 10 da ponte e previsão, validação do goleiro e 30 formações, mais os novos casos de controle, passe, chute, marcação e goleiro.

`npm run verificar` reproduziu os dados fornecidos sem alterar os originais: azul chegou primeiro em 15/30 disputas sem previsão e 28/30 com previsão; houve 52 e 38 entradas em proximidade, respectivamente; nas 15 vitórias comuns, a vantagem média foi 115 ms. Os três recortes também reproduziram os erros médios documentados: 36,6→7,3 cm, 17,0→2,4 cm e 49,9→9,2 cm.

O comando `npm run experimento:dominio` avaliou 30 cenários sintéticos, com 15 casos de controle sustentado e 15 sem controle sustentado:

| Métrica | Regra 0.3 | Estimador 0.4 |
|---|---:|---:|
| Verdadeiros positivos | 15 | 15 |
| Falsos positivos | 10 | 0 |
| Falsos negativos | 0 | 0 |
| Verdadeiros negativos | 5 | 15 |
| Precisão | 60% | 100% |
| F1 | 75% | 100% |
| Atraso médio de detecção | 150 ms | 350 ms |
| Erro médio de passe | 0,429 m | 0,057 m |
| Chutes bloqueados no cenário | 30/30 | 0/30 |

O estimador espera 200 ms de evidência sustentada, por isso detecta posse mais tarde que o critério de chegada da 0.3. Os ganhos de passe e chute vêm de cenários com movimento constante e obstáculos programados; não são resultados de partida nem evidência de contato real. A última execução está em `execucoes/v04-20261230160418857/`.

O seletor levou em média 5,07 µs por chamada na CPU, frente ao ciclo de 20 ms da ponte. Não há lote de inferência nem treinamento nesta versão; a GPU ficou sem uso porque o cálculo atual ocupa uma fração muito pequena do ciclo. Essa medida não substitui uma comparação CPU/GPU de um futuro treinador por lotes.

Um par novo no grSim reproduziu a direção do ganho histórico: sem previsão venceu amarelo em 2.303 ms; com previsão venceu azul em 2.044 ms. O registro ficou em `execucoes/grsim-piloto-0.4-01.jsonl`. Depois, `--jogar --v04 --goleiro` rodou por 7 s sem erro e gravou 22 observações, todas classificadas como disputa; não houve posse para avaliar chute ou passe. O log está em `execucoes/grsim-v04-20261230.log`.

A comparação automatizada executou 18 das 30 formações (72 de 120 condições) antes de a reposição falhar. Entre as 18 pareadas com previsão ligada, azul venceu 16 com 0.3 e 18 com 0.4; o tempo médio foi 1.623 ms e 1.123 ms. Sem previsão, azul venceu 10 e 12, amarelo venceu 3 em ambas, houve 1 empate em ambas e houve 4 contra 2 tempos esgotados. A versão 0.4 registrou 9 entradas em proximidade contra 23 na versão 0.3 quando a previsão estava ligada. Esses resultados são parciais; os ensaios medem chegada a menos de 13 cm, não domínio sustentado.

O conjunto parcial, suas métricas e replay estão em `execucoes/grsim-v04-20261230160123053/`. Para analisar outro JSONL sem simulador: `node experimento-grsim.js --resumir caminho/ensaios-parciais.jsonl`.

## Falhas e correções

- A primeira instalação de `npm ci` executou fora da pasta extraída e não encontrou o lockfile. Confirmei `package-lock.json` v3 na raiz e repeti com `cd` explícito; a instalação concluiu.
- O primeiro teste novo esperava controle após 150 ms, embora o limiar de implementação seja 200 ms. Corrigi a sequência do teste para incluir a observação de 350 ms; a implementação não precisou ser relaxada.
- Uma edição estrutural inicial da ponte truncou temporariamente o arquivo. Restaurei `ponte.js` do ZIP original e reapliquei as mudanças em etapas, conferindo a estrutura e executando os testes. A versão original foi recuperada antes de prosseguir.
- A comparação ao vivo de 7 s não observou domínio, porque os rivais ficaram mais próximos da bola. Isso limita o ensaio a uma verificação de integração, não de desempenho.
- A série de 30 formações falhou primeiro com a bola reportada fora do campo enquanto os robôs tinham sido reposicionados. Depois de reiniciar grSim, a tentativa retomada preservou 18 formações e falhou ao reposicionar a seguinte, com a bola em (−14,37; 151,61) m. Em outra inicialização, a visão permaneceu na formação padrão; essa tentativa está em `execucoes/grsim-v04-falha-20261230155838006/`. Em seguida, o contêiner grSim terminou com código 139. O motivo da falha de reposição ainda não foi confirmado. Os 72 registros completos e a primeira falha estão em `execucoes/grsim-v04-falha-20261230155605707/`; o runner agora salva saídas parciais e aceita retomada por índice.

## Integridade e próximos passos

Conferi os 33 arquivos originais não destinados a edição contra o ZIP: nenhum divergiu. `historico.bundle`, registros de treino, CSV, recortes e replay original permanecem preservados. Os artefatos novos foram gravados em diretórios exclusivos de `execucoes/`.

Próximo ciclo: estabilizar a reposição e o processo grSim, retomar as 12 formações restantes e inspecionar divergências no replay; depois calibrar velocidade de passe e limiares com trajetórias do grSim e medir falsas posses em cruzamentos, toques e disputa. Comparar finalização, goleiro e marcação por cenário. Avaliar CUDA ou GPU somente quando o treinamento em lote superar uma referência CPU medida.

## Correção 0.4.1 — lacunas de visão durante aquisição
O código anterior só invalidava uma observação antiga depois que a posse já tinha sido declarada. Durante a aquisição, o relógio de evidência podia atravessar uma lacuna de visão: uma amostra boa seguida, centenas de milissegundos depois, por outra amostra boa era tratada como controle contínuo.

A máquina de estados agora zera o tempo provisório quando duas observações ficam separadas por mais de 150 ms. Se já havia posse, a fase passa a `perdido`; uma nova aquisição precisa acumular 200 ms de evidência recente. O limite de 150 ms permanece alinhado à janela de visão documentada.

O teste de regressão usa uma primeira amostra boa em 0 ms, uma lacuna e a retomada em 500 ms. A v0.4.1 não declara posse na retomada e só volta a declarar após 200 ms de amostras contínuas. No experimento sintético pareado de 30 casos, com lacunas de 500 a 900 ms, o comportamento anterior gerou 30/30 falsas posses; a v0.4.1 gerou 0/30 e readquiriu controle em 200 ms nos 30 casos.

Comando: `npm run experimento:dominio`. A execução está em `execucoes/v04-20261230190831209/`, com `lacunas.jsonl`, `lacunas.csv`, `eventos.jsonl`, métricas, relatório e replay. Os 30 casos são programados e usam estimativas geométricas; não comprovam contato físico nem substituem um teste de perda e retomada de pacotes no grSim.

Próximo passo: repetir lacunas e readquisições no grSim, revisar falsos domínios em toques e disputa e então calibrar a previsão de receptores contra o movimento dos defensores. Manter finalização, goleiro e marcação em avaliações separadas.

## Treinador Python e simulador 2D no navegador
O pedido de treino e simulador foi implementado sem substituir a ponte Node/grSim. `treinamento/treinar.py` executa Q-learning tabular, exporta `simulador/politica.json` e grava uma pasta exclusiva com política, métricas e relatório. O navegador carrega esse JSON. O treino seleciona a ação do portador da bola; a movimentação, goleiros, apoios e marcação da partida 6 × 6 usam regras geométricas em JavaScript. No modo manual, WASD/setas controlam o Azul #2, espaço chuta e `P` tenta passe. O modo automático deixa as duas equipes sob controle do algoritmo.

O primeiro código do treinador não compilava: uma expressão temporária inválida ficou na heurística. Removi a linha, adicionei cinco testes unitários e `py_compile` passou. A primeira avaliação sem prior da heurística marcou 371/500 gols contra 394/500; o Q-learning começava com valores empatados e favorecia a primeira ação da lista. Inicializei cada estado com valor-prior de 1,25 para a ação de referência, deixando a exploração e o Q-learning corrigirem esse ponto de partida, e aumentei a recompensa de gol para 40 para alinhar a função de recompensa com o objetivo primário.

As quatro calibrações usaram as mesmas 500 sementes de avaliação:
| Prior da heurística | Recompensa de gol | Heurística (gols; retorno médio) | Política (gols; retorno médio) |
|---:|---:|---:|---:|
| 0 | 8 | 394/500; 17,907 | 371/500; 6,952 |
| 1,25 | 8 | 394/500; 17,907 | 481/500; 14,417 |
| 1,25 | 32 | 394/500; 36,819 | 484/500; 35,729 |
| 1,25 | 40 | 394/500; 43,123 | 491/500; 43,871 |

Comando final: `python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json`. Em 500 episódios de avaliação com sementes 100000–100499, a heurística fez 394 gols (78,8%) e a política treinada fez 491 (98,2%): 97 gols a mais, ou +19,4 pontos percentuais. O retorno médio foi 43,12 na heurística e 43,87 na política (+0,748). O Q-learning visitou 70 estados e o treino com avaliação levou 1,718 s na CPU. A GPU ficou sem uso porque a tabela é pequena e esse tempo não justifica cópia de dados ou setup CUDA. A execução preservada está em `execucoes/treinamento-q-20261230T201111Z/`.

O simulador foi aberto em Chromium via Playwright: a política carregou, os controles e os modos apareceram corretamente e a troca para espectador reiniciou a partida. O único erro de console foi um pedido de favicon inexistente; foi corrigido adicionando `simulador/favicon.svg`. A política foi avaliada no exercício sintético do treinador, não em 6 × 6; portanto, os 491 gols não são resultado do simulador web nem do grSim. Próxima etapa: rodar vários seeds e comparar política e heurística em partidas sintéticas pareadas, então validar dinâmica e replay contra grSim antes de qualquer alegação de desempenho em jogo.

Publicação: código, treinador e simulador no repositório público [Pogeu/CEFET-SSL](https://github.com/Pogeu/CEFET-SSL), commit `8012341`; a página do projeto e a cópia web estão no repositório privado `Pogeu/pogeu-site`, commit `0527a9d`, e no [simulador publicado](https://pogeu.com/projetos/robocup-ssl/simulador/).

## Correção — controle determinístico e rodada automática
O relato de que a partida repetia o mesmo padrão independente dos comandos apontou para a resposta do controle, não para falta de aleatoriedade. A primeira revisão havia introduzido uma variação aleatória de formação e decisões; removi esse mecanismo para manter cenários reproduzíveis. Também encontrei um erro de identificação: a interface dizia Azul #2, mas o índice usado selecionava Azul #3. O controle agora aponta para Azul #2.
No modo manual, WASD/setas movem o Azul #2 e definem a direção do chute com espaço; `P` faz o passe preditivo. O campo mostra a posição do robô e avisa quando ele está sem posse. Os outros robôs seguem a política selecionada e as regras de apoio, marcação e goleiro.
Depois de detectar gol, a simulação mostra o novo placar e pausa brevemente a bola. Em seguida, reinicia automaticamente outra rodada, conserva placar e cronômetro e devolve a posse ao Azul #2 no modo manual. `Nova partida` continua zerando placar e cronômetro.
No Chrome headless, confirmei que as teclas levaram o Azul #2 de `(−2,25; −1,65)` a `(3,09; −0,25)` m. O chute marcou 1–0; após a pausa, a rodada 2 começou com o placar preservado e a bola no Azul #2. É uma verificação funcional do simulador 2D, não uma medida de desempenho no grSim.
`npm test` passou nas quatro etapas: 10 verificações gerais, 10 da ponte/previsão, validação do goleiro e 30 formações, e testes 0.4.1 de domínio, passe, chute, marcação e goleiro. `npm run verificar` reproduziu 15/30 chegadas azuis sem previsão e 28/30 com previsão, com saída em `execucoes/verificacao-z4k1eZ/`. `node --check simulador/simulador.js` e `git diff --check` também passaram.
No primeiro teste público, o caminho sem versão de `simulador.js` ainda entregou um corpo antigo embora o contêiner e o staging tivessem os hashes novos. A URL versionada retornou o hash atual; fixei o script como `simulador.js?v=3fa5a52` para evitar a cópia antiga do cache. Após o rebuild final, Chrome headless carregou a política 12.000 episódios, moveu o Azul #2, marcou 1–0 e iniciou a rodada 2 com o placar preservado e a bola no #2. Não houve exceções de JavaScript.

## Simulador físico Webots e estratégia Python

O protótipo 2D no navegador continua disponível como demonstração de controle. Para a próxima linha de desenvolvimento, escolhi Webots entre os candidatos da imagem enviada: permite controlador em Python, tem GUI e documentação ampla, e é open-source. A lógica independente do simulador fica em `simulador/webots/estrategia.py`; `partida.py` adapta essa estratégia ao Supervisor e à física do Webots. O HTML não decide a partida Webots. O runner baixa e fixa `cyberbotics/webots:R2027a-ubuntu26.04` por Docker sem alterar drivers do host.

O mundo usa o plano X/Y, com Z para altura, e inclui bola, gols e 12 robôs. Os robôs ainda são cilindros controlados pelo Supervisor: não reproduzem rodas omni, dribbler, kicker, câmera nem árbitro SSL. Portanto, esta etapa valida a integração, a trajetória física da bola e o ciclo de gol/rodada; não é uma simulação fiel de hardware nem uma avaliação competitiva completa.

Falhas encontradas e corrigidas durante a integração:

- `xvfb-run` bloqueou até em uma execução curta do contêiner. O runner headless agora inicializa Xvfb diretamente.
- O primeiro campo usava X/Z como plano. No Webots isso fazia a bola cair para fora; campo, movimento e leitura da bola foram corrigidos para X/Y, com Z como altura.
- A velocidade do chute era anulada quando aplicada no mesmo passo que `resetPhysics()`. O controlador agora guarda o chute pendente e aplica a velocidade no passo seguinte. Uma breve proteção impede recaptura imediata durante o voo inicial.

`python3 simulador/webots/run.py --smoke-test` confirmou dois gols, placar 1–1, três rodadas iniciadas e duas transições automáticas para a rodada seguinte. A execução final está em `execucoes/webots-20261231T001331Z/`. Esse modo posiciona os cobradores perto do gol para verificar o ciclo, não mede taxa de gols em partida.

`python3 simulador/webots/comparar.py --seconds 30` executa automaticamente as políticas heurística e treinada na mesma cena determinística e grava os dois replays, logs, JSON de comparação e relatório Markdown em uma pasta exclusiva. Na execução final, ambas fizeram 4 gols em 4 chutes, terminaram 2–2 e iniciaram 5 rodadas. A heurística fez 2 passes e 2 trocas de posse; a política treinada fez 0 em ambas as métricas. Os dois replays e métricas ficam em `execucoes/webots-20261231T001334Z/` e `execucoes/webots-20261231T001341Z/`; a comparação está em `execucoes/comparacao-webots-20261231T001334Z/`. Um par de execuções não sustenta conclusão geral de superioridade; o resultado também mostra que o treino sintético 1 × 1 ainda não aprendeu a usar passe no 6 × 6.

O contêiner headless usa renderização Mesa por software e esta carga não demonstrou benefício da RTX 5060. A GPU permanece sem uso; drivers não foram alterados. O modo GUI foi implementado com controle do Azul #2 por WASD/setas, Espaço para chutar e `P` para passar, mas não pôde ser aberto nesta sessão por não haver `DISPLAY` nem socket X11. O comando para usar no desktop é `python3 simulador/webots/run.py --gui --mode manual`.

Próximas etapas: integrar um visualizador que reproduza `replay.json` no site; avaliar mais cenários pareados e separar métricas de passe, finalização, goleiro e marcação; então aprimorar o modelo físico de robô e treinar com estado/ações do Webots. Só medir GPU quando o workload em lote puder ser comparado com a CPU.
