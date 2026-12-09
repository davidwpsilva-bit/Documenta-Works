# Documenta Works 0.5.1 — progresso de embeddings

Data: 2026-11-13T15:49:25.784559-03:00. Projeto: /home/davidwp/smart-folder-local-only.

Pedido: mostrar carregamento e avanço ao preparar embeddings. Implementado callback opcional de SemanticContext.prepare através de AuthorizedSearch até SetupController. semanticProgress no status contém fase, contagens de documentos/trechos, tempo decorrido e segundos sem avanço; não inclui nomes nem conteúdo. Painel inline em setup_page mostra leitura/modelo/embeddings/conferência, conclusão, lote parcial ou erro; aviso de demora após 45 segundos sem evento. Sem previsão artificial de término nem porcentagem global. Exceções encerram o indicador via finally. Lotes/checkpoints existentes preservados.

Validação: 670 testes passaram em 38 s, Ruff passou. Três regressões novas cobrem eventos reais sem texto, término parcial com contagens e falha sem spinner permanente. Teste Playwright tools/check_semantic_progress_ui.cjs passou com HTTP/CSP real e dados sintéticos, estados model/embedding/partial/error/complete, aviso de demora, mobile sem overflow. Capturas inspecionadas e guardadas em docs/implementation/progress-0.5.1/. Teste antigo teve mock atualizado para callback opcional.

Instalador dist/documenta-works-installer-0.5.1.zip gerado. SHA256 ffe54537755aae7162347b1ff6875f5e9e53211fd2e991242891c719840b9aa2. Perfil /home/davidwp/documenta-works-teste/ambiente atualizado para 0.5.1 pelo instalador; arquivos instalados comparados byte a byte com fontes. Validações do instalador incluem seis ferramentas MCP e modelo local preparado.

Não interrompido servidor/lote 0.5.0 em andamento. Painel novo requer reabrir pelo lançador depois do lote atual; não há migração de progresso em memória entre processos. Não enviados prompts pagos nem iniciada nova indexação real de documentos nesta tarefa. Aviso de demora não comprova travamento; orçamento do núcleo é cooperativo entre operações. Windows nativo não homologado nesta tarefa.

Fontes: src/documenta_works/semantic_context.py, search.py, browser_setup.py, setup_page.py; tests/test_semantic_context.py, test_agent_browser_setup.py, test_semantic_integration.py; docs/superpowers/specs/2026-11-13-semantic-progress-design.md. Evolui [[2026-11-13-152834-codex-documenta-050-chat-kiro]].
