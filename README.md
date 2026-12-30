**Versão 0.3** — [Treinos 6 × 6 e resultados](V03.md). Execute `npm ci` e `node analisar.js` para gerar o replay local.

**Versão 0.2** — Consulte [experimentos, replay e grSim](RELATORIO.md). Abaixo está o registro original da versão 0.1.

# CEFET • Futebol de robôs | SSL 0.1

## Experimento para a primeira reunião
Extraia o ZIP e abra index.html com estrategia.js na mesma pasta. Selecione Bloqueio. O azul 3 escolhe o 4. Mova o amarelo 1 para (2,4 m, 0,7 m), no meio do passe. O chute central volta a ficar livre. Mantenha o bloqueio central e coloque outro amarelo no meio do passe para ver o azul esperar. Discuta se valeria chutar no canto. A versão atual só avalia o centro.

## Decisão técnica
Com rastreamento e controle prontos, começar pelo [grSim](https://github.com/RoboCup-SSL/grSim), listado na [visão técnica da SSL](https://ssl.robocup.org/technical-overview-of-the-small-size-league). Usar [ER-Force](https://github.com/robotics-erlangen/framework) para repetir cenários em outra implementação. A [UBC Thunderbots](https://ssl.robocup.org/wp-content/uploads/2026/04/2026_TDP_UBC-Thunderbots.pdf) descreve interoperabilidade com ambos. Webots é uma opção do slide para modelar o robô quando chegar a mecânica. Para testar passes primeiro, vale aproveitar o [protocolo SSL](https://github.com/RoboCup-SSL/ssl-simulation-protocol).

## O que implementamos
Hipótese de bancada de seis por lado em 9 × 6 m. Confirmar divisão antes de fixar parâmetros. Origem no centro, ataque para +x. A cada quadro, chamar decidir({azul,amarelo,bola,estado}, ativoAnterior). Times são listas de pares [x,y] em metros, bola é um par. Índice 0 é goleiro. Passar RUN explicitamente para jogo aberto. Outros estados retornam posições atuais sem chute. Saem ativo, alvos por índice, ação e eventual destino da bola.

- Bola livre. O jogador de linha mais próximo disputa. Manter o anterior se perder por até 15 cm reduz trocas por ruído. Dentro de 16 cm priorizar o mais próximo. A posse estimada exige vencer também a distância do rival.
- Ataque. Dois apoios abrem o campo. Com posse e x acima de 1 m, tentar o centro do gol. Se inviável, filtrar colegas pelo avanço mínimo de 30 cm e corredor livre de 22 cm de raio. Comparar os restantes pela distância ao gol. Congelar o alvo do receptor evita mandá-lo embora durante a decisão. Sem saída, esperar.
- Defesa. Um pressiona, dois fecham lados da reta bola–gol a 1,25 m da linha de fundo, dois recuam pelos lados. O goleiro acompanha a interseção dessa reta com sua linha de atuação, limitado a 40 cm do centro. Isso cobre o chute direto como primeira hipótese. Um passe transversal rápido pode vencer a cobertura.

A [TIGERs 2022](https://download.tigers-mannheim.de/papers/2022-RoboCup-Champion.pdf) trata ataque e apoio em conjunto. O [ETDP 2025](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_TIGERs-Mannheim.pdf) detalha geração, filtragem, avaliação e execução de passes. Simplificamos para receptores parados. A [TritonBots, figura 7](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_TDP_TritonBots-FC.pdf) motiva comparar marcação de receptores com a defesa por zona. Distâncias e formação aqui são hipóteses próprias.

## Diário de validação
Objetivo inicial — testar decisões isoladas antes de integrar motores. Execute node teste.js com Node 18+. Dez verificações passaram, incluindo bloqueio duplo, aproximação rival, HALT e obstáculo além do receptor. A projeção limitada ao segmento impede que esse último invalide o passe.

Falha reproduzida na primeira versão — com a bola em (2,0), o 3 a 10 cm e o 5 a 20 cm, a tolerância mantinha o 5 e perdia a oportunidade do 3. Restringimos a tolerância à bola fora do alcance. O teste agora exige o 3 e ainda aceita o 5 quando ambos estão distantes.

Interface — o ambiente bloqueou a inicialização isolada e a abertura file://. Com o HTML carregado em memória no Chromium, os quatro botões produziram chute do 3, passe 3→4, pressão do 2 e disputa do 5. São testes de decisão em quadros sintéticos. Nenhum gol ou passe completado foi medido.

## Vídeos e validação pendente
O YouTube recusou o acesso direto com HTTP 403. A consulta textual confirmou as páginas de qualificação 2025, sem quadros utilizáveis. Nenhum lance foi observado. Roteiro proposto para a [lista oficial](https://ssl.robocup.org/robocups/robocup-2025/robocup-2025-teams) e para partidas dos [logs oficiais](https://ssl.robocup.org/game-logs).

| Material | O que medir se houver exemplo | Comparação |
|---|---|---|
| [TIGERs](https://youtu.be/zqq9gaDuzc4) | início da corrida do receptor em relação ao chute | alvo futuro ou parado |
| [ER-Force](https://youtu.be/x4DogsaLUbw) | tempo entre perda e cobertura do centro | recomposição lateral ou central |
| [RoboDragons](https://youtu.be/-LQYT11yDnA) | deslocamento do goleiro após inversão | seguir bola ou prever interceptação |

Registrar URL, minuto inicial e final, posições antes e depois, resultado e interpretação alternativa. Incluir erros além de destaques. Sem sincronismo confirmado, tratar vídeo e log como amostras separadas.

## Próximas versões
1. Ligar ao grSim. Normalizar lado e unidades, ler árbitro e geometria, validar áreas proibidas, distâncias e estados de reinício pelas [regras](https://robocup-ssl.github.io/ssl-rules/sslrules.html). Converter alvo em aproximação por trás da bola, orientação e trajetória sem colisão com limites de aceleração. Bloquear chute sem alinhamento e posse confirmada. Hoje o ativo pode mirar dentro da área e os caminhos podem se cruzar. Não enviar diretamente ao hardware.
2. Repetir cada cenário 30 vezes por versão com as mesmas perturbações de posição e atraso. Registrar passes recebidos/tentados, chutes adversários até 3 s após perda, trocas de ativo por segundo, colisões e infrações. Arquivar configuração, versão e log. Investigar cada infração antes de avançar.
3. Amostrar pontos futuros. Para cada ponto do passe comparar tempo de chegada do rival com tempo da bola. Rejeitar margem negativa e receptor atrasado. Avaliar abertura para o chute seguinte. Testar separadamente goleiro preditivo e marcação do receptor mais perigoso. Manter apenas ganhos reproduzidos em jogos diferentes.

Para cada mudança registrar objetivo, hipótese, implementação, cenário, resultado esperado e observado, falha, causa, correção, novo teste e incerteza restante.
