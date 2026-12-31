# Comparação pareada no Webots

Limite por execução: 30 s simulados.
As duas políticas começam na mesma cena determinística; não há variação aleatória.

| Métrica | Heurística | Política treinada | Diferença (treinada − heurística) |
|---|---:|---:|---:|
| Gols | 4 | 4 | +0 |
| Chutes | 4 | 4 | +0 |
| Passes | 2 | 0 | -2 |
| Trocas de posse | 2 | 0 | -2 |
| Rodadas iniciadas | 5 | 5 | +0 |
| Gols por minuto | 8.0 | 8.0 | +0.0 |
| Conversão de chutes | 1.0 | 1.0 | +0.0 |

## Replays

- Heurística: `execucoes/webots-20261231T001334Z/replay.json`
- Política treinada: `execucoes/webots-20261231T001341Z/replay.json`

Este par verifica repetibilidade e diferenças nesta cena. Um par de execuções não permite generalizar desempenho para partidas completas ou outras formações.
