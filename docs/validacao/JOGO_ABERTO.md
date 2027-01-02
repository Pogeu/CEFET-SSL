# Ataque em jogo aberto

Antes do treino, fixamos os seguintes critérios para separar o efeito das cobranças do jogo coletivo.

- No Webots, o primeiro jogador a tocar a bola identifica o cobrador. Um lance passa a jogo aberto quando outro jogador de qualquer equipe confirma domínio após a saída. Para contar o gol, exigir chute posterior a esse domínio pela equipe que marcou, antes de novo reinício. Uma defesa ou um desvio isolado não basta. Separar ainda as jogadas em que houve troca de equipe com domínio. É uma métrica operacional, não uma regra da SSL.
- Observar gols, chutes, saldo total, recepções e infrações. Não mudar o campo, o goleiro, a física ou o árbitro. Comparar a candidata com Ofensivo, nas duas cores e duas saídas, em quatro jogos de 120 s por semente (3101 e 4101). Reservar esses jogos até congelar as decisões. Usar pilotos separados para desenvolvimento.
- Continuar os três atores MAPPO anteriores, com 200 atualizações de 4.096 ambientes e 20 passos por ator. Alternar três formações e premiar adicionalmente o gol após passe completo na mesma posse. Testar os atores congelados contra os anteriores em duas formações reservadas, contra pressão e defesa mista, de ambos os lados. Manter a primeira semente para integração. A arena tática reduzida não mede gols de jogo aberto no Webots.
- Comparar também a nova tática com o ator anterior para identificar o efeito da sugestão neural. Os resultados de cada bateria incluem todos os jogos concluídos, inclusive placares sem gols.

## Segunda hipótese após a primeira bateria

Dos 18 domínios no ataque seguidos de decisão de chute após passe na primeira candidata, 17 terminaram em perda antes do disparo. Testar infiltração com alvo adiantado, abertura durante a aquisição e o ator Ofensivo congelado. Manter o adversário Ofensivo, o mesmo relógio, as mesmas quatro combinações de saída e cor e trocar para as sementes 5101 e 6101, reservadas até concluir o desenvolvimento nos pilotos.

## Saída pela linha e verificação de posição

No painel de infiltração houve perdas no centro da defesa e quadros próximos ao chute em que o robô pode ter invadido a área. Comparar com Ofensivo em duas novas sementes (7101 e 8101), com as mesmas inversões de cores e saídas. Manter ator Ofensivo e testar a variante Vertical. Evitar passes arriscados no próprio terço e recuar o alvo de recepção em 10 cm. Aplicar a ambas as equipes o mesmo veto ao chute de jogador de linha na área, registrar a posição exata no disparo e conferir separadamente os resultados. O veto cobre o instante de chute, sem certificar todas as trajetórias.

## Regra de saída após decisão

A variante Vertical ainda podia substituir a decisão por um passe perigoso após 48 cm de condução. Avaliar o veto depois de todas as escolhas e adiantar o apoio pelo corredor lateral. Rodar as quatro combinações de saída e cor com 9101 e 10101, preservando o veto de área para ambos. Acrescentar replicação com 11101 e 12101, sem reajuste. Manter Ofensivo como adversário e congelar o ator anterior.
