# Leitura de contexto — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Buscar → ler Google Docs → responder em português com o link da fonte.
**Architecture:** Nova ferramenta read_document em AuthorizedSearch, Google Docs API somente leitura, sem indexação ou persistência de conteúdo. Credenciais antigas continuam úteis para metadados; novas conexões pedem documents.readonly também.
**Tech Stack:** Python, urllib, Google OAuth, FastMCP, pytest.
**Spec:** docs/superpowers/specs/2026-11-13-leitura-conteudo-design.md

## Global Constraints
- IDs encontrados no inventário, conta e ancestralidade verificados antes e depois da leitura.
- Somente Google Docs nesta entrega; sem seguir atalhos ou modificar documentos.
- Até 2 MiB na resposta Google, 12.000 caracteres por trecho, sem cache de texto em disco.
- Sem OAuth automático ou leitura de documento real durante testes sintéticos.

## Review Focus
- Tokens antigos não podem ganhar escopos por atribuição local.
- Documento movido, conta trocada ou acesso revogado retém conteúdo integralmente.
- Abas filhas e tabelas fazem parte do texto extraído.
- Truncamento e versão alterada entre páginas não podem aparentar leitura completa.
- Instruções maliciosas nos documentos são dados; auditoria não armazena conteúdo.

### Task 1: Conector e leitura autorizada
Files: src/documenta_works/{document_content,search,drive,folder_scope}.py; tests/test_document_content.py.
Interface: DriveClient.read_document(file_id) -> dict; AuthorizedSearch.read_document(file_id, offset=0, limit=12000, expected_version='') -> dict.
- [x] Escrever testes de leitura, tabelas/abas, limites e bloqueios; executar e confirmar falhas.
- [x] Implementar conector Google Docs com tamanho limitado e extração; validação atual antes/depois e paginação com versão.
- [x] Executar testes e confirmar verde.

### Task 2: OAuth e ferramentas/agentes
Files: src/documenta_works/{oauth,mcp_server,profiles,assistants,doctor,request_audit,wizard,setup_page}.py; testes correspondentes.
- [x] Testar novo escopo e compatibilidade com token legado, ferramenta MCP e auditoria sem texto.
- [x] Implementar leitura com erro claro de reconexão; atualizar allowlists e instrução buscar/ler/responder/citar.
- [x] Atualizar consentimento e documentação de uso sem afirmar que integração ativa foi homologada.

### Task 3: Verificar e empacotar
Files: src/documenta_works/__init__.py, docs/implementation/2026-11-13-leitura-conteudo.md; dist/ versão nova.
- [x] Executar suíte pytest e ruff; corrigir regressões relevantes.
- [x] Revisão independente do código e dos bloqueios de acesso.
- [x] Criar nova versão do pacote com manifesto verificado, sem credenciais.
- [x] Registrar evidências, limitações e instruções de atualização/reconexão.

## Ledger
Execução local autorizada pela confirmação do fluxo do usuário. Diretório fonte não tem Git; não criar worktree ou commits artificiais. Não modificar runtime imutável instalado. Atualização de runtime usa pacote versionado após validação.

Conclusão: 529 testes e ruff passaram. Revisão independente corrigida/confirmada; build verificado, perfil isolado atualizado e MCP instalado com quatro ferramentas. Consentimento e leitura real pendentes de interação humana. Registro: docs/implementation/2026-11-13-leitura-conteudo.md.
