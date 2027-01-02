# Simulador e replays

Na raiz do projeto, execute `python3 -m simulador.webots.visualizar` para gerar o visualizador offline ou `python3 -m simulador.webots.visualizar --servir "$(tailscale ip -4)"` para usá-lo na rede privada. A interface lê as partidas e medições concluídas. O controle manual fica no [Webots](webots/README.md).

O [guia principal](../README.md) descreve as fontes de replays e os comandos de treino. Os arquivos do antigo protótipo web estão [no histórico do Git](https://github.com/Pogeu/CEFET-SSL/tree/c945fe3dc5a50186529541f6a783b94778a98610/simulador).
