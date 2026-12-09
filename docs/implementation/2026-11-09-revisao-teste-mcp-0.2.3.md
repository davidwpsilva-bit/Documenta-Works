# Revisão das evidências do teste externo 0.2.3

Data: 2026-11-09T11:00:36.258996-03:00
Projeto: /home/davidwp/smart-folder-local-only

Conferidos relatório 2026-11-09-teste-instalacao-atualizacao-mcp-0.2.3.md, log cenario3-update.log e pytest-agent.log. Logs confirmam instalação 0.2.3 e preservação do contexto com integração Kiro pendente; 181 testes da suíte selecionada passaram em 3.48s. Os 255 anteriores correspondem à regressão completa, não à mesma seleção. Instalação anterior no teste foi sintética; detecção dos três provedores foi com stubs. MCP stdio real foi exercitado, não sessões reais dos provedores.

Verificação atual observada: /home/davidwp/.local/bin/kiro-cli informa 2.20.1; /usr/bin/kiro-cli informa 2.2.1. Ambos existem; o PATH isolado explica a divergência. Não alterar o portão de versão apenas para aceitar a versão antiga.

Classificação recomendada para cenários 2/3: componentes preservados/atualizados, integração pendente (exit 1), não homologação integral. Runtime parcial órfão e exit code ambíguo devem ser tratados antes da distribuição.

Lint: .venv-agent tem ruff 0.15.0 com regras padrão E/F; log externo declara 0.17.4 e inclui I/BLE/PLW. Causa da diferença de regras ainda não confirmada; não atribuir os 78 achados somente a mudança de versão nem removê-los indiscriminadamente. Fixar versão e configuração explícita é recomendação, não alteração executada.

Nenhum código corrigido ou temporário removido nesta revisão. Windows nativo, OAuth/cofre e sessões reais continuam pendentes. [[Agentes]] [[Skills]] [[Documenta Works]]. Evolução de [[2026-11-09-103000-codex-documenta-works-atualizacao-instalador]].
