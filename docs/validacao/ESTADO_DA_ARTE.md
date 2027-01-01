# Como saber se a estratégia do CEFET melhorou?

Revisão técnica dirigida à RoboCup Soccer Small Size League (SSL), com literatura até a temporada de 2026. As referências são públicas. O objetivo é escolher experimentos para a nossa equipe de seis robôs em simulação. As evidências incluem código, descrições das equipes, trabalhos científicos, regras e registros de competição. Não fizemos uma revisão sistemática de todas as publicações.

**Decisão recomendada.** Priorizar um ambiente que permita ao adversário reagir, medir domínio antes de premiar passes e validar o resultado em jogos inéditos. Manter o planejador como candidato experimental. Usar GPU em buscas grandes de parâmetros, onde houve ganho medido. Para treino coletivo, primeiro validar o ambiente contra outros adversários e modelos da bola.

- [Protocolo local definido antes dos duelos](PROTOCOLO.md)
- [Diário, resultados e comandos do piloto](../relatorios/validacao_webots.md)
- [Reprodução da V0.3](../relatorios/interceptacao.md) e [experimentos anteriores da V0.5](../relatorios/planejador.md)

## 1. Que evidência pesa para cada pergunta?

Os [resultados oficiais de 2026](https://ssl.robocup.org/robocups/robocup-2026/robocup-2026-results/) colocam TIGERs Mannheim, RobôCIn e ER-Force nas três primeiras posições da Divisão A. A classificação orienta a busca por métodos. Hardware, manutenção, adversário e arbitragem também afetam o placar. Para atribuir um ganho a uma mudança específica precisamos de uma comparação controlada.

| Pergunta | Evidência adequada | Limite |
|---|---|---|
| O algoritmo escolhe o robô esperado? | Mesmo estado, entrada congelada, saída e invariantes verificáveis | O lance seguinte depende das novas ações |
| O passe chega fisicamente? | Simulação em malha fechada com pressão, atrasos e medição de contato | Uma retenção imposta pelo simulador pode garantir o sucesso |
| O modelo prevê o que ocorre em competição? | Jogos posteriores reservados, sem misturar quadros do mesmo lance entre treino e teste | Dados observacionais não revelam o que ocorreria sob outra política |
| A versão aumenta o desempenho coletivo? | Confrontos diretos com troca de lados, adversários inéditos e regras, depois análise de incerteza | O efeito pertence à distribuição de cenários avaliada |
| O componente explica a melhora? | Ablação que muda só aquele componente com controle de efeitos de interação | O melhor conjunto pode depender de mais de um componente |

### Como as equipes realmente testam

**TIGERs Mannheim.** No [ETDP 2022, §§2.3–2.4, pp. 9–12](https://ssl.robocup.org/wp-content/uploads/2022/04/2022_ETDP_TIGERs-Mannheim.pdf#page=9), a equipe extrai estados em JSON para simular novamente, executa testes de integração em CI e guarda gravações das falhas. Um teste de saída sem adversário exige gol em 11 s. Outros verificam etapas intermediárias e partidas entre IAs com árbitro automático. No [teste de interceptação do Sumatra, versão fixada](https://github.com/TIGERs-Mannheim/Sumatra/blob/496376d77d9e208736257f4410ad1dd5ca9cf72d/modules/sumatra-ai-integration-test/src/integrationTest/java/edu/tigers/sumatra/ai/integration/BallInterceptionsFullSimIntegrationTest.java#L63-L201), dez situações isolam a seleção do interceptador, tempos para alcançar a trajetória e o atacante, e estabilidade do ponto previsto. O adversário está desligado. Há evidência de verificação funcional, sem estimativa de taxa de domínio em disputa.

**UBC Thunderbots.** O [TDP 2023, §4.3](https://ssl.robocup.org/wp-content/uploads/2023/02/2023_TDP_UBC_Thunderbots.pdf#page=14) descreve cenários sem interface, avanço por passos e reprodução de falhas em pull requests e integrações. Naquela versão, partidas completas arbitradas em CI eram uma meta. No [teste de passe](https://github.com/UBC-Thunderbots/Software/blob/1a420636f3af584fb605f185c25a11764fabd4d5/src/software/ai/stp/play/passing_sim_test.py#L162-L277), seis configurações incluem bloqueios. A tática é forçada, há uma janela de 10 s para a bola sair de uma região de raio 0,4 m e a equipe recuperar posse. O limite configurado de 2,5 m/s na recepção usa [tolerância adicional de 0,2 m/s](https://github.com/UBC-Thunderbots/Software/blob/1a420636f3af584fb605f185c25a11764fabd4d5/src/software/gameplay_tests/validation/friendly_receives_ball_slow.py#L36-L42). O [teste do goleiro](https://github.com/UBC-Thunderbots/Software/blob/1a420636f3af584fb605f185c25a11764fabd4d5/src/software/ai/stp/tactic/goalie/goalie_tactic_test.py#L136-L163) distingue segurança, a bola nunca deve entrar, de progresso, o goleiro deve chegar à área. Lemos o código dessas equipes. As suítes externas não foram executadas aqui.

**ER-Force.** O [ETDP 2022, §5, fig. 8](https://ssl.robocup.org/wp-content/uploads/2022/04/2022_ETDP_ER-Force.pdf#page=12) separa o estado verdadeiro da simulação, detecções e estimativas do rastreador. O perfil realista foi parametrizado com logs de 2019. Atraso, variação temporal, oclusão e perda de informação são relevantes. O drible também tem simplificações. Para o CEFET, separar a verdade usada pelo avaliador da observação entregue ao controlador evita que este use posições perfeitas durante uma oclusão.

**RobôCIn.** No [ETDP 2026, §§4.2–4.3, tabelas 2–3](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_RoboCin.pdf#page=14), os autores executaram dez partidas completas no Simulator-CLI com SSL Game Controller. Compararam um modelo multiplicativo e uma arquitetura com classificação multicritério fuzzy, FTOPSIS-Class. A nova versão registrou **6 vitórias, 3 empates, 1 derrota e 12–3 em gols**.

| Média publicada por jogo | Anterior | Nova |
|---|---:|---:|
| Passes completos / tentados | 15,8 / 31,3 | 20,7 / 36,9 |
| Acerto de passes | 50,48% | 56,10% |
| Chutes | 13,9 | 11,3 |
| Conversão | 2,16% | 10,62% |

O ganho observado de 5,62 pontos percentuais no passe veio com menos chutes e mais gols. São números reportados pelos autores. Os dez jogos contra essa referência não isolam o efeito de cada critério, nem fornecem uma taxa universal para nossa Divisão B. Sem resultados brutos por partida, não calculamos intervalo pareado para essa tabela.

## 2. Dados, simuladores e regras

### O que comparar com a liga

A referência de seis robôs é a Divisão B do [regulamento divulgado pela SSL para 2026](https://ssl.robocup.org/rules/). A [edição consultada, de 19/09/2026](https://robocup-ssl.github.io/ssl-rules/sslrules.html), define campo, equipamentos, drible excessivo e velocidade da bola. Para repetir um estudo, arquivar versão e hash do regulamento, pois a URL pode mudar.

| Item | Referência SSL | Modelo local avaliado | Efeito possível |
|---|---|---|---|
| Campo e equipes | B, 9 × 6 m, até 6 por equipe | 9 × 6 m, 6 × 6 | Escala básica próxima. Resultados da Divisão A exigem adaptação |
| Diâmetro da bola | 43 mm | 90 mm | Muda contato, bloqueio e instante de cruzamento |
| Diâmetro máximo do robô | 180 mm | Corpo cilíndrico de 190 mm e projeção frontal visual | Distorce folgas entre jogadores |
| Largura da meta | 1 m | Critério do Supervisor de ±0,55 m para o centro da bola | Gols perto da trave pedem revisão de geometria e cruzamento integral |
| Velocidade da bola lançada | Limite de 6,5 m/s em 3D | Comando legado de 8 m/s, piloto também a 6,5 | Comando e velocidade medida precisam ser registrados separadamente |
| Drible | Até 1 m em linha reta desde o início do contato até separação observável | Bola reposicionada a 16 cm enquanto há dono | Pode premiar condução longa sem disputa |
| Arbitragem | Estados oficiais e restrições de área, parada e reinício | Gol, pausa e nova saída simplificada | Contagem de rodadas é uma verificação funcional |

Fontes locais para conferir as dimensões e ações — [mundo](../../simulador/webots/worlds/cefet_ssl.wbt), [corpo do robô](../../simulador/webots/protos/SSLRobot.proto), [controlador](../../simulador/webots/controllers/partida/partida.py) e [planejador](../../treinamento/planejador_tatico.py). Os limites do planejador também divergem da execução. Por exemplo, considera 2,2 m/s para o goleiro e o controlador pede no máximo 1,25 m/s. A previsão de passe adota 5,5 m/s e a execução varia de 4,4 a 6,2 m/s. Medir antes de ajustar os pesos.

### Fluxo de validação recomendado

1. **Logs reais.** A [coleção da liga](https://ssl.robocup.org/collected-data/) e o [formato SSL_LOG_FILE](https://ssl.robocup.org/game-logs/) incluem mensagens com tempo de visão, arbitragem e rastreamento conforme disponíveis. Manter por partida os hashes, relógios de captura e recepção, conversão de milímetros para metros, orientação, identificação, lacunas e critérios de descarte. O [prefixo disponível](../../dados/The-Bots-ITAndroids.prefixo.gz) cobre somente parte de uma partida. Os [três recortes já analisados](../relatorios/visao.md) servem a regressão.
2. **Reprodução e contrafactual.** Reproduzir a mesma visão para comparar alvos ou estimativas. Para saber se a ação mudaria o placar, iniciar uma simulação do estado extraído, fornecer histórico suficiente ao rastreador e permitir que ambos os lados reajam. Um replay de trajetória fixa contém só uma continuação observada.
3. **Duas implementações.** Manter o Webots para inspecionar física e falhas. Usar grSim ou ER-Force como segunda avaliação pela [interface de simulação SSL](https://github.com/RoboCup-SSL/ssl-simulation-protocol). O protocolo permite extensões do simulador. Antes do pareamento, comparar estados iniciais observados, tempo, atrito, controle do driblador e convenção de ângulos. Isolar administradores de cenário dos comandos de equipe. Um adaptador por simulador deve expor o mesmo contrato de estado, ação e relógio.
4. **Partidas arbitradas.** Integrar [SSL Game Controller](https://github.com/RoboCup-SSL/ssl-game-controller) e árbitro automático compatível. No [torneio virtual de 2021](https://ssl.robocup.org/robocups/robocup-2021/robocup-2021-virtual-tournament/) a liga combinou controle de jogo, arbitragem automática e gravação. Os [desafios históricos de 2021](https://robocup-ssl.github.io/ssl-hardware-challenge-rules/rules.html) fornecem formações de referência. Para pesquisa conservar todas as tentativas, inclusive falhas, mesmo quando uma competição utiliza a melhor.

## 3. Da percepção à decisão

As expressões a seguir são propostas de modelagem para o CEFET, com unidades em metros, segundos e radianos. As fontes indicam a motivação e os testes de referência. As aproximações precisam ser identificadas no simulador.

### 3.1 Bola e rastreamento

Extrapolar com velocidade constante dá a posição **b(t) = b₀ + v₀t**. Para uma bola rolando em linha reta com desaceleração constante positiva a, usar **s(t) = v₀τ − aτ²/2**, com **τ = min(t, v₀/a)** e v₀ representando aqui o módulo da velocidade. É preciso tratar repouso, mudança de direção, escorregamento e colisões separadamente. Estimar velocidade com amostras de uma bola e testar contra outra destrói a interpretação do erro.

Os [TIGERs 2026, §§2.3–2.4 e 3.2](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_TIGERs-Mannheim.pdf#page=5) ajustam o modelo por erro de reprojeção, usam mediana a partir de 31 amostras e alertam o operador quando a divergência passa de 20%. Preferem não substituir diretamente os parâmetros durante o jogo. Também estimam capacidade de movimento adversária com registros anteriores. Os limiares pertencem a esse sistema.

No CEFET, a [análise fora dos recortes](previsao.json) mostra candidatos alternando de posição na lista da mesma câmera. Próxima ablação — primeiro candidato, candidato mais próximo da previsão e associação com incerteza. Um filtro pode calcular a inovação **r = z − Hx̂** e aceitar candidatos por **rᵀS⁻¹r**, em que S é a covariância da inovação. Ajustar ruído e limiar em partidas de calibração, manter hipótese de perda e readquirir após lacunas. Avaliar contra anotação independente ou estado verdadeiro, com erro mediano, p90, cobertura e tempo de recuperação. O filtro que rejeitar toda observação difícil deve perder cobertura no relatório.

### 3.2 Interceptação e domínio

No [ETDP RobôCIn 2025, §5](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_RoboCIn.pdf#page=13), a equipe procura a interceptação mais cedo com tempo para preparar a recepção e evita trocar o alvo quando já está perto. No CEFET, para cada tempo t da trajetória calcular

$$
m_i(t) = t - T_i(b(t)) - L_i - T_{preparo}.
$$

T é o menor tempo de chegada do robô i, L inclui captura, decisão e comando. Uma cota otimista partindo do repouso e sem frear no ponto é **T(d) = √(2d/a)** enquanto **d ≤ v²/(2a)**, e **T(d) = v/a + (d − v²/(2a))/v** depois de atingir a velocidade limite v. Isso vem da integração de aceleração constante, não inclui orientação, obstáculos nem velocidade inicial. Para receber com velocidade compatível, impor também restrições finais. Se translação e giro puderem ocorrer juntos, o máximo dos dois tempos é uma cota inferior.

Buscar o primeiro trecho onde a margem se torna positiva e refinar a transição. Bisseção sobre todo o horizonte pode saltar uma primeira janela quando o robô passa perto da bola e depois fica para trás. Comparar os tempos de todos os rivais. Medir atraso até interceptação, mudanças de responsável e oscilação do alvo em metros por segundo.

**Separar cinco observações.** Chegada histórica a 13 cm, alinhamento frontal, contato, retenção por 200 ms e próxima ação útil. O [modelo geométrico da V0.4](../relatorios/dominio.md) usa erro angular ≤0,22 rad, velocidade relativa ≤0,65 m/s, vantagem >2 cm e invalidação por perda de visão >150 ms. É uma estimativa. Na geometria do Webots atual, os raios somam 14 cm. O limiar legado de 13 cm fica dentro da soma dos raios, e a condução imposta fica a 16 cm. Transferir diretamente esse limiar produziria falsos negativos até com contato externo ideal.

A [RobôCIn 2023, tabela 2](https://ssl.robocup.org/wp-content/uploads/2023/02/2023_ETDP_RoboCIn.pdf#page=6) relata, no ensaio de passes de robôs autônomos, 12/15 acertos no receptor e 7/15 no driblador. A diferença justifica instrumentar a região de contato. Para o CEFET, usar o estado de contato do simulador e impedir reposicionamento artificial durante a avaliação. Ensaiar aproximação lateral, rebote, bola parada, disputa, visão perdida e toque de primeira. O último exige métrica própria, pois um redirecionamento correto pode durar menos de 200 ms.

### 3.3 Passe preditivo e apoio

Os [TIGERs 2025, §§2.3–3.3](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_TIGERs-Mannheim.pdf#page=9) avaliam a interceptabilidade ao longo da trajetória com regiões alcançáveis e associam o passe observado a planos recentes, considerando receptor, tempo e posição. Os 70% do texto são meta de adaptação de risco. Na [RobôCIn 2026, §4.2](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_RoboCin.pdf#page=10), uma grade recebe critérios de chegada, pressão, distância e abertura do gol, comprimento, interceptação e redirecionamento. A classificação em três níveis, espaçamento e histerese reduzem disputas por um mesmo ponto e trocas excessivas.

Para um candidato q, resolver iterativamente **q = pᵣ + vᵣ T_bola(q)** sob limites de velocidade e campo. Verificar convergência e rejeitar destinos fora da trajetória física. Ao longo de cada posição s do corredor, medir a folga **M = minᵢ,ₛ[Tᵢ(s) − T_bola(s)]** sobre rivais. Margem negativa indica bloqueio possível. A margem do recebedor tem o sinal oposto. Amostrar também onde a bola passa perto do raio de um rival. Um passo grosseiro pode saltar o único ponto interceptável.

Um valor para comparação é **U = p(rec) × V(estado após recepção) − [1 − p(rec)] × custo(perda) − λ × tempo**. Na continuação, modelar a chance de chute e a qualidade esperada dele. Pela regra do produto, P(receber e marcar) = P(receber) P(marcar | receber). Um produto de duas notas arbitrárias não adquire automaticamente esse significado. Avaliar a política por valor das sequências e não premiar toda troca curta igualmente. A [V0.5](../../treinamento/planejador_tatico.py) usa heurísticas de alcançabilidade e utilidade sem calibração empírica.

Para cada lançamento salvar plano, executante, receptor, instante, alvo e velocidade executada. Distinguir posse de outro aliado, posse do destinatário, erro espacial e temporal no destino, retenção e ação seguinte. A posse atual do Webots pode ser concedida a até 17 cm com velocidade da bola abaixo de 3,8 m/s, sem conferir orientação. Um passe pode ser creditado antes de completar uma distância plausível. Reportar a distribuição de distância e duração, devoluções e recuperações pelo próprio passador.

### 3.4 Chute e qualidade da oportunidade

Projetar os intervalos angulares ocupados por cada obstáculo na boca do gol. Para obstáculo circular de raio efetivo R à distância d > R, a meia abertura é **arcsen(R/d)**. Unir intervalos sobrepostos, limitar às traves e descontar deslocamento possível até a chegada da bola. A abertura livre pode alimentar um modelo de probabilidade de gol por chute, xG. Comparar contra mirar no centro e contra o seletor discretizado atual.

A [KIKS 2026, §§3.1–3.3, tabela 2](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_KIKS.pdf#page=5) treinou com 820 chutes de 44 jogos de 2023–24 e validou em 17 jogos de 2025, com lacunas nos logs. No LightGBM, acrescentar número de adversários e fração livre do gol à posição do chutador elevou a área sob a curva ROC de 0,723 a 0,768 e sob precisão–revocação de 0,492 a 0,620. A regressão logística com as três variáveis obteve ROC 0,779 e PR 0,453. A conclusão depende da métrica.

Para ordenar chutes, usar ROC e PR com prevalência do gol. Para verificar se previsões de 0,7 viram gol em cerca de 70% dos casos, usar [diagrama de confiabilidade](https://proceedings.mlr.press/v70/guo17a.html) e escore de Brier **média de (p − y)²**, onde y vale 1 para gol e 0 para outro desfecho. Comparar a um preditor baseado na prevalência do treino. Separar jogos por temporada antes de ajustar parâmetros. Registrar ainda chutes por posse, gols por posse e xG cedido. Um conjunto só com gols não discrimina bloqueios.

### 3.5 Goleiro, marcação e controle de movimento

**Goleiro.** Na [análise dos TIGERs de 2023, §5.1 e fig. 12](https://ssl.robocup.org/wp-content/uploads/2023/04/2023_ETDP_TIGERs.pdf#page=12), um chute de 6,5 m/s a 4 m dá cerca de 0,75 s no modelo com atrito. A distância alcançável nesse tempo passa de 0,452 m para 0,835 m ao permitir cruzar o ponto de interceptação em movimento. É uma previsão cinemática. A taxa de defesas precisa ser medida.

No nosso planejador, a projeção até a linha de gol e a desaceleração ao se aproximar do alvo podem custar tempo. Testar a primeira interseção com a faixa do goleiro. Com velocidade constante e profundidade fixa, **t = (x_g − x_b)/v_x** e **y = y_b + v_y t**. Descartar bola se afastando, velocidade longitudinal próxima de zero e cruzamentos no passado. Para desaceleração, resolver o instante na trajetória ajustada e verificar se a bola para antes. Recalcular após desvios. Se a distância ao y previsto, descontado o alcance do corpo, exceder a distância alcançável em t menos latência, registrar chute inalcançável segundo o modelo.

Comparar goleiro parado, seguidor da bola, projeção atual e passagem sem frear. Repetir os mesmos lançamentos variando posição, ângulo, velocidade, atraso e desvio do chute. Medir separadamente acerto do alvo sem goleiro, alcance previsto, deslocamento real, contato antes da linha, gol evitado no par, rebote e posse após 1 s. Um chute para fora sozinho não é defesa. Reservar casos sem chute para medir saídas precipitadas e perda de cobertura.

**Defesa coletiva.** O [CMDragons 2015, §§4–5 e tabela 2](https://www.cs.cmu.edu/~mmv/papers/15robocup-cmdragons15.pdf#page=10) considera primeiro o risco do portador, depois possíveis receptores e a cobertura angular. Em seis partidas de competição reportou 194 passes completos em 245 tentativas e 48 gols em 148 chutes. É um registro descritivo sob regras anteriores. A [ZJUNlict 2024, §§3.2–4](https://ssl.robocup.org/wp-content/uploads/2024/04/2024_ETDP_ZJUNlict.pdf#page=10) trata finalização de primeira, defesa em relação às traves e ensaios isolados de chute e drible. Para o CEFET, transpor o desenho dos ensaios para simulação, conservando velocidade e direção como variáveis independentes.

Para desacoplar ameaça e execução, estimar a urgência **wⱼ = P(passe chegar a j) × P(gol na sequência | recepção por j)** e dar ao portador um risco direto. Construir tarefas como pressionar, fechar linha de passe, cobrir trave e marcar receptor. Para atribuição um a um minimizar **Σᵢ [wⱼ Tᵢⱼ + λ 1(j ≠ j_anterior)]**, com j a tarefa atribuída a i, custo proibitivo para alvo ilegal e tarefas de reserva. Com cinco jogadores e cinco tarefas há apenas 120 permutações. Ao selecionar menos tarefas que ameaças, cobrar também o risco que fica sem cobertura. Isso evita premiar o abandono de tarefas difíceis.

Testar marcação fixa, marcação por distância, atribuição por tempo e atribuição com penalidade de troca. Medir tempo de receptor livre em zona perigosa, finalizações de primeira cedidas, trocas por minuto e erros de dupla marcação. Separar cruzamentos que exigem troca de casos de oscilação em torno de empate. Aumentar λ reduz trocas e pode atrasar a reação a um novo portador.

**Navegação.** A escolha do alvo também pode gerar trajetórias irregulares. [Machado et al., RoboCIn/UFPE](https://arxiv.org/pdf/2404.15410#page=9) avaliam navegação individual com SAC, repetição da ação por vários ciclos e regularização de suavidade. A variação acumulada do alvo (CPAD) difere da distância percorrida pelo robô. Comparar no mesmo percurso duração, distância real, colisões, folga mínima, variação de alvo e aceleração. Um comando congelado é suave e pode falhar na tarefa.

## 4. Onde treinar e qual hipótese testar

O [treino existente](../../treinamento/) é uma referência discreta. No Q-learning a atualização para uma transição não terminal é

$$
Q(s,a) \leftarrow Q(s,a) + \alpha [r + \gamma \max_{a'} Q(s',a') - Q(s,a)].
$$

Em estados terminais o valor futuro é zero. A tabela compartilha estimativas entre situações que caem na mesma célula. Se dois estados pedem passes para jogadores diferentes e a representação não inclui os receptores, a mesma decisão será usada nos dois. O conjunto de ações também precisa permitir escolher o destinatário. O resultado de um treino individual não demonstra coordenação de seis jogadores. Ver [Watkins e Dayan, 1992](https://www.gatsby.ucl.ac.uk/~dayan/papers/cjch.pdf) para as hipóteses de convergência. Adversários que mudam durante o treino tornam o ambiente não estacionário do ponto de vista de um agente individual.

| Trabalho | Protocolo reportado | O que aproveitar e o que verificar |
|---|---|---|
| [Martins et al., rSoccer, §§4–5](https://arxiv.org/pdf/2106.12895) | Decompõe habilidades, incluindo chegada orientada, obstáculos, drible e passe. Cinco execuções por método em cada ambiente, orçamentos de 10 ou 20 milhões de passos | Começar com habilidade e critério terminal explícitos. Comparar dispersão entre treinos, sem transportar o orçamento como requisito |
| [TurtleRabbit 2026, §4.4, tabela 2](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_TDP_TurtleRabbit.pdf#page=14) | Manutenção de posse 3 × 2 discreta, 128 treinos. TASAC registra ocorrência de passe em 78/128 e com Expert Weaving em 127/128 | Ocorrência passa de 60,9% para 99,2%. Para inferir eficiência precisamos de tentativas, recepções, avanço e perdas. MASAC retém a posse por mais tempo nessa tabela |
| [TRAPS 2026, §§2.4–4](https://ssl.robocup.org/wp-content/uploads/2026/03/2026_TDP_TRAPS.pdf#page=6) | MAPPO, crítico centralizado no treino, observação local na execução, currículo e autojogo em Isaac Lab com RTX 4070 Ti SUPER. Avaliação 3 × 3 contra perseguidor da bola que chuta | Evidência qualitativa em replays e curva de recompensa. A equipe relata entradas indevidas na área. Recompensas negativas sozinhas não garantem conformidade |

### Experimento proposto para aprendizado

1. **Predição supervisionada primeiro.** Construir exemplos por tentativa com informação disponível até o comando. Prever retenção e risco de gol contra. Comparar regressão logística, árvores e o escore manual em jogos separados por data. Registrar quando o gerador de ações não ofereceu um bom passe. Dados de ações já escolhidas deixam sem rótulo as alternativas descartadas.
2. **Aprender apenas uma escolha.** O planejador gera ações legais, um modelo as ordena e o controle executa. Comparar pesos atuais, modelo aprendido e modelo com retorno ao planejador sob incerteza. Medir frequência desse retorno. Manter bloqueios explícitos de área e regras em todas as políticas.
3. **Progressão.** Recepção 1 × 0, pressão 1 × 1, passe 2 × 1, retenção 3 × 2, transição 3 × 3 e jogo 6 × 6. Só promover se a habilidade anterior continuar funcionando contra formações reservadas. Penalizar perda e infrações. Medir saldo em partida independentemente da recompensa de treino para detectar exploração de atalhos.
4. **Cooperação.** Se faltar coordenação, comparar o híbrido com [MAPPO](https://arxiv.org/abs/2103.01955). O crítico pode usar contexto global no treino. Cada ator recebe apenas observações disponíveis no jogo. Usar adversários congelados de diferentes gerações, um defensivo, um de pressão e equipes inéditas. A [avaliação de generalização multiagente de Leibo et al.](https://proceedings.mlr.press/v139/leibo21a.html) motiva separar populações de treino e teste. Essa referência é metodológica, sem resultado para SSL.
5. **Custo.** Comparar CPU e GPU com as mesmas observações, lotes e políticas. Separar geração de estados, transferência, atualização e inferência com lote unitário. Medir passos de ambiente por segundo, tempo até atingir uma meta fixa em validação, memória e p95/p99 de decisão. Sincronizar a GPU antes de cronometrar término. Inferência durante a simulação tem restrição de latência diferente do treino vetorizado. No [ensaio local](PROTOCOLO_GPU.md), a RTX 5060 acelerou a busca de 16.641 pares de parâmetros, mas perdeu na previsão unitária. O modelo ajustado piorou o erro médio posterior. Os [dados brutos](ajuste_gpu.json) são do ajuste da trajetória, sem treino de rede.

## 5. Quando podemos dizer que uma versão melhorou?

O [protocolo deste piloto](PROTOCOLO.md) fixa três posições e testa o próprio instrumento de medida. O desenho abaixo é a proposta confirmatória. Ainda requer outra amostra.

**Unidade experimental.** Sortear uma formação e uma trajetória de perturbações por bloco, fixar adversário, permutar cor e saída. Para uma comparação direta, computar o saldo de B contra A em cada uma das quatro partidas e tirar a média no bloco. Para um painel de oponentes, definir **Dᵢ = saldo(B, i) − saldo(A, i)** contra o mesmo oponente no mesmo bloco. Usar duração fixa e publicar os critérios de interrupção. Separar cada adversário e a média com pesos definidos antes do teste. Tratar partida como agrupamento para lances de um mesmo log. Quatro espelhamentos, doze robôs e milhares de passos não multiplicam o tamanho da amostra independente.

**Pareamento.** A identidade **Var(B − A) = Var(B) + Var(A) − 2 Cov(A,B)** explica quando a mesma perturbação reduz variância. Correlação negativa pode aumentar a incerteza. Usar geradores independentes por fonte de ruído, indexados por bloco, instante e entidade. Consumir uma sequência em ordens diferentes após o primeiro desvio de trajetória quebra o pareamento. Ver [Glasserman e Yao, 1992](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf).

**Tamanho e incerteza.** Fixar antes do teste uma diferença mínima útil δ em gols por jogo de duração definida, erro tipo I e potência. Para uma média pareada aproximadamente normal, uma primeira estimativa com teste bilateral a 5% e potência de 80% é **n ≈ [(1,96 + 0,84) s_D / δ]²**, com desvio dos blocos obtido em amostra piloto independente e arredondamento para cima. Isso vem de exigir δ dividido pelo erro padrão da média pelo menos igual à soma dos dois quantis normais. Para muitos zeros, simular a potência com blocos inteiros da distribuição piloto. A variação entre treinos também precisa de réplicas próprias.

Reamostrar blocos completos dentro dos estratos, conservar o pareamento, recalcular o agregado e apresentar o intervalo percentil de 95% e os dados por oponente. Em RL, incluir a variabilidade de sementes de treino. Para múltiplas tarefas de escalas distintas, normalizar em referências predefinidas e relatar também média interquartil e probabilidade de melhora como em [Agarwal et al., NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/file/f514cec81cb148559cf475e7426eed5e-Paper.pdf). Três posições escolhidas à mão não sustentam essa inferência.

**Regra proposta de promoção.** Fixar uma métrica primária, a margem útil e tolerâncias de regressão em faltas, latência, posse e desempenho por adversário antes de selecionar o teste final. Exigir que o limite inferior do intervalo do ganho primário ultrapasse a margem e que os limites de regressão sejam respeitados. Manter um resultado inconclusivo quando o intervalo incluir efeitos úteis e prejudiciais. Selecionar hiperparâmetros só na validação. Se o teste orientar um novo ajuste, congelar outro conjunto. Conservar falhas de infraestrutura e jogos travados com diagnóstico separado. Relatar o número de falhas por política.

## 6. Ordem de implementação

| Prioridade | Entrega | Verificação que permite avançar |
|---|---|---|
| 1 | Geometria da Divisão B, velocidade medida, atrito e goleiro em movimento | Chutes idênticos com e sem goleiro, contatos verificados, alcance previsto versus observado, resultados mistos em desafios de dificuldade graduada |
| 2 | Contato frontal, domínio e perda sem reposicionar continuamente a bola | Distinguir desvio, recuperação própria, recepção mantida e ação seguinte sob pressão. Testes espelhados e exemplos anotados |
| 3 | Associação das detecções e previsão com incerteza | Menor erro e latência de recuperação sem perder cobertura em outras partidas |
| 4 | Recepção preditiva, chute e marcação por tempo | Uma ablação por componente e depois interações passe × apoio e goleiro × marcação. Avaliar qualidade das chances e gols cedidos |
| 5 | Partidas arbitradas e segundo simulador | Confirmar saldo, infrações e custo contra um painel fixo de adversários em cenários reservados |
| 6 | Modelo aprendido e treino vetorizado | Ganho sobre o planejador congelado, com orçamento e incerteza publicados. Sem ganho, conservar a política anterior |

O [diário da V0.5.1](../relatorios/validacao_webots.md) distingue o que já foi medido das hipóteses desta agenda.
