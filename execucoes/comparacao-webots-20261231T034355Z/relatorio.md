# Webots: planner versus heuristic

Limite por execução: 30 s simulados.
As duas políticas começam na mesma cena determinística; não há variação aleatória.

| Métrica | heuristic | planner | Diferença (planner − heuristic) |
|---|---:|---:|---:|
| Gols | 4 | 3 | -1 |
| Chutes | 4 | 3 | -1 |
| Passes | 2 | 12 | +10 |
| Trocas de posse | 2 | 12 | +10 |
| Rodadas iniciadas | 5 | 4 | -1 |
| Gols por minuto | 8.0 | 6.0 | -2.0 |
| Conversão de chutes | 1.0 | 1.0 | +0.0 |

## Replays

- heuristic: `execucoes/webots-20261231T034355Z/replay.json`
- planner: `execucoes/webots-20261231T034403Z/replay.json`

Este par verifica repetibilidade e diferenças nesta cena. Um par de execuções não permite generalizar desempenho para partidas completas ou outras formações.
