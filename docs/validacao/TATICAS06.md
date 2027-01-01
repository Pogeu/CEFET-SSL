# Táticas V0.6 em simulação

## Protocolo antes do ajuste

Interessa saber se uma estimativa probabilística melhora a avaliação do passe, se antecipar o deslocamento reduz erro, se uma abertura angular evita bloqueios e se uma penalidade por troca de marcação estabiliza a defesa sem abandonar ameaças. Os resultados agregados anteriores já eram públicos no repositório. O ensaio é exploratório.

Usar os [36 duelos da V0.5.1](../../execucoes/duelos-20270101T021806577017Z/manifesto.json). Só o planejador indicou o receptor. O rótulo positivo é a primeira posse na mesma rodada pelo aliado indicado. Descartar tentativas sem desfecho e aquelas sem observação anterior na rodada. Usar o quadro estritamente anterior ao passe para os robôs, a origem e o alvo registrados no lançamento. As variáveis, em metros, são comprimento, folga ao adversário mais próximo da linha e distância atual entre recebedor e alvo. As posições estão amostradas a cada 112 ms. Manter no máximo uma observação por rodada e instante **dentro de cada episódio**, preservando repetições entre espelhos e variantes de física. A amostra tem dependência entre lances.

Comparar o escore de Brier médio da frequência de sucesso de treino com o de regressão logística com penalização L2. Separar os dados por deslocamento inicial da formação, mantendo juntas todas as suas cores, saídas e variantes de física. Em cada rodada reservar uma das três formações por inteiro. No controlador testar o modelo ajustado em 0 e −0,8 m. A formação +0,8 m é o teste de transferência principal. Proibir usar esse corte para escolher coeficientes. A estimativa informa a decisão em conjunto com vetos geométricos. A física e a definição de contato novas exigirão recalibração. Os chutes do planejador com desfecho registrado terminaram todos em gol na bateria V0.5.1. Falta a classe negativa para estimar probabilidade de gol. Tratar a avaliação de chute como heurística.

A segunda bateria é cinemática e independe do ajuste logístico. Construir adversários sintéticos em três disposições novas, linha baixa, pressão alta e cobertura cruzada. Repetir em ambos os sentidos de ataque. Avaliar a mesma cena removendo uma contribuição de cada vez. Medir erro do alvo com e sem antecipação, bloqueios e abstenções frente ao chute central, e distância e trocas de marcação com e sem penalidade. Separar essas métricas do saldo de uma partida Webots. Publicar também comparações desfavoráveis.

Na primeira checagem a antecipação produziu erros abaixo de um milímetro em movimento uniforme, como esperado quando predição e avaliação compartilham a cinemática. Acrescentamos um teste de sensibilidade, mantendo o primeiro ensaio. Após 120 ms, o recebedor desacelera lateralmente em 2 m/s², inclusive podendo inverter o movimento, e os oponentes aceleram lateralmente na direção do ponto inicial da bola em 1,5 m/s². O seletor não vê essas mudanças. Não ajustar a política com esse segundo teste.

## Fundamentação

- [TIGERs 2025, §§2.3–3.3](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_TIGERs-Mannheim.pdf#page=9) motiva a avaliação do risco na trajetória e a distinção entre plano de passe e resultado observado.
- A [KIKS 2026, tabela 2](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_ETDP_KIKS.pdf#page=5) analisa a abertura do gol e a posição dos adversários. Aqui a geometria é um critério explícito de seleção.
- O [CMDragons 2015, §§4–5](https://www.cs.cmu.edu/~mmv/papers/15robocup-cmdragons15.pdf#page=8) separa a ameaça do portador da ameaça dos possíveis receptores. Atribuímos custo de chegada proporcional à urgência e custo adicional de troca de oponente.
- Ver também [revisão da V0.5.1](ESTADO_DA_ARTE.md) para as limitações de calibração, comparações pareadas e generalização.

## Implementação

[Política](../../treinamento/taticas06.py) · [Avaliador](../../treinamento/avaliar_taticas06.py) · [Testes](../../treinamento/test_taticas06.py) · [Resultados](../../execucoes/taticas06-20270101T170452890294Z/resumo.json) · [Tentativas](../../execucoes/taticas06-20270101T170452890294Z/passes.csv) · [Ablações](../../execucoes/taticas06-20270101T170452890294Z/cenarios.csv)

O modelo usa metros e segundos. A bola tem raio 0,0215 m, o robô 0,09 m e a desaceleração de rolamento é 0,6 m/s², compartilhados com [a física local](../../simulador/webots/fisica06.py). Passe a 4,5 m/s e chute a 6,3 m/s. Para a distância d, velocidade inicial v e desaceleração a, a primeira raiz de **d = vt − at²/2** é **t = 2d / (v + √(v² − 2ad))**. Se o discriminante for negativo a bola para antes do alvo.

- **Recepção.** Iterar até dez vezes **q ← p + u t(q)**, com velocidade limitada a 1,65 m/s. Tolerar até 2 mm de deslocamento entre iterações. Descartar alvo sem convergência, fora do campo ou dentro da área protegida. Sondar o corredor na projeção de cada obstáculo até 0,6 s. Vetar passagem a menos de 13,15 cm do centro previsto e alvo a menos de 23 cm de adversário. É uma aproximação rápida da maior proximidade, sem garantia contínua.
- **Chute.** Calcular os ângulos que deixam a bola passar entre as traves, considerando sua largura e 2 cm de margem. Intersectar os intervalos no plano do gol e no plano de travessia completa. Isso restringe finalizações rasantes. Subtrair a sombra angular de cada disco previsto, com margem de 12 mm para a projeção. Reavaliar o centro das janelas acima de 0,008 rad. Comparar abertura e tempo de voo. Se não houver janela livre, retirar chute das opções.
- **Condução e sugestão aprendida.** Gerar alvos curtos com alternativas laterais. O bônus de 0,075 na escolha sugerida por outra política vale apenas para uma ação viável. Se até as conduções estiverem bloqueadas, manter a posição. A política devolve uma decisão. Limites de drible, reinício e movimento devem continuar a ser verificados pelo controlador.
- **Defesa.** A V0.5 subtraía um bônus por ameaça. Para o mesmo conjunto de oponentes, a soma dos bônus era constante em qualquer permutação e não mudava a atribuição. Agora cada tempo de viagem é multiplicado por **1 + 1,5u**, em que u depende das distâncias do adversário projetado à bola e ao gol. Somar 0,12 s por troca de marca, para desencorajar trocas quando o ganho estimado for pequeno. Encontrar a atribuição de menor soma entre até 120 permutações. Excluir goleiros e usar no máximo cinco jogadores de linha. Em inferioridade numérica selecionar as ameaças mais urgentes. Uma ameaça omitida pode continuar perigosa.

## Resultados de calibração

O [histórico de duelos](../../execucoes/duelos-20270101T021806577017Z/relatorio.md) contém 235 lançamentos do planejador. Retiramos 2 sem desfecho. Dos 233 restantes, 181 chegaram ao destinatário indicado. O último quadro do histórico usado para os robôs antecede o passe em até 112 ms. Definimos **p = 1/(1 + exp(−z))**, com **z = b + w₁ d + w₂ c + w₃ r**. d é a distância do passe, c é a menor distância de um oponente ao segmento limitada a 2 m, r é a distância do receptor ao alvo. Treinamos por 600 atualizações de gradiente em lote completo, passo 0,5, pesos iniciados em zero, perda logarítmica média mais 0,01 vezes a soma dos quadrados das três inclinações.

O escore de Brier é a média de **(p − y)²**. Menor é melhor. Cada teste usa o modelo e a prevalência calculados nas duas outras formações.

| Formação reservada | Treino | Acertos / teste | Prevalência de treino como preditor, Brier | Modelo, Brier |
|---|---:|---:|---:|---:|
| −0,8 m | 108 | 103 / 125 | 0,15538 | 0,13229 |
| 0 m | 159 | 55 / 74 | 0,19325 | 0,15403 |
| +0,8 m | 199 | 23 / 34 | 0,23266 | 0,23023 |
| Total por tentativa | — | 181 / 233 | 0,17869 | 0,15349 |

Os coeficientes usados em simulação são os da terceira linha, aproximadamente (1,9410, −1,3403, 0,6254, 0,0454). O ganho no teste principal foi pequeno, 0,00244 no Brier. Os dados foram gerados pela seleção antiga de passes. Decisões disponíveis que ela descartou ficam sem rótulo. Evitar interpretar o sinal de r como efeito causal. Uma formação com trajetórias parecidas não substitui teste externo. O modelo serve de referência experimental de risco até obter novos rótulos de contato e retenção.

## Resultados cinemáticos

Em cada condição há 3 disposições × 12 posições × 2 sentidos. O avaliador avança em passos de 5 ms, registra a menor distância dos discos e o erro entre a posição real do recebedor na chegada e o destino do passe. O erro de mira ignora o efeito das colisões para isolar a antecipação. Em paralelo, contamos colisões potenciais de forma separada. Uma tentativa bloqueada pode ter erro de mira pequeno.

| Teste de 72 lances forçados | Movimento uniforme | Mudança de aceleração após 120 ms |
|---|---:|---:|
| Erro médio mirando o receptor atual | 262,98 mm | 182,77 mm |
| Erro médio mirando a previsão | 0,08 mm | 101,25 mm |
| Passe bloqueado, alvo atual | 2 | 0 |
| Passe bloqueado, alvo predito | 10 | 10 |
| Chute bloqueado, centro | 44 | 20 |
| Chute bloqueado, janela angular | 0 | 2 |
| Sem janela de chute | 0 | 0 |

A antecipação abriu risco de corte em dez casos de pressão. Mesmo que a mira melhore, passar sempre piorou a exposição. Das 72 decisões livres foram escolhidos 8 passes, 42 chutes e 22 avanços. Os oito passes escolhidos tiveram zero bloqueios geométricos e erro médio de 51,80 mm com a mudança de aceleração. Os outros dez passes expostos foram evitados nas decisões livres. Este resultado inclui o efeito conjunto dos vetos e das demais utilidades. Faltam contatos no driblador, desvio da bola após colisão, goleiro reagindo à decisão e pressão em malha fechada para chamar essa métrica de taxa de sucesso.

A marcação usou dois defensores fixos e dois adversários em 41 quadros com perturbação lateral alternada de 4 cm. Cada troca de dois defensores conta duas mudanças individuais. Os resultados são iguais em cada espelho.

| Série | Mudanças sem / com custo | Distância média até a marca sem / com custo |
|---|---:|---:|
| Linha | 0 / 0 | 0,515 / 0,515 m |
| Pressão quase empatada | 80 / 0 | 0,648 / 0,664 m |
| Cruzamento | 10 / 2 | 0,576 / 0,580 m |

A memória da marca reduziu oscilações e manteve uma troca de dupla no cruzamento. O preço foi aumentar em até 16 mm a distância média. O teste mede estabilidade e distância ao destino com posições fixas dos defensores. Partidas posteriores devem medir tempo realmente livre do atacante e gols cedidos.

## Reprodução

Na raiz com Python 3.12 e os replays versionados, executar

```bash
python3 -m unittest treinamento.test_taticas06 -v
python3 -m treinamento.avaliar_taticas06
```

Os 12 testes passaram. O avaliador recalcula os coeficientes, recusa divergência superior à tolerância e gera uma nova pasta `execucoes/taticas06-<UTC>`. Verificar nas próximas versões o risco por adversário, o efeito isolado dos vetos e a sensibilidade da calibração quando o próprio defensor reage ao plano de passe.
