# Ensaio piloto V0.5.1 · Protocolo definido antes da bateria

## Perguntas

1. A trava global impede a reação após o chute? Comparar o número de ciclos com ordem de movimento para o goleiro adversário antes do gol, da saída ou de nova posse. Se a mudança só mover o goleiro e a bola continuar entrando, o problema de conversão permanece.
2. Qual o saldo do planejador contra a heurística quando alternamos lado e saída? A comparação antiga colocava a mesma política nas duas cores.
3. O que muda ao limitar a velocidade de lançamento? Observar separadamente tentativas de passe, recepções por outro aliado, recuperações pelo próprio passador, interceptações e passes sem desfecho.

## Desenho fixo

Três perfis de simulação, em sequência. No legado, durante a trava de 350 ms após o chute o controlador interrompe a movimentação. No ativo, o mesmo intervalo restringe apenas a aquisição de posse. Ambos usam 8 m/s. O terceiro mantém a defesa ativa e pede 6,5 m/s. Esse último fator altera só a execução do chute. O modelo de decisão fica fixo. Nenhum desses ambientes reproduz as regras completas da liga.

Em cada perfil, três posições laterais iniciais do portador em relação ao ataque (0 e ±0,8 m, espelhadas por rotação de 180°), duas cores do planejador e duas equipes com a saída. O deslocamento é um exercício de jogo aberto. O outro time usa a heurística. São 36 episódios de 16 s, duração escolhida para observar aproximadamente dois ataques do legado. Controle adicional com política treinada nas duas cores, centro e saída azul, um episódio por perfil. Mesma formação após cada reinício, saída de quem sofreu o gol. Sem sorteio. As trajetórias podem divergir após a intervenção.

## Definições e decisão

- Unidade descritiva primária por perfil e posição inicial é o bloco das quatro combinações de cor e saída. Medir a média de gols do planejador menos gols da heurística dentro dele. Registrar cada placar e o saldo agregado. Separar controles. Uma inversão não cria nova formação independente.
- Gol rápido ocorre em menos de 350 ms a partir do evento de chute. Medir o tempo até o gol na mesma jogada. O relógio é de simulação, com passo de 16 ms. Um comando ao goleiro indica oportunidade de reação, sem comprovar defesa.
- Uma tentativa acaba na primeira posse, gol, bola fora, reinício, novo lançamento ou fim. Recepção requer primeira posse por outro jogador da mesma cor e na mesma rodada. Contar também coincidência com destinatário quando informado. Atribuição de posse pelo Supervisor não comprova contato nem domínio físico.
- Separar falhas de infraestrutura, encerramento precoce e ausência de eventos. Recusar agregação de bateria incompleta. Guardar os dados originais e a primeira falha. Registrar limitações mesmo com resultados favoráveis.
- Piloto exploratório. Sem teste de significância, promoção automática de política ou intervalo populacional para três posições escolhidas à mão. A primeira decisão é verificar se a intervenção libera a reação e se o ambiente discrimina desfechos. Só depois ampliar o conjunto reservado e variar adversários, atraso e ruído.
