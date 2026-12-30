# Simulador de partidas

Interface 2D estática, executada no navegador. Não precisa de servidor Python: o Python treina a política e grava `politica.json`, que o JavaScript carrega ao abrir a página.

## Modos

- **Eu controlo um robô**: clique no campo e segure WASD ou as setas para mover o Azul #2, que começa com a bola. A direção mais recente do movimento orienta o chute com `Espaço`; `P` executa um passe preditivo. Os demais robôs usam estratégia automática. Sem posse, o simulador informa que o Azul #2 precisa dominar a bola.
- **Assistir partida automática**: as duas equipes são controladas pelo algoritmo.
- **Política treinada / Regras v0.4.1**: troca o seletor de ações para o portador da bola. A equipe usa apoio, marcação e goleiro por regras geométricas.
- **Cenário reproduzível**: não há fator aleatório. A formação, as ações do algoritmo e a física simplificada repetem os mesmos resultados quando recebem as mesmas entradas. Isso permite comparar decisões do usuário sem ruído aleatório.
- **Rodadas**: ao sair um gol, o placar é atualizado e uma nova rodada começa automaticamente após uma pausa curta. O placar e o cronômetro da partida são mantidos; o Azul #2 recebe a bola novamente no modo manual. `Nova partida` zera o placar e o cronômetro.

Abra `index.html` em um servidor estático para que `fetch` carregue a política. Na raiz, rode `python3 -m http.server 8080` e acesse `http://localhost:8080/simulador/`. A mesma pasta pode ser publicada em `/projetos/robocup-ssl/simulador/`.

## Treinar e exportar

```sh
python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
python3 -m unittest discover -s treinamento -p 'test_*.py'
```

Cada treino cria uma pasta nova em `execucoes/treinamento-q-<UTC>/` com política, métricas e relatório. A exportação para `simulador/politica.json` atualiza o modelo usado pelo navegador.

O treino é Q-learning tabular em um exercício sintético com um atacante, um defensor e gol; não é treinamento de uma equipe 6 × 6 nem substitui grSim. A política só escolhe a ação do portador da bola. Movimento, goleiro e apoios no browser usam regras determinísticas. A métrica compara política treinada e heurística sobre 500 episódios com sementes fixas.
