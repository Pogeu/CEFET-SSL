# SSL 0.3 | Interceptação contra adversário ativo

## Pergunta e método
A previsão da bola ajuda um jogador de linha a chegar antes do adversário? Criamos 30 lançamentos diagonais com variações de velocidade, sentido e posição dos disputantes. Cada lançamento foi repetido com e sem previsão no azul, alternando a ordem. Amarelo usa a mesma lógica sem previsão nas duas condições. A rotação de 180° das posições e orientações permite reutilizar a estratégia do azul e enviar comandos locais pela porta 10302. A porta azul é 10301. A bola e as posições são repostas pela porta 10300.

O treino termina quando o centro de um robô fica a menos de 13 cm da bola, quando a bola sai do retângulo de 9 × 6 m ou após 2,5 s. Os tempos partem do envio do lançamento e incluem latência. A distância é amostrada aproximadamente a cada 20 ms. O critério indica chegada, sem exigir orientação ou controle da bola. A previsão também altera a abordagem de bola rápida, pois o jogador vai ao ponto de encontro em vez de recuar atrás da bola. O teste compara esses comportamentos completos.

## Diário de implementação
1. A parada inicial falhou por falta do campo bola na chamada de decisão. Fornecemos um estado mínimo completo no comando STOP. Reiniciamos o contêiner antes da coleta.
2. O grSim iniciou com 11 por equipe. Na primeira reposição, um defensor designado para (−3,15, −0,80) apareceu em (−3,075, −0,874). A câmera revelou reservas perto das posições. Solicitamos a remoção dos IDs 6–10 e verificamos os 12 titulares e a bola a até 5,5 cm das posições programadas após 300 ms. A câmera agora exige os IDs 0–5 para as duas cores, preservando a ordem dos comandos.
3. O log mantém os instantes, a bola e as coordenadas dos seis azuis e seis amarelos em metros, arredondadas a milímetros para o replay. A decisão usa as coordenadas antes do arredondamento. Cada entrada em proximidade abaixo de 18,5 cm entre quaisquer dois robôs incrementa contatos. Se vários pares se aproximam ao mesmo tempo o contador não distingue os pares. Não é uma contagem de colisões físicas. Trocas mede mudanças do responsável azul.
4. Goleiro experimental opcional em `node ponte.js --jogar --goleiro`. Projeta o cruzamento da linha do goleiro para chutes dirigidos à boca do gol em até 1,2 s. Usa a cobertura geométrica quando a bola se afasta ou a projeção sai da margem. Passou nos testes unitários. Não foi ativado na comparação.

## Reprodução
Use Node 24 e execute `npm ci`. Rode `npm test`. Com os dados fornecidos, execute `node analisar.js` para validar os pares e gerar resultados.csv e comparacao-ssl.html. O replay usa meia velocidade e permite pausar e arrastar a barra.

Para uma série nova, em uma cópia da pasta, inicie o grSim local sem outros controladores. Execute `node treino.js 30 > treinos.jsonl` e depois `node analisar.js`. O comando sobrescreve o arquivo de ensaios da cópia. No Docker, use o procedimento de visao.md substituindo o comando do cliente por `node treino.js 30`, com saída redirecionada no host. A coleta foi feita no contêiner grSim da versão 0.2. Use somente simulação. A configuração tática é fixa e não integra árbitro ou reinícios oficiais. O teste cobre disputas curtas, não partidas completas.

## Falha durante a série
No par 28 (k=27), a visão ficou incompleta após a primeira rodada. A ponte interrompeu a execução e enviou parada. A causa da perda de visão não foi determinada. Adicionamos o argumento de retomada por índice, executando `node treino.js 30 27` em arquivo separado. Preservamos as 27 duplas completas e repetimos as duas condições do par interrompido. A rodada isolada ficou em tentativa-incompleta.jsonl, fora da análise.

## Resultado de 60 disputas válidas

| Indicador | Sem previsão | Com previsão |
|---|---:|---:|
| Azul primeiro | 15 | 28 |
| Amarelo primeiro | 2 | 0 |
| Tempo esgotado | 12 | 2 |
| Empate | 1 | 0 |
| Saída | 0 | 0 |
| Entradas em proximidade entre robôs | 52 | 38 |
| Trocas de responsável azul | 21 | 22 |

A previsão preservou as 15 vitórias e acrescentou 13. Nas 15 vitórias comuns o azul chegou em média 115 ms antes com previsão. Considerando todas as vitórias de cada grupo separadamente, as médias foram 1.480 ms sem e 1.499 ms com previsão. Os conjuntos são diferentes porque a segunda estratégia resolveu mais casos. Antecipar a diagonal permite cortar caminho. Ainda não isolamos a contribuição do recuo da abordagem direta.

No lance 1, o amarelo vence em 2,424 s sem previsão e o azul vence em 1,939 s com previsão. Nos lances 13 e 29 a previsão não bastou. As distâncias mínimas azuis ficaram em 13,19 e 14,25 cm. Mantivemos o limite original. Recontando os quadros arredondados com limites de 14, 15 e 16 cm, obtemos respectivamente 16 contra 29, 18 contra 30 e 21 contra 30 vitórias azuis, sem contra com previsão. Não podemos testar raios menores com estes registros porque cada ensaio parou ao atingir o limite.

**Decisão** — manter previsão na próxima série de treinos e exigir orientação frontal e controle sustentado da bola. Variar o adversário e repetir cada formação antes de concluir que o ganho se mantém. O replay numera os lances a partir de 1 e o CSV usa k a partir de 0. A reprodução em Chromium foi verificada em três pares.
