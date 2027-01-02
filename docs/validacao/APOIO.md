# Protocolo de apoio e recepção

Objetivo primário — diferença de gols em jogo aberto por minuto contra Ofensivo. O classificador existente inclui finalização após cobrança com passe dominado. Registrar também gols com troca de posse, passes recebidos pelo destinatário, infrações por 120 s e gols totais. Metas exploratórias de 0,60 gol aberto/min, 75% de domínio e até 0,75 infração/120 s. Não trocar a referência com base em um piloto.

Congelar a tática Apoio com o mesmo ator Ofensivo. Comparar no Webots com arbitragem automática em 25 sementes de 20001 a 22401, passo 100, alternando cores e saídas, 300 s ativos, 100 jogos. Reamostrar 10 mil vezes os 25 blocos completos para o IC de 95%. Jogo de 45 s com semente 13011 excluído. Retomar apenas casos sem resumo. Preservar cada replay e auditar comandos e duração antes da análise.

Separadamente, continuar três atores MAPPO na arena reduzida, com adversários históricos, dificuldade crescente e ruído. Avaliar pesos congelados em ruptura e inversão, nas duas cores. Reservar o primeiro ator por ordem de semente para ensaio no Webots, sem seleção pelo placar. Não misturar a bateria tática com os novos pesos.

Comandos na raiz

```bash
python3 -m simulador.webots.campeonato --processos 10
python3 -m simulador.webots.campeonato --conferir
```

## Ajuste exploratório após os dez primeiros jogos

Apoio teve 40/299 passes recebidos. Em 176 tentativas o primeiro toque de outro jogador foi rival. Manter a série em curso. Em um piloto separado usar velocidade de chegada de 3,8 m/s, veto por alcance do defensor, alvo na posição de frenagem e corrida para devolução. Congelar Ritmo com o ator anterior e Ritmo RL com a semente 601 do treino novo. Ambos enfrentam Ofensivo em 31001, 120 s, quatro combinações por variante. Uma semente só serve para diagnóstico. Rodar `python3 -m simulador.webots.campeonato --pilotos` e repetir com `--conferir`.

## Repetição na GPU

A arena 3×3 com passe lento perdeu gols. Repetir com as mesmas sementes, alterando apenas a velocidade de chegada de 1,65 para 3,8 m/s. Usar a mesma avaliação nominal congelada para comparar com Ofensivo. A reutilização do painel caracteriza seleção exploratória. Os dois treinos são independentes e partem de Ofensivo. O nome Ritmo RL no piloto de 31001 designa a combinação da tática rápida com os pesos do primeiro treino.

## Triângulo

No piloto Ritmo sobraram chutes de longe e passes laterais de baixa frequência. Testar a aproximação antes de chutar quando o caminho estiver livre e o drible abaixo de 38 cm. Oferecer dois alvos perto da área, inclusive para passe para trás. Medir em 32001 e 33001, quatro combinações por semente, 120 s. Usar os pesos Ofensivo e os da semente 601 do segundo treino, sem seleção posterior. Executar `python3 -m simulador.webots.campeonato --pilotos triangulo`. Mesma referência Ofensivo nas duas séries. Manter separadas da comparação principal.

## Generalização dos pesos congelados

Sem novo ajuste. Comparar Ofensivo e os dois treinos nas formações alas e estreito. Usar marcação e bloco, duas cores, três atores, amostras a partir de 95000000. Cada cenário terá 1.024 episódios. Comparar separadamente a arena nominal e a perturbada com recepção rápida, atrito, potência e atraso. Não atribuir diferenças entre arenas só ao ruído, pois a velocidade também muda. Dentro de cada cenário todos enfrentam a mesma realização aleatória. O placar mede a política na arena 3×3 e não substitui o Webots 6×6.

## Repetir sem substituir dados

Se o painel já existe, o executor o confere. Use `--lote repeticao_01` para executar as mesmas sementes em pastas separadas. Repetir o mesmo nome retoma apenas os casos sem resumo. A opção também funciona com `--pilotos ritmo` e `--pilotos triangulo`. O diagnóstico agregado publicado usa os lotes originais.

```bash
python3 -m simulador.webots.campeonato --lote repeticao_01 --processos 10
python3 -m simulador.webots.campeonato --lote repeticao_01 --conferir
```
