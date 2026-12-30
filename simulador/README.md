# Simulador de partidas

Interface 2D estática, executada no navegador. Não precisa de servidor Python: o Python treina a política e grava `politica.json`, que o JavaScript carrega ao abrir a página.

## Modos

- **Eu controlo um robô**: WASD ou setas movem o Azul #2; `Espaço` finaliza e `P` passa. Os demais robôs usam estratégia automática.
- **Assistir partida automática**: as duas equipes são controladas pelo algoritmo.
- **Política treinada / Regras v0.4.1**: troca o seletor de ações para o portador da bola. A equipe usa apoio, marcação e goleiro por regras geométricas.

Abra `index.html` em um servidor estático para que `fetch` carregue a política. Na raiz, rode `python3 -m http.server 8080` e acesse `http://localhost:8080/simulador/`. A mesma pasta pode ser publicada em `/projetos/robocup-ssl/simulador/`.

## Treinar e exportar

```sh
python3 treinamento/treinar.py --episodes 12000 --seed 20261230 --export simulador/politica.json
python3 -m unittest discover -s treinamento -p 'test_*.py'
```

Cada treino cria uma pasta nova em `execucoes/treinamento-q-<UTC>/` com política, métricas e relatório. A exportação para `simulador/politica.json` atualiza o modelo usado pelo navegador.

O treino é Q-learning tabular em um exercício sintético com um atacante, um defensor e gol; não é treinamento de uma equipe 6 × 6 nem substitui grSim. A política só escolhe a ação do portador da bola. Movimento, goleiro e apoios no browser usam regras determinísticas. A métrica compara política treinada e heurística sobre 500 episódios com sementes fixas.
