# Colaboração e versões

## Branches e commits
- `main` é a linha publicada. Faça mudanças em branches `feat/`, `fix/`, `docs/` ou `chore/` e integre depois da revisão.
- Não reescreva o histórico existente nem force push em `main`; o histórico anterior à publicação é parte do projeto.
- Use mensagens curtas em português com prefixo: `feat:`, `fix:`, `docs:`, `test:` ou `chore:`.

## Verificações
Antes de integrar uma mudança, rode:

```sh
npm ci --ignore-scripts
npm test
npm run verificar
```

Para alterações de estratégia, rode também `npm run experimento:dominio` e registre hipótese, parâmetros, limitações e resultados no relatório correspondente em `docs/relatorios/`.

## Dados e simulação
- Execute apenas simulações. Não envie comandos a robôs físicos nem altere drivers.
- Preserve `treinos.jsonl`, `resultados.csv`, `ensaio.jsonl` e `tentativa-incompleta.jsonl`.
- Grave cada experimento novo em uma pasta exclusiva de `execucoes/`, com eventos, métricas, resumo, relatório e replay. Não reutilize nem sobrescreva uma pasta anterior.
- Diferencie resultados sintéticos, grSim e dados SSL-Vision; não trate chegada perto da bola como posse confirmada.

## Histórico e marcos

Dê às branches nomes de tarefas. Mantenha um módulo por responsabilidade e evolua o código no próprio arquivo. Quando duas estratégias precisarem coexistir para comparação, nomeie-as pelo método. Conserve os identificadores usados nos dados já gravados.

Registre cada marco no [changelog](CHANGELOG.md), com link para a evidência em `docs/relatorios/`. Após validar o commit, crie uma tag anotada `vMAJOR.MINOR.PATCH` nesse commit e envie explicitamente a referência ao remoto. Não mova tags publicadas. Para inspecionar mudanças, use `git diff v0.6.0..v0.7.0 -- simulador treinamento`. Para ler um arquivo histórico sem trocar de branch, use `git show v0.7.0:simulador/webots/partida07.py`.

Os manifestos novos do laboratório, das partidas e do MAPPO incluem `git.commit` e `git.dirty`. Com alterações locais, o SHA identifica a base e a reprodução pode exigir o diff. Sem Git, os dois campos ficam nulos. Registre os resultados em diretórios únicos por experimento e mantenha os originais intactos.
