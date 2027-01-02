# Protocolo de apoio e recepção

Objetivo primário — diferença de gols em jogo aberto por minuto contra Ofensivo. O classificador existente inclui finalização após cobrança com passe dominado. Registrar também gols com troca de posse, passes recebidos pelo destinatário, infrações por 120 s e gols totais. Metas exploratórias de 0,60 gol aberto/min, 75% de domínio e até 0,75 infração/120 s. Não trocar a referência com base em um piloto.

Congelar a tática Apoio com o mesmo ator Ofensivo. Comparar no Webots com arbitragem automática em 25 sementes de 20001 a 22401, passo 100, alternando cores e saídas, 300 s ativos, 100 jogos. Reamostrar 10 mil vezes os 25 blocos completos para o IC de 95%. Jogo de 45 s com semente 13011 excluído. Retomar apenas casos sem resumo. Preservar cada replay e auditar comandos e duração antes da análise.

Separadamente, continuar três atores MAPPO na arena reduzida, com adversários históricos, dificuldade crescente e ruído. Avaliar pesos congelados em ruptura e inversão, nas duas cores. Reservar o primeiro ator por ordem de semente para ensaio no Webots, sem seleção pelo placar. Não misturar a bateria tática com os novos pesos.

Comandos na raiz

```bash
python3 -m simulador.webots.campeonato --processos 10
python3 -m simulador.webots.campeonato --conferir
```
