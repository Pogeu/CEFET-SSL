# CEFET · RoboCup Small Size League
**Entrega 0.3 · Próximo ciclo 0.4**

Abra esta pasta no Codex local e cole o conteúdo de [PROMPT-CODEX.txt](PROMPT-CODEX.txt). O projeto já está extraído e pronto para edição. A conversa anterior é dispensável.

## Veja o trabalho sem instalar nada
Abra no navegador os arquivos da pasta offline. São cópias autônomas da entrega, independentes das alterações futuras no código.

1. [Prancheta](offline/Prancheta.html) para arrastar robôs e testar decisões.
2. [Partida de 2025](offline/Replay-SSL.html) com três reconstruções de The Bots × ITAndroids a partir de posições SSL-Vision.
3. [Comparação 6 × 6](offline/comparacao-ssl.html) com 30 pares de disputas do grSim. Comece pelos lances 1, 13 e 29.

## Verifique no computador
Na raiz, com Node.js 24 e npm, execute um comando por vez em PowerShell, macOS ou Linux. A instalação consulta o registro npm.

    npm ci --ignore-scripts
    npm test
    npm run verificar

A verificação gera arquivos em execucoes/ sem modificar os originais. Ela reproduz a análise gravada, sem iniciar outra simulação. Resultado esperado de 15/30 sem previsão e 28/30 com previsão. O critério mede chegada a menos de 13 cm da bola. O domínio ainda precisa ser testado.

## Mapa de leitura
- [Versão 0.1](V01.md) descreve as decisões de ataque e defesa, referências e simuladores.
- [Versão 0.2](RELATORIO.md) registra a partida, a previsão e o primeiro teste da ponte.
- [Versão 0.3](V03.md) documenta as 60 disputas, as falhas e a comparação.
- [Instruções locais](AGENTS.md) orientam a reprodução e o próximo experimento.
- estrategia.js, prever.js e goleiro.js implementam decisões. ponte.js recebe visão e envia comandos. control.proto e detection.proto definem as mensagens.
- treino.js controla as duas equipes. analisar.js gera a tabela e o replay. treinos.jsonl e resultados.csv são as referências. tentativa-incompleta.jsonl fica fora da análise. ensaio.jsonl é o teste da 0.2.
- recortes.js, lances.js e medir.js tratam os dados da partida. dados/ contém os primeiros 10.000.000 bytes do gzip da liga, intencionalmente incompleto. Use o leitor fornecido. Um descompactador convencional pode acusar fim inesperado.
- index.html, replay.html e comparar.html são as interfaces editáveis. Para a última, use a cópia gerada em execucoes/ após a verificação.

## Histórico opcional
O ZIP contém historico.bundle. Para restaurar os commits em outra pasta, execute na raiz extraída antes de iniciar modificações:

    git clone historico.bundle ../ssl-cefet-git

Sem Git, trabalhe diretamente na pasta extraída. O pacote não inclui executáveis do Node, Docker, grSim, drivers ou bibliotecas instaladas. As instruções antigas nos relatórios registram os procedimentos da época. Para novas execuções siga AGENTS.md.
