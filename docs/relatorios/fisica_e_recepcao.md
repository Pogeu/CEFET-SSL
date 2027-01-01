# CEFET SSL V0.6 experimental · da decisão ao contato

1º de janeiro de 2027. Trabalho exclusivamente em simulação, sem alterar a política padrão da V0.5.1. A V0.6 roda pelo [laboratório Webots](../../simulador/webots/laboratorio.py) em um [mundo próprio](../../simulador/webots/worlds/laboratorio.wbt). As saídas de cada execução têm uma pasta exclusiva. Não enviamos comandos para robôs físicos, não alteramos drivers e não publicamos no site.

**Decisão de engenharia.** Usar a recepção com frenagem como referência experimental para jogo aberto. Continuar testando a cobertura de trave. Manter a política aprendida na condição de sugestão com veto tático. Os ganhos de saldo no modelo simplificado 3 × 3 ainda não se repetiram com regularidade no Webots 6 × 6. As baterias curtas revelaram pouca finalização.

[Fundamentação e fontes](../validacao/ESTADO_DA_ARTE.md) · [Protocolo de física](../validacao/PROTOCOLO_FISICA.md) · [Desenho dos duelos](../validacao/DUELOS.md) · [Treino e avaliação na GPU](../validacao/MAPPO.md)

## 1. Física, contato e goleiro

O controlador antigo mantinha a bola a 16 cm do robô, reposicionava no chute, inferia posse pela proximidade e congelava a defesa após o chute. No [Supervisor V0.6](../../simulador/webots/controllers/laboratorio/laboratorio.py) a bola só muda de posição por reposição na preparação do lance ou reinício. O motor do Webots resolve impactos com o piso, corpos e postes. Usamos passo de 8 ms, bola de 43 mm, robô cilíndrico de 180 mm e abertura de 1 m. A regra de gol interpola a primeira passagem da bola inteira pela linha, considerando largura no plano do campo. Não testamos chutes aéreos. Ver [regulamento SSL](https://robocup-ssl.github.io/ssl-rules/sslrules.html).

O [modelo de movimento](../../simulador/webots/fisica.py) aplica desaceleração horizontal constante de 0,6 m/s², limitada para evitar inversão. Na [rolagem livre](../../execucoes/v06-fisica-20270101T170317259855Z/rolagem.json), com 1, 3 e 6,3 m/s, a distância observada aos 0,8 s excedeu a solução contínua em 1,92 mm nos três casos. É o erro esperado ao integrar com a velocidade do início de cada passo, a × tempo × passo / 2. Isso verifica a implementação. O atrito real de um carpete continua por medir.

Na primeira bateria, os desvios visíveis não geraram contatos na telemetria. O ID consultado não identificava o outro corpo como esperávamos. A correção cruza pontos globais dos dois sólidos acima do piso e no mesmo passo. A primeira tentativa falha ficou preservada localmente em `execucoes/v06-fisica-20270101T170241239882Z`. A bateria corrigida tem 40 lançamentos por estratégia, dos quais 28 entram sem goleiro. Só contamos como defesa quando houve toque do goleiro e a bola saiu ou permaneceu em campo após o período de observação. Não somamos chutes errados ou bloqueados pela trave no controle.

| Estratégia | Defesas entre 28 elegíveis | Gols após toque | Rebotes entre defesas |
|---|---:|---:|---:|
| Seguir a bola | 4 | 4 | 4 |
| Projetar na linha de gol com frenagem | 4 | 20 | 4 |
| Interceptar em movimento no plano do goleiro | 24 | 0 | 20 |

[Resumo](../../execucoes/v06-fisica-20270101T170317259855Z/resumo.json) e [160 trajetórias](../../execucoes/v06-fisica-20270101T170317259855Z/defesas.jsonl). A projeção no plano usa a distância à frente do goleiro e rejeita bolas que param antes dele. A limitação atua no comando de velocidade e aceleração. Colisões podem produzir deslocamentos adicionais no corpo.

**Segunda hipótese.** Os quatro gols restantes vieram da lateral. Acrescentamos recuo em ângulo agudo para cobrir a trave. Seguindo o [plano da extensão](../validacao/COBERTURA.md), repetimos os 40 lançamentos e adicionamos 32. Nos [216 ensaios](../../execucoes/v06-cobertura-20270101T170521181723Z/defesas.jsonl), 60 lançamentos entraram no controle. O goleiro no plano defendeu 32 e o de cobertura, 44. O ganho veio das três novas geometrias agudas, quatro defesas adicionais em cada. Nos casos antigos foram 24 para ambos. Com cobertura ainda ocorreram 16 gols após toque e nenhuma recuperação sustentada entre as 44 defesas. O [resumo](../../execucoes/v06-cobertura-20270101T170521181723Z/resumo.json) registra 36 rebotes. O próximo ajuste deve controlar o sentido do desvio.

## 2. Domínio e passes

A chegada a 13 cm continua registrada. Para o evento de posse a [máquina de estados](../../simulador/webots/fisica.py) exige toque frontal, geometria compatível, velocidade relativa até 0,65 m/s e 200 ms de evidência. Uma disputa ou perda de visibilidade invalida a evidência. O driblador usa um servo de velocidade em torno da face, sem teletransportar a bola. É uma aproximação de atuação, sem torque, deformação, rodas ou simulação completa do hardware. O teste de perda visual é unitário. No Webots os jogadores recebem estado do Supervisor sem ruído.

Nos [48 ensaios específicos](../../execucoes/v06-recepcao-20270101T221312472641Z/resumo.json), a bola livre teve 8/8 contatos frontais e 0/8 retenções. Com o servo condicionado à baixa velocidade ou com amortecimento imediato após toque, houve 8/8 retenções por modo e nenhuma aquisição em oito negativos por modo. Os cenários simples não distinguiram os servos. As disputas em movimento revelaram um limite do controle.

A primeira bateria de centro produziu só um passe em 36 episódios. No [jogo aberto](../../execucoes/v06-transicao-20270101T221339253733Z/jogos.jsonl), o alvo indicado continuou se deslocando ao receber. No primeiro episódio, entre os ciclos 120 e 150, a bola chega perto do destinatário e desvia. Testamos em conjunto a antecipação da frenagem pela distância de parada, a interrupção da perseguição e o amortecimento por toque frontal. [Protocolo e limitações](../validacao/RECEPCAO.md).

| Condição | Episódios | Domínio do destinatário / passes | Rápidos | Posse rival | Episódios com acerto | Gols totais |
|---|---:|---:|---:|---:|---:|---:|
| [Jogo aberto anterior](../../execucoes/v06-transicao-20270101T221339253733Z/resumo.json) | 36 × 8 s | 5/67 | 4 | 32 | 5 | 0 |
| [Jogo aberto com frenagem](../../execucoes/v06-aproximacao-20270101T221552387030Z/resumo.json) | 36 × 8 s | 41/57 | 41 | 9 | 29 | 1 |
| [Formações reservadas anteriores](../../execucoes/v06-reserva-20270101T221719614498Z/resumo.json) | 8 × 16 s | 0/26 | 0 | 12 | 0 | 0 |
| [Formações reservadas com frenagem](../../execucoes/v06-reserva-freio-20270101T221738714375Z/resumo.json) | 8 × 16 s | 19/25 | 19 | 3 | 8 | 1 |

Domínio é a primeira posse sustentada depois do passe e antes de encerramento ou novo lançamento. Rápido significa até o tempo de voo previsto mais 0,5 s. Para a análise temporal usamos o quadro anterior ou coincidente com o lançamento a cada 80 ms em todos os braços. Uma recepção tardia pode incluir rebote. O [analisador](../../simulador/webots/analise_duelos.py) separa rival, outro aliado, recuperação do próprio passador e falta de desfecho.

As formações reservadas mudam deslocamentos, posições de apoio e adversários, mantêm as mesmas duas políticas e alternam a saída e a cor. Os dois times recebem a mesma intervenção. As posses dentro de um episódio são dependentes. O total de passes varia porque as trajetórias passam a divergir. A comparação não identifica o efeito individual de cada modificação do recebedor.

## 3. Finalização, marcação e aprendizado

No [experimento tático](../validacao/TATICAS.md), previsão de passe reduziu o erro médio de alvo de 182,77 para 101,25 mm. Dez de 72 passes forçados foram bloqueados. O seletor só aceitou oito desses 72 lances, nenhum bloqueado. Para o chute, a mira angular teve 2 bloqueios em 72 casos contra 20 ao centro. Na sequência de cruzamento, o custo de troca reduziu as mudanças individuais de marca de 10 para 2, aumentando a distância média à marca de 0,576 para 0,580 m. São exercícios cinemáticos. A calibração de recepção foi feita com posse da V0.5.1 e precisa ser refeita com os novos rótulos de domínio.

Na RTX 5060 foram seis treinos de MAPPO, duas recompensas e três sementes por recompensa, 78.643.200 passos no total. A [análise detalhada](../validacao/MAPPO.md) apresenta parâmetros, comparação de CPU e GPU, resultados adversos, arquivos de pesos, comandos e matriz de adversários. Os 24 replays amostrais permitiram conferir 272 decisões do portador em Python sem PyTorch. Depois repetimos os três painéis em CUDA e conferimos as saídas byte a byte.

### Transferência ao controlador 6 × 6

O [controlador](../../simulador/webots/jogo.py) aceita sugestões de um ator congelado da semente 601. O bônus só influencia escolhas viáveis. A V0.5 deste contraste usa o seletor e atribuição anteriores dentro da mesma física e das mesmas restrições de execução dos demais. Não comparar diretamente os números com V0.5.1. A primeira equipe de cada par é a candidata.

| Contraste | [Centro](../../execucoes/v06-duelos-20270101T221045822781Z/resumo.json) | [Aberto](../../execucoes/v06-transicao-20270101T221339253733Z/resumo.json) | [Aberto com frenagem](../../execucoes/v06-aproximacao-20270101T221552387030Z/resumo.json) |
|---|---:|---:|---:|
| Tática V0.6 × V0.5 | 4–0 | 0–0 | 0–0 |
| Dica original × tática V0.6 | 2–0 | 0–0 | 0–1 |
| Dica progressiva × tática V0.6 | 0–0 | 0–0 | 0–0 |

Cada célula agrega 12 exercícios. Nas formações reservadas a dica progressiva empatou em todos os oito exercícios sem o ajuste e ganhou um com sete empates após o ajuste. Os confrontos têm poucos gols. Não existe base para declarar superioridade de uma política aprendida no 6 × 6. A principal evidência de ganho veio do controle de recepção.

**Desempenho.** O p95 do cálculo de controle nos blocos de centro, aberto, aberto com frenagem, reserva e reserva com frenagem foi 1,241, 1,296, 1,261, 1,107 e 1,096 ms, respectivamente. Os ciclos acima de 8 ms foram 34, 54 e 64 em 36.000 ciclos por bloco inicial, e zero em 16.000 ciclos por bloco reservado. A cronometragem exclui avanço da física, escrita final e pausas de reposição. A resolução de 8 ms e a rotina diferem do ensaio de 16 ms da V0.5.1. A comparação de desempenho entre as versões exige nova medição com a mesma carga.

## 4. Arbitragem e reinícios

Integramos o [SSL Game Controller oficial em modo CI](../validacao/ARBITRAGEM.md). O controlador local envia o estado ao serviço isolado e aguarda os comandos de liberação e o placar. Nos [replays espelhados](../../execucoes/arbitragem-20270101T170430048227Z/resultado.json), a arbitragem confirmou os dois gols. No [piloto ao vivo](../../execucoes/v06-arbitro-20270101T170741235987Z/jogos.jsonl) confirmou 1–0, STOP e a saída da equipe que sofreu o gol. Esse piloto antecedeu o ajuste da velocidade de giro. Na [repetição após o ajuste](../../execucoes/v06-arbitro-20270101T221146835009Z/jogos.jsonl) houve 0–0, três saídas de campo, quatro inícios e HALT final.

O Supervisor indica os gols. A bateria de desempenho usa reinícios locais e o teste de arbitragem é um ensaio separado. Falta um AutoRef independente para faltas, posicionamento e outras regras. Na saída de campo o exercício repõe a formação de treino. Não representa cobrança de lateral regulamentar.

## 5. Reprodução e próximos testes

Na raiz do projeto, Python 3.12, Node 24 e Docker com a imagem `cyberbotics/webots:R2027a-ubuntu26.04`. Os manifestos registram o ID da imagem. As instruções de instalação do PyTorch em ambiente isolado estão na [V0.5.1](validacao_webots.md). Conferir resultados salvos não exige simular novamente.

```bash
.venv/bin/python -m unittest discover -s treinamento
python3 -m unittest discover -s simulador/webots
python3 -m treinamento.mappo.conferir
python3 -m simulador.webots.laboratorio --conferir execucoes/v06-cobertura-20270101T170521181723Z
python3 -m simulador.webots.analise_duelos execucoes/v06-duelos-20270101T221045822781Z execucoes/v06-transicao-20270101T221339253733Z execucoes/v06-aproximacao-20270101T221552387030Z execucoes/v06-reserva-20270101T221719614498Z execucoes/v06-reserva-freio-20270101T221738714375Z
npm test
npm run verificar
```

Para executar séries novas, escolher o perfil. Cada execução gera pasta própria em `execucoes/`. Não é preciso iniciar a transmissão, configurar um display gráfico ou abrir porta de rede.

```bash
python3 -m simulador.webots.laboratorio --suite fisica
python3 -m simulador.webots.laboratorio --suite cobertura
python3 -m simulador.webots.laboratorio --suite recepcao
python3 -m simulador.webots.laboratorio --suite duelos
python3 -m simulador.webots.laboratorio --suite transicao
python3 -m simulador.webots.laboratorio --suite aproximacao
python3 -m simulador.webots.laboratorio --suite reserva
python3 -m simulador.webots.laboratorio --suite reserva-freio
python3 -m simulador.webots.laboratorio --suite arbitro
```

Os arquivos de duelos usam um JSON por linha com placar, eventos, posições e duração do controle. Robôs na ordem azul 0–5 e amarelo 0–5, coordenadas em metros. Cada tick vale 8 ms em jogo. Os quadros foram amostrados a cada dez ticks. A duração de pausas e consultas de confirmação não integra o relógio ativo. As trajetórias de goleiro incluem tempo, posição e velocidade da bola, posição do goleiro, comando lateral e contato. Os registros de recepção trazem passo, posições de bola e robô, velocidade relativa, contato e controle.

Passaram 39 testes de treinamento e 31 do Webots, além da suíte Node. Reproduzimos os dados históricos sem alterar os originais. O próximo experimento deve separar frenagem e amortecimento, medir perigo do rebote, aumentar a duração dos duelos, usar outras equipes e conferir os resultados em simulador independente. Uma promoção deve exigir ganho também em gols e respeito às regras, sem selecionar a política pelo melhor resultado de uma única semente.
