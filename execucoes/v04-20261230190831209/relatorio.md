# Experimento automatizado 0.4.1

Natureza: cenários sintéticos; estimativas geométricas sem sensor de contato.

- Casos de domínio: 30 (15 positivos e 15 negativos).
- F1 de posse geométrica: v0.3 75.0%; v0.4 100.0%.
- Erro médio de passe: v0.3 0.429 m; v0.4 0.057 m.
- Chutes bloqueados: v0.3 30/30; v0.4 0/30.
- Após lacunas de visão de 500–900 ms, falsas posses: 30/30 em v0.4.0 e 0/30 em v0.4.1. A readquisição ocorreu em 200 ms de evidência contínua nos 30/30 casos.
- Custo CPU médio do seletor v0.4: 5.06 µs por chamada, medido em Node v24.18.0; o ciclo da ponte é 20 ms.

Esses cenários validam regras e estimativas sob movimento constante. Não substituem partidas pareadas no grSim nem confirmam contato físico. Próxima etapa: executar séries com seed e salvar visões, comandos e replays completos no simulador.
