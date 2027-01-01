# Webots · duelos de 16 s

O saldo por posição é a média do planejador menos a heurística nas quatro combinações de cor e saída. Os controles usam a política treinada nas duas cores. São exercícios determinísticos.

| Perfil | Saldo y=0 | Saldo y=−0,8 | Saldo y=+0,8 | V/E/D do planejador |
|---|---:|---:|---:|---:|
| legado | +0.25 | -0.50 | +0.25 | 3/5/4 |
| ativo | +0.50 | +0.00 | +0.50 | 4/7/1 |
| limitado | +0.25 | +0.00 | +0.75 | 4/7/1 |

| Perfil | Política | Gols no placar | Chutes | Gols rápidos | Chutes com reação | Comandos | Recebidos / tentados | No destinatário / indicados |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| legado | planner | 7 | 7 | 1 | 0 | 0 | 69/82 | 64/82 |
| legado | heuristic | 7 | 9 | 5 | 0 | 0 | 7/22 | 0/0 |
| legado | trained | 2 | 2 | 2 | 0 | 0 | 0/0 | 0/0 |
| ativo | planner | 10 | 10 | 3 | 10 | 74 | 62/76 | 58/76 |
| ativo | heuristic | 6 | 10 | 5 | 10 | 159 | 6/22 | 0/0 |
| ativo | trained | 2 | 2 | 2 | 2 | 24 | 0/0 | 0/0 |
| limitado | planner | 10 | 11 | 1 | 4 | 56 | 62/77 | 59/77 |
| limitado | heuristic | 6 | 11 | 6 | 11 | 182 | 6/21 | 0/0 |
| limitado | trained | 2 | 2 | 2 | 2 | 32 | 0/0 | 0/0 |

Gols rápidos ocorreram em menos de 350 ms após o chute. Reação indica ordem de movimento ao goleiro adversário durante a trava. Recebido significa posse atribuída a outro aliado. 0/0 indica que não houve tentativas elegíveis.

O CSV traz uma linha por equipe e episódio. O p95 em microssegundos mede a rotina do controlador dos dois times, exclui o avanço do Webots e se repete nas duas linhas.

O relógio, a geometria e a posse são do protótipo. Consulte o protocolo e o diário antes de interpretar.
