# Finalização após recepção e recuperação de bola

2 de janeiro de 2027 · Webots 6 × 6, em simulação. [Protocolo e hipóteses](../validacao/JOGO_ABERTO.md) · [Painel completo com caminhos dos replays](../validacao/jogo_aberto.json).

O Corredor fez 10 gols em jogo aberto contra 8 do Ofensivo em 16 partidas, ou 0,3125 contra 0,25 gol por minuto. O placar agregado foi 16 a 15. Cada lado liderou em duas das quatro sementes. O resultado justifica manter a variante para novos testes. O Ofensivo segue como padrão.

## Como contar

O [classificador](../../simulador/webots/jogo_aberto.py) começa cada lance pelo primeiro toque registrado. Exige domínio confirmado de outro jogador e chute da equipe que marcou, após o domínio. Assim, cobrança direta ou mero desvio ficam fora. A definição inclui uma cobrança seguida de passe dominado e finalização. Para separar o efeito das jogadas ensaiadas, contamos também o subconjunto com domínio da outra equipe durante o lance. Foram 5 a 2 nessa medida para Corredor contra Ofensivo. Não se trata de uma classificação oficial. O domínio depende dos critérios de contato da simulação.

## Webots

Cada linha inclui todas as partidas daquele confronto, com cores e saídas alternadas e 120 s ativos por jogo. Nas colunas pareadas vem primeiro a candidata e depois o Ofensivo. As duas primeiras linhas têm as mesmas sementes e isolam a troca de ator. As demais mudam as sementes e avaliam hipóteses sucessivas. A comparação válida é dentro de cada linha.

| Candidata | Jogos | Gols em jogo aberto | Chutes em jogo aberto | Gols totais | Infrações |
|---|---:|---:|---:|---:|---:|
| Coletivo, novo ator | 8 | 2 × 5 | 8 × 18 | 4 × 9 | 10 × 44 |
| Combinação, ator anterior | 8 | 3 × 5 | 9 × 17 | 5 × 10 | 10 × 40 |
| Infiltração | 8 | 8 × 7 | 8 × 16 | 10 × 17 | 8 × 30 |
| Vertical | 8 | 5 × 10 | 8 × 24 | 9 × 12 | 4 × 24 |
| Corredor | 16 | 10 × 8 | 14 × 22 | 16 × 15 | 19 × 44 |

O [controle de movimento](../../simulador/webots/jogo.py) inicia a orientação para o gol durante a aquisição, mantendo o requisito de 200 ms de controle e alinhamento antes de chutar. O [planejador](../../simulador/webots/partida_arbitrada.py) busca um atacante próximo da área. No primeiro ensaio o marcador alcançava quem recebia parado. A infiltração desloca o receptor para a frente e estima o tempo de voo antes do passe.

Nos replays de Infiltração, três quadros próximos ao disparo indicaram possível invasão da área. O intervalo entre quadros era 80 ms. Para Vertical e Corredor passamos a registrar a posição exata no chute e a vetar passes e chutes de linha dentro da área para os dois lados. Recuamos o alvo de 3,30 para 3,20 m em relação ao meio. Não corrigimos retroativamente os resultados anteriores. A verificação de posição não cobre todas as trajetórias ou regras.

A primeira tentativa de proteger a saída central era aplicada cedo demais. Depois de 48 cm de condução o plano ainda podia virar um passe perigoso na defesa. Corredor verifica a decisão final e busca espaço lateral entre três destinos. Ficou um custo importante. Apenas 59 dos 168 passes chegaram ao destinatário com controle, contra 37 de 49 do rival. Chutes em jogo aberto também foram menos frequentes. A margem vem da conversão observada, que precisa de confirmação em mais sementes e adversários.

| Semente de Corredor | Jogo aberto | Total |
|---|---:|---:|
| 9101 | 5 × 2 | 6 × 4 |
| 10101 | 0 × 3 | 3 × 4 |
| 11101 | 3 × 0 | 3 × 2 |
| 12101 | 2 × 3 | 4 × 5 |

O processo que coordenava a bateria terminou com código 143 durante a semente 11101. Os quatro contêineres do Webots acabaram normalmente, geraram o sinal de conclusão e passaram pela auditoria. Encerramos os árbitros restantes e executamos separadamente a semente 12101, ainda pendente. A conferência final exigiu os 48 casos únicos e os respectivos placares, comandos, ciclos e quadros. Os manifestos registram o commit base com alterações locais pendentes. Os logs privados e as mudanças anteriores de streaming não foram incluídos.

## Treino na RTX 5060

Os três atores foram inicializados com os pesos anteriores. Cada um recebeu 200 atualizações de 4.096 ambientes e 20 decisões por ambiente. Foram 49.152.000 passos em 55,42 s acumulados nas atualizações. O bônus de 0,65 incide no gol após passe recebido na mesma posse e expira em perda ou gol. Alternamos treino, diagonal e transição. A avaliação congelada usou ruptura e inversão, adversários de pressão e misto e ambos os lados. [Manifesto](../../execucoes/mappo-coletivo-20270102T035520699613Z/manifesto.json) · [Métricas](../../execucoes/mappo-coletivo-20270102T035520699613Z/avaliacao.json) · [Amostras](../../execucoes/mappo-coletivo-20270102T035520699613Z/amostras.json).

| Arena reduzida 3 × 3 | Episódios | Gols | Sofridos | Passes | Recebidos |
|---|---:|---:|---:|---:|---:|
| Ofensivo | 24.576 | 28.305 | 10.223 | 33.017 | 28.463 |
| Coletivo | 24.576 | 24.762 | 11.985 | 39.398 | 28.532 |

Mais tentativas de passe trouxeram apenas 69 recepções adicionais e 3.543 gols a menos. Reproduzimos o painel e as amostras na GPU. O ator novo da primeira semente ficou acessível para comparação, sem substituir a referência. Infiltração, Vertical e Corredor usam o ator anterior. O próximo teste deve reduzir o bônus, medir a chance de recepção antes do passe e separar ataque posicional de transição após desarme.

## Assistir e reproduzir

No [visualizador único](../../simulador/webots/visualizar.py), escolha **Jogo aberto**, **ofensivo × corredor · 9101 · 4** e **Gol em jogo aberto**. Corredor joga de amarelo e marca aos 55,488 e 68,792 s. Em **Partidas**, a [exibição de 300 s](../../execucoes/partida-exibicao-1-20270102T040900705226Z/) terminou 1 a 2 e não entra no painel. As interfaces antigas continuam no Git. Antes da remoção, as 390 amostras de cada uma das duas páginas históricas de domínio foram conferidas com os respectivos eventos JSONL.

```bash
python3 -m simulador.webots.visualizar
python3 -m simulador.webots.jogo_aberto --conferir execucoes/partida-aberto-*
.venv/bin/python -m treinamento.mappo.continuar_ataque --conferir execucoes/mappo-coletivo-20270102T035520699613Z
python3 -m unittest discover -s simulador/webots
.venv/bin/python -m unittest discover -s treinamento
npm test
npm run verificar
npm run experimento:dominio
```

Para executar novos ensaios, use estes comandos na raiz. Guarde os caminhos de cada bateria e forneça apenas os diretórios dela a `--conferir` quando houver várias execuções. A política de inferência permanece congelada após novo treino.

```bash
.venv/bin/python -m treinamento.mappo.continuar_ataque --coletivo
python3 -m simulador.webots.jogo_aberto
python3 -m simulador.webots.jogo_aberto --infiltracao
python3 -m simulador.webots.jogo_aberto --vertical
python3 -m simulador.webots.jogo_aberto --corredor
python3 -m simulador.webots.temporada --exibicao --azul corredor --amarelo ofensivo --semente 13101 --segundos 300
```

Passaram 50 testes do simulador e 39 de treinamento, os testes Node, a reprodução dos CSVs históricos e o ensaio sintético de domínio. Validamos a navegação das sete fontes e o salto ao gol pelo IP Tailscale em Chromium no servidor. Nenhum robô físico ou publicação no site participou do ensaio.
