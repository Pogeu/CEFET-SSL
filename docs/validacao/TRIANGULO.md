# Validação confirmatória do Triângulo

Protocolo registrado antes das partidas em 2 de janeiro de 2027. A hipótese é que o Triângulo gere mais gols em jogo aberto por minuto que o Ofensivo, como sugerido pelo [piloto de oito jogos](../relatorios/apoio.md). Congelar o código tático de `280ac62`. Comparar `triangulo` com `ofensivo`, ambos com os pesos originais de `politica_ataque.json`. O piloto, a variante RL e as partidas do Apoio ficam fora. Sem ajuste de pesos, parâmetros ou arbitragem durante o ensaio.

## Desenho

- Webots 6 × 6, mundo de laboratório, SSL Game Controller, 100 jogos de 300 s ativos. Cada bloco combina as duas cores com as duas equipes de saída.
- 25 sementes de 40001 a 64001, passo 1000. Nenhuma aparece nos 214 manifestos disponíveis antes do ensaio. Como cada reposição soma a rodada à semente, conferir que os intervalos usados não se sobrepõem.
- Exigir exatamente os 100 casos, sem duplicação. Conferir placares, posições de disparo, comandos, ciclos, quadros e reposições. Em caso de interrupção, retomar somente casos sem resumo finalizado.
- Métrica primária pareada por semente, diferença Triângulo menos Ofensivo de gols em jogo aberto por minuto. Mesma [definição](../../simulador/webots/jogo_aberto.py) da liga anterior. Inclui gol após reposição com passe dominado. Relatar também o subconjunto com troca de posse.
- Intervalo percentil de 95% com 10 mil reamostragens de blocos completos, semente 7391. Considerar superioridade confirmada apenas com limite inferior positivo. Se o intervalo incluir zero, manter o Ofensivo como referência. Não promover automaticamente a candidata.
- Indicadores secundários incluem vitórias, empates, derrotas, placar total, xG, chutes, passes, tabelas, infrações e tempo de ciclo. Metas exploratórias originais de 0,60 gol aberto/min, 75% dos passes recebidos e no máximo 0,75 infração/120 s.

## Execução

```bash
python3 -m simulador.webots.campeonato --politica triangulo --processos 10
python3 -m simulador.webots.campeonato --politica triangulo --conferir
```

Se o painel já existir, o primeiro comando apenas confere os jogos. Para gerar uma repetição independente sem alterar os arquivos, acrescente `--lote replica_01` aos dois comandos.
