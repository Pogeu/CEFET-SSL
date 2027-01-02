# Histórico do CEFET SSL

As tags identificam o código de cada marco. Os relatórios descrevem as hipóteses, os métodos e os resultados. As pastas de execução preservam as observações originais.

## Em desenvolvimento

- [Validação do Triângulo](docs/relatorios/triangulo.md) em 100 partidas de cinco minutos, com análise da posição do finalizador no segundo anterior ao chute.

- [Passes e jogo coletivo](docs/relatorios/apoio.md) com previsão de recepção, cobertura, devoluções e treinos MAPPO em CUDA.
- Liga de cinco minutos com sementes pareadas, auditoria de reinícios e intervalo de confiança por semente.
- O [visualizador](simulador/webots/README.md) ganhou mapas de ocupação, passes, chances de gol e navegação pelas perdas de domínio.

## [v0.8.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.8.0) · Jogo aberto e visualização unificada

- [Ataque e validação](docs/relatorios/jogo_aberto.md) com 48 partidas no Webots, classificação de gols após novo domínio e comparação de atores MAPPO em CUDA.
- Um único visualizador para jogos, lances SSL-Vision, disputas grSim e testes de domínio. Exibições permitem escolher equipes e semente. O controle manual permanece no Webots.

## Organização do projeto

- Módulos de física, tática, arbitragem, treinamento e análise organizados por função. Ensaios curtos e partidas arbitradas compartilham o ciclo de jogo.
- Os manifestos novos do laboratório, das partidas e do MAPPO registram o commit e a presença de alterações locais. O visualizador aceita também os replays anteriores.
- Comandos atuais para os experimentos de domínio e grSim em `npm run experimento:dominio` e `npm run experimento:grsim`. Para continuar o treino de ataque, use `python3 -m treinamento.mappo.continuar_ataque`. Para comparar uma rodada, use `python3 -m simulador.webots.analise_rodada`.
- Na repetição do primeiro confronto de 120 s, o commit `bf81719` reproduziu o placar de 4 a 0, os 1.145 eventos e os 1.500 quadros da [partida original](execucoes/v07-rodada-1-20270101T223441907316Z/). Os tempos de processamento variaram. O checkout tinha alterações locais de streaming e arquivos pendentes.

## Marcos experimentais

| Tag | Commit | Evidência |
|---|---|---|
| [v0.7.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.7.0) | `6a9608d` | [Partidas longas, arbitragem e treinamento de ataque](docs/relatorios/partidas.md) |
| [v0.6.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.6.0) | `f0cbb40` | [Física, goleiro, recepção e treino MAPPO](docs/relatorios/fisica_e_recepcao.md) |
| [v0.5.1](https://github.com/Pogeu/CEFET-SSL/tree/v0.5.1) | `1c15b8f` | [Validação de duelos e previsão em lote](docs/relatorios/validacao_webots.md) |
| [v0.5.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.5.0) | `331ac9e` | [Planejador tático e marcação dinâmica](docs/relatorios/planejador.md) |
| [v0.4.1](https://github.com/Pogeu/CEFET-SSL/tree/v0.4.1) | `fa2f514` | [Domínio após lacunas de visão](docs/relatorios/dominio.md) |
| [v0.3.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.3.0) | `9e2ce1d` | [Comparação de interceptação no grSim](docs/relatorios/interceptacao.md) |
| [v0.2.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.2.0) | `69cffc6` | [Dados de visão e integração com o grSim](docs/relatorios/visao.md) |
| [v0.1.0](https://github.com/Pogeu/CEFET-SSL/tree/v0.1.0) | `a18359e` | [Primeiro protótipo de decisões](docs/relatorios/decisoes.md) |

As tags v0.3.0 e v0.4.1 já existiam. As demais da tabela foram anotadas retrospectivamente nos commits correspondentes. O histórico disponível reúne a etapa 0.4 no marco 0.4.1. Não foi identificado um commit separado para 0.4.0.
