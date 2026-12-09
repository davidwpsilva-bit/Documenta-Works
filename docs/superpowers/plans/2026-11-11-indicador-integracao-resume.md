# Indicador de integração e abertura do instalador

Pedido: tornar visível a presença do agente/MCP na IA escolhida e corrigir o erro relatado de `setup-web --resume` na 0.3.3.

Evidência: bootstrap_install.launch_web envia --resume; cli.main não declara esse argumento para setup-web, embora browser_setup.main o aceite. Teste anterior do instalador apenas conferia a lista de argumentos com subprocesso simulado, sem atravessar o parser real.

- [x] Testar o parser real com os argumentos montados pelo instalador e encaminhar --resume; preservar contexto e --no-browser.
- [x] Adicionar resumo persistente e visível da integração por IA, indicando arquivos próprios verificados, teste stdio local e verificação de sessão pendente, sem extrair configuração/segredos.
- [x] Acrescentar comandos de verificação da IA e instruções no mesmo ambiente (WSL/Windows), sem prometer selo dentro do aplicativo nem confundir agente com MCP.
- [x] Validar suíte, Ruff, interface HTTP/CSP e wheel isolado; empacotar 0.3.4 preservando versões anteriores e registrar evidências.

Decisões: usar somente leitura no indicador; testar MCP apenas por ação explícita. Não executar modelo, iniciar OAuth, alterar integração pessoal ou criar plugin/skill adicional. Registro de arquivo global não prova descoberta/conexão na sessão da IA. Referências atuais do Codex: https://learn.chatgpt.com/docs/extend/mcp?surface=cli e https://learn.chatgpt.com/docs/agent-configuration/subagents .

Concluído: 461 testes, Ruff, navegador sintético e abertura real pelo wheel com --resume passaram. Revisão independente sem achados acionáveis. Relatório: docs/implementation/2026-11-11-indicador-integracao-abertura-034.md.
