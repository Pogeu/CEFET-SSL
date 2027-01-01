# CEFET SSL · Versão 0.5 experimental

## Pergunta

Como trocar a regra local de ataque por uma decisão que compare chute, passe e condução, coordene recebedores e marque ameaças sem introduzir aleatoriedade? A hipótese foi que uma estimativa de tempo de chegada, seguida por avaliação de valor esperado, abriria mais passes e criaria finalizações melhores.

## Pesquisa e método escolhido

As fontes recentes das equipes apontam para controle hierárquico e busca explícita de ações. Os TIGERs Mannheim separam a estratégia em plays, roles e skills; seu pipeline de passe gera candidatos, filtra opções inviáveis e avalia separadamente o sucesso do passe e o potencial de gol. O relatório de campeões de 2025 acrescenta critérios de interceptabilidade, pressão, chance de gol e execução. [Arquitetura dos TIGERs](https://www.tigers-mannheim.de/about-us/software), [ETDP 2025](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_TIGERs-Mannheim.pdf), [relatório dos campeões 2025](https://download.tigers-mannheim.de/papers/2025-RoboCup-Champion.pdf).

CMDragons usa a probabilidade de receber multiplicada pela probabilidade de marcar depois da recepção, prevê passes para a posição futura do aliado e organiza a defesa por ameaça. TIGERs também descreve intercepção sincronizada com o tempo de chegada da bola. Isso orientou o seletor de candidatos, o passe preditivo e a marcação por custo global. [CMDragons, AAMAS 2014](https://ifaamas.org/AAMAS/aamas2014/proceedings/aamas/p493.pdf), [intercepção de goleiro dos TIGERs](https://download.tigers-mannheim.de/papers/2023-RoboCup-Champion.pdf).

Aprendizado por reforço aparece em trabalhos de 2026: TRAPS descreve MARL com ambiente, currículo e recompensas próprios; RobôCIn descreve uma avaliação multicritério fuzzy de passes. São linhas ativas, mas não validam o Q-table 1 × 1 já existente neste projeto. O simulador de treino atual não representa companheiros, colisões nem a recepção física dos passes; por isso, a política aprendida continua experimental e não decide a V0.5. [TRAPS 2026](https://ssl.robocup.org/wp-content/uploads/2026/03/2026_TDP_TRAPS.pdf), [RobôCIn 2026](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_RoboCin.pdf).

## Implementação

- `treinamento/planejador_tatico.py` define estado imutável, candidatos de chute, passe, condução e proteção. O risco de interceptação compara tempos de chegada ao corredor; o passe extrapola velocidade do recebedor; o chute avalia 17 pontos da boca do gol; critérios e desempates são determinísticos.
- O valor do passe inclui recepção, avanço e chance de finalizar depois. Alvos atrás do ponto de lançamento são descartados para evitar passes curtos que saiam no sentido contrário ao chutador.
- A atribuição de marcação escolhe ameaças e busca a menor soma de tempos de deslocamento. Com até cinco defensores de linha, a enumeração exata cobre no máximo 5! permutações. O goleiro projeta o cruzamento da linha e respeita velocidade lateral.
- `support_target` distribui apoiadores por espaço, corredor de passe e distância dos rivais. `PossessionTracker` estima aproximação, alinhamento, aquisição, controle sustentado, disputa e perda com o limiar legado de 13 cm; ele ainda não substitui o modelo sintético de posse do Webots.
- O controlador Webots aceita `--policy-mode planner`. A opção padrão continua inalterada. Eventos `planner_decision` registram ação, alvo, receptor, utilidade e fatores usados.
- `treinamento/experimento_planejador.py` compara a heurística V0.4 e a V0.5 em 48 estados espelhados mais quatro casos de borda. O avaliador faz até dois lances de continuação, sem sorteio, com passo de 20 ms e velocidades próprias.

## Falhas e correções

1. A primeira avaliação dava zero gols porque o avaliador deixava o goleiro correr pelo campo. Limitei o goleiro à sua linha e acrescentei a continuação passe → recepção → finalização. Esse resultado é um modelo cinemático, não um jogo físico.
2. A primeira integração Webots não chutava: proteção repetida fazia o portador recuar. Proteção agora mantém o ponto atual; ações ofensivas positivas têm precedência.
3. Um ensaio seguinte disparou chutes através de robôs aliados e perdeu a bola. Robôs no campo passaram a contar como obstáculos de chute; chutes com utilidade baixa recebem penalidade.
4. O primeiro passe Webots chegava ao receptor, mas a trava geral de 350 ms impedia a posse. Passe remove essa trava e coordena o receptor previsto. No ensaio curto, o passe das 3,168 s foi recebido por Azul #6 às 3,264 s.
5. Reduzir a amostragem de 25 para 15 pontos na trajetória acelerou o cálculo, mas mudou ações perto dos limiares e zerou os gols no Webots. A alteração foi revertida; a resolução usada no par final foi mantida.

## Resultados

### Grade cinemática determinística

Ensaio gravado em `execucoes/v05-planejador-20261231T033655Z/`:

| Medida em 52 estados | Heurística V0.4 | Planejador V0.5 |
|---|---:|---:|
| Gols no avaliador | 0 | 6 |
| Passes completos | 16 | 40 |
| Valor médio do avaliador | 0,14273 | 0,40480 |

Esse avaliador compartilha hipóteses de alcançabilidade com o planejador; não é evidência independente de vitória. Ele não modela atrito, colisões completas, regras, contato do driblador ou latência do controlador.

### Par de 30 s no Webots R2027a

Artefatos finais em `execucoes/comparacao-webots-20261231T034355Z/`. Cada braço usa a mesma cena determinística; as duas equipes usam a política do braço.

| Métrica | Heurística | Planejador | Diferença |
|---|---:|---:|---:|
| Gols | 4 | 3 | −1 |
| Chutes | 4 | 3 | −1 |
| Passes tentados | 2 | 12 | +10 |
| Primeira posse por outro aliado após passe | 2 | 11 | +9 |
| Recuperações pelo próprio passador | 0 | 1 | +1 |
| Aquisições de posse registradas | 2 | 12 | +10 |
| Rodadas iniciadas | 5 | 4 | −1 |
| Conversão de chutes | 100% | 100% | 0 p.p. |

Correção da V0.5.1 por auditoria dos eventos. A versão inicial chamou 12 tentativas de recepções. Uma delas voltou ao próprio passador. O contador de posse também inclui aquisições sem mudança de equipe. O planejador terminou um gol abaixo no limite de 30 s. Esse par não sustenta trocar a política padrão. Os replays ficam em `execucoes/webots-20261231T034355Z/replay.json` e `execucoes/webots-20261231T034403Z/replay.json`. Consulte o [protocolo de confrontos](../validacao/PROTOCOLO.md) e a [revisão da literatura](../validacao/ESTADO_DA_ARTE.md).

### Verificações e máquina

- 17 testes Python em `treinamento/` e 4 testes Python do Webots passaram; `py_compile` passou.
- `npm test` passou: 10 verificações, 10 verificações da ponte/previsão, 30 formações de goleiro e regressões V0.4.1.
- `npm run verificar` reproduziu os dados históricos: 15/30 e 28/30 chegadas azuis; recortes e CSV foram regenerados em pasta exclusiva.
- `npm run experimento:dominio` passou e criou `execucoes/v04-20261231034646989/`; é uma referência de regressão V0.4, não a avaliação V0.5.
- Ubuntu 24.04.4, x86_64, Ryzen 7 5700G, 16 CPUs lógicas e 15,4 GiB de RAM. A RTX 5060 tem 8.151 MiB; `nvidia-smi` mostrou 0% de uso e 969 MiB ocupados.
- Em 300 decisões, a resolução restaurada mediu mediana 13,59 ms e p95 13,97 ms. Está abaixo do passo de 16 ms, com pouca margem. A GPU não foi usada: a decisão é pequena, serial e sensível à latência; não há benefício medido de transferência para GPU. Nenhum driver foi alterado.

## Decisão e próximos passos

Manter V0.5 como opção experimental `--policy-mode planner`, sem substituir a política padrão. Calibrar probabilidades de recepção com mais pares e diferentes formações Webots, medir tempo de decisão do ciclo completo, reduzir circulação sem diminuir conversão e incluir velocidade/atrito medidos da bola. Depois validar controle sustentado de posse com o estado real do simulador. Treinamento por reforço só deve avançar quando o ambiente multi-robô reproduzir recepção, colisões, goleiro e reinícios; GPU deve ser reconsiderada para lotes grandes, com benchmark CPU/GPU lado a lado.
