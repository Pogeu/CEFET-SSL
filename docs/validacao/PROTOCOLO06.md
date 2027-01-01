# V0.6 experimental · plano de medição

Congelar as condições antes de avaliar a intervenção. A V0.5.1 permanece reproduzível. O novo mundo Webots é optativo, sem envio de comandos a robôs físicos.

## Bola e goleiro

- Campo B 9 × 6 m, bola de raio 21,5 mm, robô de raio 90 mm e abertura de 1 m entre faces internas dos postes. Referência de dimensões e velocidade no [regulamento SSL](https://robocup-ssl.github.io/ssl-rules/sslrules.html). Lançar a 4,5 e 6,3 m/s, abaixo de 6,5 m/s. Passo de 8 ms para limitar deslocamento por passo a cerca de 50 mm. Cruzamento completo da bola, quinas e postes tratados pelo mundo. Calibrar a projeção com rolamento nominal de 0,6 m/s². É condição de laboratório, sem atribuí-la ao carpete real.
- Ensaiar rolagem livre a 1, 3 e 6,3 m/s por 0,8 s. Comparar distância medida com integração contínua da desaceleração. Guardar trajetória e velocidade. Posição da bola só pode ser reposta na preparação e nos reinícios. Em jogo o controle usa contato reportado pelo motor e comando de velocidade limitado. Separar chegada histórica de 13 cm, toque, contato frontal e domínio confirmado após 200 ms. Alinhamento até 0,45 rad, proximidade até 12,5 cm, velocidade relativa até 0,65 m/s. Exigir contato físico na aquisição, rejeitar disputa, usar até 40 ms de tolerância para alternância discreta de contato enquanto a geometria persistir. Testar toque breve, lateral, disputa, repouso, perda de observação e recuperação. A ação de primeira fica fora do domínio sustentado.
- Comparar sem goleiro, seguidor da bola, projeção na linha de gol com frenagem e projeção no plano de interceptação em movimento. Mesmo limite de 2,2 m/s, aceleração de 6 m/s² e mesma posição inicial por lançamento. Duas velocidades, dois lados do campo e pares espelhados de quatro geometrias de finalização, incluindo o lance lateral observado na V0.5.1. Mais um par de chutes para fora por velocidade e lado. Medir gol evitado apenas quando o mesmo lançamento entra sem goleiro. Exigir toque do goleiro para classificar defesa confirmada, registrar rebote, gol após toque e recuperação em 1 s separadamente. Sem pontuar um erro do chutador como defesa.
- A comparação mede a estratégia completa de guarda, inclusive a profundidade adotada. Não escolher condições após conhecer o placar. Identificar repetições de diagnóstico. Não computar espelhos como blocos independentes.

## Estratégia e integração

Após validar a física, comparar o controlador tático com o planejador congelado e a versão com sugestão da política aprendida. Alternar lado e equipe de saída. Separar acerto no destinatário, domínio sustentado, gol, perda, saída e custo em tempo de parede. Incluir cenários reservados fora do treino. Só considerar integração de arbitragem confirmada com uma troca efetiva de mensagens com o software oficial. Informar quando comandos são injetados pelo teste. Partidas de laboratório não têm certificação da liga.

## Critério de decisão

Relatar todas as falhas e divergências, incluindo resultados nulos. Resultados favoráveis neste conjunto pequeno têm caráter exploratório. Antes de promover uma política é necessário confirmar vantagem em vários adversários, preservar legalidade, medir a latência e testar contra um simulador independente. O protocolo de treinamento deve distinguir recompensa, generalização, custo de CPU/GPU e transferência para o Webots.
