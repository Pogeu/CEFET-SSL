# Ataque em jogo aberto

Antes do treino, fixamos os seguintes critérios para separar o efeito das cobranças do jogo coletivo.

- No Webots, o primeiro jogador a tocar a bola identifica o cobrador. Um lance passa a jogo aberto quando outro jogador de qualquer equipe confirma domínio após a saída. Para contar o gol, exigir chute posterior a esse domínio pela equipe que marcou, antes de novo reinício. Uma defesa ou um desvio isolado não basta. Separar ainda as jogadas em que houve troca de equipe com domínio. É uma métrica operacional, não uma regra da SSL.
- Observar gols, chutes, saldo total, recepções e infrações. Não mudar o campo, o goleiro, a física ou o árbitro. Comparar a candidata com Ofensivo, nas duas cores e duas saídas, em quatro jogos de 120 s por semente (3101 e 4101). Reservar esses jogos até congelar as decisões. Usar pilotos separados para desenvolvimento.
- Continuar os três atores MAPPO anteriores, com 200 atualizações de 4.096 ambientes e 20 passos por ator. Alternar três formações e premiar adicionalmente o gol após passe completo na mesma posse. Testar os atores congelados contra os anteriores em duas formações reservadas, contra pressão e defesa mista, de ambos os lados. Manter a primeira semente para integração. A arena tática reduzida não mede gols de jogo aberto no Webots.
- Comparar também a nova tática com o ator anterior para identificar o efeito da sugestão neural. Os resultados de cada bateria incluem todos os jogos concluídos, inclusive placares sem gols.
