# CEFET SSL V0.7 experimental · gols e arbitragem automática

1º de janeiro de 2027. A [rodada planejada](../validacao/PROTOCOLO_ATAQUE.md) teve 16 gols em 12 minutos ativos no Webots. A partida adicional de exibição terminou 2 a 2. O ganho apareceu principalmente nas reposições. A política continua experimental, sem mudar o controle manual ou publicar no site.

## Assistir

Na raiz do projeto, com Python 3.10 ou mais recente, escolha um comando.

```bash
# Salvar um HTML autônomo e abrir o arquivo indicado no navegador
python3 -m simulador.webots.visualizar

# Ou servir os replays para outra tela na rede privada
python3 -m simulador.webots.visualizar --servir "$(tailscale ip -4)"
```

O [servidor](../../simulador/webots/visualizar.py) escuta por padrão na porta 8765 do endereço indicado, sem autenticação própria. Restrinja o acesso pela rede. Só entrega a página de replays. Recarregue após concluir novas partidas. O navegador interpola posições a cada 80 ms de jogo gravado e destaca o cruzamento durante 700 ms. Os jogadores no destaque ocupam a posição da última amostra. O placar usa os eventos a cada 8 ms. Escolha **V0.7 · Exibição**, **Tela cheia** ou **Próximo gol**. A barra de espaço pausa, as setas deslocam um segundo e a velocidade vai de 0,25× a 4×. O HTML não executa a estratégia. A tela reproduz partidas concluídas, sem transmissão ao vivo ou controle de robôs.

## Confronto físico simulado

A hipótese era que mirar os cantos livres, distribuir apoios e soltar a bola antes da infração aumentaria as finalizações. O [controlador](../../simulador/webots/partida_arbitrada.py) mantém campo, bola, velocidades de chute de 6,3 m/s e passe de 4,5 m/s, frenagem na recepção e goleiro de cobertura da [V0.6](fisica_e_recepcao.md). O ator de cada versão sugere avançar, passar ou chutar. O planejador pode vetar a sugestão. Para a V0.7 ele compara o centro da janela livre com dois alvos a 42 cm do centro da meta. Estima a distância lateral exigida do goleiro pela projeção da trajetória no plano a 15 cm da linha e pela velocidade atual do goleiro durante o voo. Rejeita alvos bloqueados ou rasantes à trave. Em posição aberta pela lateral, considera o passe para um companheiro próximo da meta. Após 48 cm de condução, procura passe ou chute antes de seguir avançando.

| Jogo e dados | Azul | Amarelo | Saída | Placar azul × amarelo |
|---|---|---|---|---|
| [1](../../execucoes/v07-rodada-1-20270101T223441907316Z/) | V0.7 | V0.6 | Azul | 4 × 0 |
| [2](../../execucoes/v07-rodada-2-20270101T223441907532Z/) | V0.7 | V0.6 | Amarelo | 3 × 1 |
| [3](../../execucoes/v07-rodada-3-20270101T223441907839Z/) | V0.6 | V0.7 | Azul | 0 × 1 |
| [4](../../execucoes/v07-rodada-4-20270101T223509478863Z/) | V0.6 | V0.7 | Amarelo | 0 × 3 |
| [5](../../execucoes/v07-rodada-5-20270101T223509524887Z/) | V0.7 | V0.7 | Azul | 0 × 3 |
| [6](../../execucoes/v07-rodada-6-20270101T223509677058Z/) | V0.6 | V0.6 | Azul | 1 × 0 |
| [Exibição](../../execucoes/v07-exibicao-1-20270101T223550373773Z/) | V0.7 | V0.7 | Azul | 2 × 2 |

Os jogos 1 a 6 usam a semente 707 e 120 s ativos cada. A orientação do cobrador e as posições de apoio variam de forma reproduzível por reinício. Os jogos 5 e 6 são controles com políticas iguais. A exibição adicional tem 300 s e semente 1707. Foram 53 chutes e gols aos 74,880, 124,264, 222,448 e 282,960 s. Cada diretório contém manifesto, resumo e replay com relógio, posições, decisões, contatos, comandos, respostas e tempos por ciclo.

| Indicador nos quatro confrontos diretos | V0.7 Ofensivo | V0.6 Progressivo |
|---|---:|---:|
| Gols em oito minutos | 11 | 1 |
| Gols por minuto | 1,375 | 0,125 |
| Chutes executados | 68 | 16 |
| Passes executados | 15 | 10 |
| Domínios detectados | 118 | 102 |
| Perdas detectadas pelo controlador | 33 | 38 |
| Infrações marcadas | 8 | 42 |

O [comparador](../../simulador/webots/analise_rodada.py) identifica a última reposição antes de cada gol. Oito gols da V0.7 vieram após drible longo do rival, dois após escanteio e um após lateral. O único gol da V0.6 veio após saída de centro. A V0.7 ganhou os quatro jogos, mas a amostra compartilha uma semente e o adversário cede muitas cobranças. Não há evidência suficiente de superioridade em jogo aberto. O contraste reúne treino, tática e posicionamento. Perda é a transição que o controlador registra ao perder domínio, excluindo chutes e passes deliberados.

## Arbitragem e falhas encontradas

O [árbitro local](../../simulador/webots/autoref.py) usa posições e contatos do Webots. O [SSL Game Controller](../../simulador/webots/arbitro.py) em modo CI recebe o rastreamento e os pedidos de comando, confirma interrupções, placar e reinícios. A decisão de infração é local. Cada jogo tem contêineres isolados e relógio ativo próprio. A auditoria verifica os comandos em ordem, a cor da reposição, o cruzamento completo nos gols, as quantidades de ciclos e quadros, o placar final e HALT.

A referência é o [regulamento da SSL](https://robocup-ssl.github.io/ssl-rules/sslrules.html), especialmente as regras de bola fora, reinícios, toque duplo e condução acima de 1 m. O ensaio simplifica o regulamento. A separação exige 25 mm além do contato, os contatos simultâneos são ambíguos, os jogadores são reposicionados nas interrupções e o Supervisor usa tiro direto nas reposições fora do centro. A parada por 5 s sem deslocamento superior a 5 cm é uma convenção do laboratório. Faltam detecção de colisões faltosas, invasão de área, cartões, impedimentos à reposição e fases oficiais. Não é uma partida oficial.

- O piloto inicial terminou 1 a 1. Bola travada na área gerava uma cobrança ofensiva muito próxima da meta. A reposição nesses casos agora é defensiva e lateralizada.
- Com posições fixas, o piloto de 60 s repetiu o ciclo de falta, chute e defesa. Variamos cobranças e apoios por semente, com a mesma lógica para ambas as cores. Os pilotos foram preservados localmente e excluídos da rodada e da tela.
- O teste de limites encontrou o centro do cobrador 1,9 mm além do limite de 4,41 m em um caso sintético. Limitamos o ângulo de aproximação. A correção não afeta as posições usadas nos seis jogos. Foram testadas mil combinações de posição, cor e semente.
- Nos seis jogos houve 190 interrupções além dos 16 gols. Foram 69 dribles longos, 54 paradas na área, 47 laterais, 11 escanteios, 7 tiros de meta e 2 outras paradas. O percentil 95 por jogo variou de 2,046 a 2,120 ms na observação, consulta ao GC e decisão. A medição exclui o passo de física, classificação posterior e pausas, portanto não mede a latência ponta a ponta.

## Treinamento em GPU

O [treino](../../treinamento/mappo/continuar_ataque.py) partiu dos atores progressivos 601, 602 e 603 da [etapa anterior](../validacao/MAPPO.md), com críticos e otimizadores novos. O lote anterior mediu 4,86× de ganho na GPU sobre oito threads da CPU. Desta vez, cada ator fez 200 atualizações de 4.096 ambientes por 20 decisões, 142 contra cópias anteriores, 33 contra a referência e 25 contra bloco baixo. Peso do gol de 1 para 1,5 e bônus de progressão de 0,20 para 0,10. Sem prêmio por tentativa. Foram **49.152.000 passos** em 59,20 s acumulados nas atualizações, aproximadamente 830 mil passos/s na RTX 5060, com PyTorch 2.11 e CUDA 12.8. Esse tempo exclui preparação, avaliação e gravação.

O [painel](../../execucoes/mappo07-20270101T222759976605Z/avaliacao.json) usa o ambiente reduzido 3 × 3, duas formações reservadas, os dois lados, bloco baixo conhecido e adversário misto fora do treino. Há 8.192 episódios por semente e versão. Reavaliamos os atores congelados na GPU e conferimos as métricas e as [16 amostras](../../execucoes/mappo07-20270101T222759976605Z/amostras.json).

| Semente | V0.6 feitos / sofridos | V0.7 feitos / sofridos |
|---|---:|---:|
| 601 | 4.804 / 3.930 | 4.976 / 2.553 |
| 602 | 4.758 / 3.529 | 6.012 / 3.965 |
| 603 | 4.527 / 3.265 | 5.416 / 2.728 |
| Total | 14.089 / 10.724 | 16.404 / 9.246 |

Os gols cresceram 16,4%. O saldo por episódio melhorou em 8.691 pares, piorou em 6.083 e empatou em 9.802. O ganho de gols foi maior contra o bloco conhecido, de 4.487 para 6.623, que contra o misto, de 9.602 para 9.781. A semente 602 sofreu mais gols. Mantivemos a [601](../../treinamento/mappo/politica_ataque.json) conforme o protocolo. O treino tático 3 × 3 não modela contatos do Webots.

## Reprodução e próximos testes

Use a raiz do checkout. Para simular, use Docker com as imagens indicadas em `simulador/webots/run.py` e `simulador/webots/arbitro.py`. Para treinar, use o ambiente local com PyTorch e CUDA. Para apenas conferir os jogos gravados basta Python.

```bash
python3 -m simulador.webots.temporada --conferir execucoes/v07-rodada-* execucoes/v07-exibicao-*
python3 -m simulador.webots.analise_rodada execucoes/v07-rodada-*
.venv/bin/python -m treinamento.mappo.continuar_ataque --conferir execucoes/mappo07-20270101T222759976605Z
python3 -m unittest discover -s simulador/webots
.venv/bin/python -m unittest discover -s treinamento
npm test
npm run verificar

# Novos experimentos em diretórios próprios
python3 -m simulador.webots.temporada --rodada --segundos 120
python3 -m simulador.webots.temporada --exibicao --segundos 300
.venv/bin/python -m treinamento.mappo.continuar_ataque
```

Se houver mais de uma rodada, passe ao comparador os seis diretórios de uma única rodada. O novo treino salva os atores sem instalar automaticamente pesos na simulação. As verificações passaram em 42 testes do simulador e 39 do treinamento, além da suíte Node e da reprodução dos recortes e CSVs anteriores. No navegador conferimos troca de partida, salto ao próximo gol, pausa, velocidade 4×, tela cheia e placar.

Próxima hipótese a testar em outras sementes e em jogo aberto é reduzir as paradas na área com saída ativa do goleiro e medir rebotes sob pressão. Comparar a mesma tática com os dois atores e sem sugestão neural para separar o efeito do treino. Registrar separadamente gols de reposição, em transição e após passes em movimento.
