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

Para alterações de estratégia, rode também `npm run experimento:v04` e registre hipótese, parâmetros, limitações e resultados em `docs/versoes/V04.md`.

## Dados e simulação
- Execute apenas simulações. Não envie comandos a robôs físicos nem altere drivers.
- Preserve `treinos.jsonl`, `resultados.csv`, `ensaio.jsonl` e `tentativa-incompleta.jsonl`.
- Grave cada experimento novo em uma pasta exclusiva de `execucoes/`, com eventos, métricas, resumo, relatório e replay. Não reutilize nem sobrescreva uma pasta anterior.
- Diferencie resultados sintéticos, grSim e dados SSL-Vision; não trate chegada perto da bola como posse confirmada.

## Tags
Use tags anotadas `vMAJOR.MINOR.PATCH` para marcos publicados. Não mova tags já publicadas. O changelog e a evidência do marco devem estar nos documentos de `docs/versoes/`.
