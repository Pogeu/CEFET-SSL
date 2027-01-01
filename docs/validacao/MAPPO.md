# MAPPO em simulação tática

## Protocolo fixado antes do treino final

Hipótese. Um ator compartilhado pelos três jogadores pode melhorar o saldo de gols por confronto contra dois estilos reservados. A métrica primária é a diferença entre o saldo da política treinada e o saldo da referência programada, com a mesma formação inicial, o mesmo adversário, a mesma cor e as mesmas perturbações. Métricas secundárias são gols pró e contra, partidas vencidas, empates, derrotas, passes, recepções e chutes. O confronto dura 20 decisões conjuntas.

Usar 4.096 ambientes, 160 atualizações e sementes de treino independentes 601, 602 e 603. Conservar o último ator de cada semente. O artefato destinado ao ensaio 6 × 6 no Webots será o último ator da primeira semente (601), escolhido por ordem antes de medir o conjunto reservado. Não escolher o maior saldo no teste. Comparar com a referência e manter o modelo como opção experimental. Só considerar promoção após teste com física e regras no simulador principal.

No treino usar a distribuição de formação `treino`, oponente de referência e autojogo contra cópias congeladas. Reservar `alas` e `estreito` com duas regras adversárias específicas, `pressao` e `bloco`. As rotinas foram exercitadas sem aprendizagem em testes de desenvolvimento da arena. Nenhuma entra em gradientes, seleção de pesos ou adaptação durante o teste. São variações programadas do mesmo simulador, sem reivindicar generalização a outras equipes reais.

Para cada combinação de formação e adversário, gerar 1.024 episódios com semente 90000000 + 100 × índice de formação + índice do adversário. Usar ambas as cores, mesmos episódios entre políticas, referência e sementes. Total de 8.192 confrontos por ator. Guardar sempre o episódio zero da semente de treino 601 para cada combinação e cor, inclusive falhas. As cores e os diferentes atores repetem cenários. Não somar como observações independentes para inferência estatística.

O teste inicial de desempenho usa 4 atualizações em cada dispositivo, sem autojogo, semente 123. A primeira aquece o sistema. Medir a mediana das outras três, com coleta, vantagem, três épocas e otimização, sincronizando CUDA. A carga por atualização é de 81.920 passos de ambiente. Dispositivos diferentes podem produzir sorteios distintos com a mesma semente. Não comparar qualidade nesse teste.

## Extensão definida após o primeiro painel

Os três atores congelados não escolheram nenhum passe com a ação de maior probabilidade em 8.192 confrontos por semente. O ganho de saldo se concentrou contra pressão. Todos pioraram contra o bloco em relação à referência. Não trocar o ator 601 do teste Webots.

Comparar uma única variante com as mesmas três sementes, arquitetura, tamanho de lote, duração e adversários de treino. Acrescentar 0,20 à recompensa da equipe por recepção que avançar pelo menos 0,8 m na direção de ataque. Pagar no máximo uma vez por posse contínua. O limiar ultrapassa o avanço individual máximo de 0,55 m por decisão. O bônus equivale a um quinto do valor de marcar gol. É uma hipótese exploratória, não uma estimativa calibrada.

Comparar ambas as famílias, sem nova seleção, em duas novas distribuições de formação, diagonal e transição. Os dois adversários novos serão um marcador que persegue os recebedores, com chute de média distância, e uma defesa mista que combina cobertura e pressão. Usar sementes de ambiente a partir de 91000000, mesmo esquema de pareamento e 8.192 confrontos por semente de treino. Comparar tentativa e sucesso dos passes, saldo total e variação contra cada estilo. A maior contagem de passes só justificaria nova avaliação de transferência se acompanhasse saldo consistente em ambos os adversários. Não reajustar usando esse painel.

## Implementação e custo medido

O [treinador](../../treinamento/mappo/treinar.py) segue a estrutura de [MAPPO, Yu et al.](https://arxiv.org/abs/2103.01955). Três agentes compartilham uma rede com 16 entradas locais, duas camadas de 32 unidades tanh e três saídas. A mesma ação discreta tem significado específico para portador, apoio e defesa. O crítico usa 19 entradas globais, incluindo as posições dos seis agentes, a posse e o relógio. Os retornos usam vantagem generalizada com desconto 0,98 e λ = 0,95. Na perda do ator calcula-se a razão entre probabilidade atual e anterior da ação amostrada. O mínimo entre a vantagem multiplicada pela razão e a mesma expressão com razão limitada ao intervalo [0,8, 1,2] restringe o incentivo a mudanças grandes. Otimização com Adam a 0,001, três épocas, entropia com peso 0,015 e minilotes de 16.384.

A [arena em GPU](../../treinamento/mappo/arena.py) resolve deslocamentos, interceptação geométrica e perturbação no chute. Um turno representa uma decisão conjunta com duração variável. Após gol há reposição. Um gol vale 1, uma perda custa 0,08 e o avanço recebe 0,035 por metro na direção do ataque. A recompensa é antissimétrica entre as equipes. Uma cópia do oponente é congelada a cada dez atualizações. Em cada treino, 112 atualizações enfrentaram cópias anteriores e 48 a referência. A simulação usa posse discreta, sem contato do Webots. No 6 × 6, o [adaptador sem PyTorch](../../treinamento/mappo/__init__.py) considera apenas o portador, os dois aliados e os três rivais mais próximos. Apoio, marcação, tomada final de decisão e controle continuam programados. O treinamento não passou gradientes pelo Webots.

Cada execução gerou 13.107.200 passos de ambiente. As seis somaram **78.643.200 passos**. O [teste de custo](../../execucoes/mappo-medicao-20270101T170305982105Z/custo.json) mediu 90.957 passos/s em CPU com uma thread, 181.176 com oito threads e 880.143 na RTX 5060. Ganho de 4,86× sobre oito threads nesse lote. A mediana cobre três atualizações cronometradas após uma de aquecimento. Não estima latência de controle individual.

## Resultados e falhas

No [primeiro painel](../../execucoes/mappo-20270101T170411555067Z/duelos.json) o ganho de saldo é calculado contra a referência jogando nas mesmas condições. Há 4.096 confrontos contra pressão e 4.096 contra bloco para cada ator.

| Semente | Gols pró e contra | Ganho contra pressão | Ganho contra bloco | Passes |
|---|---:|---:|---:|---:|
| 601 | 3.444 × 1.964 | +986 | −17 | 0 |
| 602 | 4.432 × 2.306 | +1.784 | −169 | 0 |
| 603 | 4.576 × 2.111 | +2.121 | −167 | 0 |

O saldo agregado escondeu perda contra bloco. A política determinística aprendeu a privilegiar outras ações. Na extensão comparamos [atores originais](../../execucoes/mappo-20270101T170411555067Z/duelos-extra.json) e [atores com bônus](../../execucoes/mappo-20270101T170608362186Z/duelos-extra.json) no mesmo segundo painel. A tabela usa o saldo bruto de gols em 8.192 confrontos por linha e variante. O saldo da referência nesse painel foi +797.

| Semente | Saldo original | Saldo com bônus | Aumento | Passes recebidos / tentados com bônus |
|---|---:|---:|---:|---:|
| 601 | +3.077 | +3.874 | +797 | 5.963 / 18.186 |
| 602 | +2.866 | +4.134 | +1.268 | 9.508 / 16.297 |
| 603 | +2.089 | +4.209 | +2.120 | 7.118 / 14.543 |

Houve melhora de saldo nas duas estratégias adversárias do segundo painel, nas três sementes. Na 601, apenas 32,8% dos passes foram completados. O bônus pode aumentar tentativas arriscadas. Oponentes e duração continuam simplificados. Não se deve comparar saldos de painéis diferentes como evolução temporal. Tampouco concluímos que o problema inicial contra bloco foi resolvido.

## Reprodução

Usar a [.venv de PyTorch do projeto](../relatorios/validacao_webots.md). O manifesto original foi salvo antes da inclusão da opção de bônus. O código atual usa zero por padrão. Executar a partir da raiz. Os comandos de treino criam diretórios novos. Para avaliar novos pesos, substituir a pasta e omitir `--conferir`.

```bash
.venv/bin/python -m treinamento.mappo.treinar --medir
.venv/bin/python -m treinamento.mappo.treinar --device cuda --updates 160
.venv/bin/python -m treinamento.mappo.treinar --device cuda --updates 160 --bonus-progressao 0.20
.venv/bin/python -m treinamento.mappo.avaliar execucoes/mappo-20270101T170411555067Z --conferir
.venv/bin/python -m treinamento.mappo.avaliar execucoes/mappo-20270101T170411555067Z --extra --conferir
.venv/bin/python -m treinamento.mappo.avaliar execucoes/mappo-20270101T170608362186Z --extra --conferir
```

Reavaliamos os seis atores congelados na mesma GPU. Os três pares de arquivos de métricas e replays foram idênticos byte a byte. Esta verificação reproduz a avaliação, sem supor que o treinamento seja determinístico entre versões de hardware ou software. As duas políticas de inferência do projeto coincidem com as exportações da semente 601.
