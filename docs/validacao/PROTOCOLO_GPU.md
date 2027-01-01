# Ajuste da previsão da bola em CPU e GPU

Extensão exploratória posterior à análise dos erros da previsão linear e anterior ao ajuste dos novos parâmetros. Não é teste cego. O objetivo é descobrir se há carga útil para GPU e se a calibração merece avaliação em outros jogos.

Usar as mesmas 109 origens válidas, com os quatro horizontes de cada uma. Particionar no início da janela de 108 s, com 62 origens anteriores para ajuste e 47 posteriores para avaliação. Nenhum alvo pode cruzar a borda da janela. As unidades para cálculo são metros e segundos. Os rótulos são as primeiras detecções disponíveis. Há saltos de associação conhecidos. Incluir todos os elegíveis.

Tomar a direção da velocidade medida v e ajustar sua magnitude inicial para k|v|. Projetar com desaceleração constante a até a parada. Minimizar o erro euclidiano médio em todos os horizontes e origens de ajuste, com o mesmo peso por previsão. Usar grade uniforme com k entre 0 e 1,5 e a entre 0 e 4 m/s². Grade final de 129 × 129. É um ajuste empírico de dois parâmetros. O erro inclui o rastreador e as colisões, portanto a não representa uma medição isolada do atrito. Comparar com manter a posição e com extrapolação linear sem ajuste. Relatar erros por horizonte, inclusive pioras.

Usar o mesmo cálculo vetorizado em PyTorch float32 para CPU com 1 e 8 threads e para CUDA. Medir desde tensores preparados em RAM até o vetor de erros de cada candidato estar de volta na RAM, incluindo cópias e sincronização. Separar cálculo de um exemplo e uma previsão linear, busca 33 × 33 e busca 129 × 129. Verificar que erros médios de cada candidato diferem no máximo 0,01 mm entre implementações. Usar três aquecimentos e quinze repetições por configuração, mediana e p95 por posto. Comparar com a CPU de menor mediana em cada tarefa.

Tempo de leitura, seleção das amostras, criação da grade, instalação, inicialização do dispositivo, escolha do mínimo e relatório ficam fora da cronometragem. O ganho mede a operação de pontuar candidatos em lote. Não extrapolar para Webots nem para outras cargas.
