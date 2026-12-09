# Busca de contexto — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Encontrar Google Docs pelo conteúdo e responder com trechos e fonte.
**Architecture:** fullText no Drive → IDs do inventário → leitura estrita → trechos verificados, sem índice persistente.
**Tech Stack:** Python/urllib, FastMCP, OAuth existente, pytest.
**Spec:** docs/superpowers/specs/2026-11-13-busca-contexto-design.md

## Global Constraints
Google Docs somente; 3 páginas/100 IDs, 10 leituras, orçamento 45s entre operações, query300/12termos, trecho1200. Preservar consentimentos e perfis pessoais.

## Review Focus
Injeção em query Drive; candidato fora do inventário; termo apenas em título; termo após 12mil caracteres; revogação/versão entre leituras e retorno.

### Task 1: Busca e trechos
Files: src/documenta_works/{context_search,drive,folder_scope,search,document_content}.py; tests/test_context_search.py.
- [x] Escrever testes falhando para busca só no corpo, paginação, limites, termos, client, segurança e privacidade.
- [x] Implementar DriveClient.search_content(terms, page_token=None) -> página de IDs; SelectedFolders delega.
- [x] Implementar AuthorizedSearch.search_context(query, client='', limit=5) e seleção de trecho no texto integral já validado, via read_authorized com termos internos.
- [x] Testar falhas e confirmar verde.

### Task 2: MCP/agentes
Files: mcp_server.py, request_audit.py, profiles.py, assistants.py, doctor.py, bootstrap.py; testes existentes.
- [x] Testar descoberta MCP/auditoria sem texto.
- [x] Registrar search_context e instruções de perguntas contextuais, reformulação de termos, fonte e cobertura.
- [x] Atualizar allowlists, smoke tests e timeouts para leituras contextuais.

### Task 3: Entrega
Files: versão0.3.8, scripts/bootstrap_install.py, docs, dist.
- [x] Executar suíte e ruff; revisão independente e corrigir achados com regressão.
- [x] Build wheel/bundle/ZIP e conferir hashes e fonte; atualizar perfil isolado pelo instalador.
- [x] Confirmar versão/MCP instalado, registrar nota local com limitações.

## Ledger
Usuário pediu implementação após confirmar distinção entre conteúdo e metadados. Execução local direta. Fonte não é repositório Git; não fabricar worktree/commits. Abordagem lexical nativa anunciada antes de implementar; embeddings ficam fora desta entrega.

Conclusão: 560 testes passaram em59.27s; ruff passou. Cinco achados da revisão reproduzidos/corrigidos e revisão final sem pendências identificadas no escopo. Fonte/wheel/ZIP validados; perfil isolado atualizado para0.3.8 com descoberta MCP de cinco ferramentas. Google real e sessão da IA não validados. Evidências: docs/implementation/2026-11-13-busca-contexto.md.
