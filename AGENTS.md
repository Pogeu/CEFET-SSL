# Continuidade do projeto CEFET SSL

Trabalhe em português. O objetivo é desenvolver estratégia de movimento, ataque e defesa antes da chegada das peças. Assuma rastreamento e controle disponíveis. Use somente o simulador. Não envie comandos a hardware. Preserve os dados da entrega e qualquer trabalho local.

## Ambiente e reprodução
1. Leia README.md, docs/relatorios/interceptacao.md e docs/relatorios/visao.md. Confirme sistema, arquitetura, Node, npm, Git, Docker, GPU e driver. Identifique a GPU por ferramentas disponíveis, como nvidia-smi para NVIDIA, system_profiler SPDisplaysDataType no macOS ou Get-CimInstance Win32_VideoController no Windows. A presença da placa não garante CUDA. Não altere drivers ou configurações globais sem autorização.
2. Execute os três comandos do README. Diferencie reprodução de logs e novos ensaios. Dados originais devem permanecer intactos. Para reprocessamentos, copie apenas treinos.jsonl para uma subpasta de execucoes e rode o analisar.js da raiz com essa subpasta como diretório atual. O script espera 30 pares.
3. Para grSim nativo no mesmo ambiente de rede use npm run observar e encerre com Ctrl+C. Confirme visão multicast 224.5.23.2 porta 10020 e comandos locais UDP 10300–10302. O sistema presume IDs 0–5, goleiros 0, campo tático 9 × 6 m e azul para +x. Confira a geometria do simulador. O estado RUN é de treino. Não existe integração completa com árbitro, reinícios ou regras de áreas.
4. Alternativa com contêineres Linux no Docker. Confira compatibilidade de arquitetura e disponibilidade do nome ssl-cefet-local. Com dependências já instaladas, rode na raiz em dois terminais, mantendo o primeiro aberto.

    docker run --rm --name ssl-cefet-local robocupssl/grsim@sha256:6e366017049ff822d98ce0cbeff04612cd2f95fc08a1185ae8d247eeda808389

    docker run --rm -it --network container:ssl-cefet-local -v "${PWD}:/app:ro" -w /app node:24 node ponte.js

Esse formato compartilha a rede do simulador para preservar multicast e localhost. No Windows prefira WSL2 com integração Docker e execute tudo dentro do mesmo ambiente. Não rode dois controladores no mesmo simulador. Pare o observador antes de treinar. Para um par de teste substitua o segundo comando por este, escolhendo um nome de saída novo em Bash ou WSL:

    mkdir -p execucoes
    docker run --rm --network container:ssl-cefet-local -v "${PWD}:/app:ro" -w /app node:24 node treino.js 1 > execucoes/piloto-01.jsonl

Verifique duas linhas JSON completas. O teste altera posições no simulador. Sem Docker, com grSim nativo isolado, use node treino.js 1 com a mesma separação de saídas. Se falhar, registre o erro e avance nos testes offline. Não sobrescreva treinos.jsonl. O treinador tabular em `treinamento/treinar.py` usa um exercício sintético 1 × 1. A estratégia Python compartilhada fica em `simulador/webots/estrategia.py`; o controlador Webots lê `simulador/politica.json` quando disponível e usa fallback heurístico para estados não treinados. O simulador principal é Webots, executado com `python3 simulador/webots/run.py --gui --mode manual` ou validado sem interface com `python3 simulador/webots/run.py --smoke-test`. Cada execução Webots cria uma pasta exclusiva em `execucoes/` com replay e métricas. Use python3 -m simulador.webots.visualizar para reproduzir as partidas. Mantenha os experimentos em JSON ou JSONL, com uma única interface de replay.

## Versão 0.4
Primeiro investigue domínio após interceptação. Mantenha o marco de 13 cm para comparabilidade e continue o lance depois dele. Diferencie aproximação, alinhamento frontal, controle sustentado e perda. Procure feedback de contato do simulador. Se indisponível, documente uma estimativa geométrica com orientação, distância, velocidade relativa e duração. Teste passagem lateral, toque breve, bola parada, perda de visão e posse contestada. Defina os limiares antes da avaliação e registre sua justificativa. Compare as duas estratégias em cenários pareados. Relate falhas e incerteza.

Depois avance para passe a receptor em movimento, finalização por ângulo livre, goleiro preditivo sob chutes, marcação e trajetórias com limites físicos. Integre árbitro e reinícios antes de chamar os testes de partidas oficiais. Avalie GPU para lotes de trajetórias ou aprendizado somente com uma referência mensurada em CPU.

Mantenha um diário por versão com objetivo, hipótese, método, parâmetros, comando, falhas, causas confirmadas ou incertas, correções, resultados, por que funcionou, limitações e próximo teste. Diferencie dados reais, simulação e hipóteses. Guarde logs e replays de forma reproduzível.
O Q-learning atual usa tabela pequena e conclui treino e avaliação em cerca de 2 s na CPU. Não use GPU para esse modelo; repita a medição se a representação ou o volume mudar. Considere GPU apenas para lotes de trajetórias ou treinamento futuro cuja comparação com CPU demonstre benefício.
