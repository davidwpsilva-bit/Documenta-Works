# Documenta Works (`0.7.5`) — Documentação Técnica da Aplicação

Documentação de arquitetura e referência do código-fonte da versão atual (`0.7.5`), localizada em `src/documenta_works/` e empacotada em `packaging/`.

> Para fórmulas de pontuação, limiares, chunking, embeddings, criptografia do índice vetorial e pipeline de sincronização em profundidade, consulte **[`docs/MOTOR-DE-BUSCA.md`](MOTOR-DE-BUSCA.md)**.

---

## 1. Propósito e escopo da versão atual (`0.7.5`)

O **Documenta Works** é uma aplicação local (Windows x64 e Linux/WSL x86_64) que permite pesquisar e fazer perguntas em linguagem natural sobre documentos autorizados do **Google Drive** usando a própria conta Google do usuário, sempre com fontes verificáveis e links diretos.

### O que a aplicação executa hoje
- **Autenticação OAuth2 Desktop PKCE** por usuário com escopos estritamente somente leitura para Drive, Docs, Sheets e Slides, guardando tokens no **cofre nativo do sistema operacional** (`WinVaultKeyring`, `SecretService` ou `macOS Keychain`, sem fallback em arquivo).
- **Sincronização incremental de metadados** via Google Drive Changes API (por corpus: `user` + cada Shared Drive) com checkpoint retomável e promoção atômica para `inventory_latest.json`.
- **Extração efêmera de texto** em memória para **11 formatos** (Google Docs, Sheets, Slides, PDF com fallback `pypdf` + OCR local, DOCX, XLSX, PPTX, Markdown, TXT, CSV até 128 MiB em streaming e JSON).
- **Motor de busca híbrido local** combinando embeddings multilíngues ONNX (`paraphrase-multilingual-MiniLM-L12-v2`, 384d, FastEmbed `0.7.4`), índice vetorial criptografado com **AES-256-GCM** (`semantic-index.enc`, zero texto em disco), bônus lexical de título/caminho, escopo por cliente/pasta e dupla revalidação ao vivo de permissões (ACL).
- **Interface local web / Desktop Electron** (`127.0.0.1`) com telas autocontidas de configuração/visão geral (`setup_page.py`) e chat documental (`chat_page.py`), sem ativos remotos.
- **Orquestração de chat com 3 provedores de IA locais** (**Codex CLI**, **Claude Code CLI** e **Kiro CLI via ACP**) executados em sandbox/modo efêmero **zero-tool**, impedindo acesso a arquivos, terminal ou internet pelo modelo.
- **Servidor MCP local (`stdio`)** com 6 ferramentas fail-closed e integração automática no perfil de usuário do Codex, Claude Code e Kiro.
- **Auditoria operacional local sem PII** (`RequestJournal`) com retenção automática de 30 dias e empacotamento Desktop (Windows NSIS assinado via Authenticode; Linux `.deb`, `.tar.gz` e `.AppImage`).

### O que a aplicação NÃO faz
- **Nunca altera, move, renomeia ou exclui arquivos no Google Drive** (apenas HTTP `GET`).
- **Nunca grava texto de documentos em disco** (todo trecho é lido ao vivo do Drive e conferido por SHA-256).
- **Não consulta Triskelion, TiFlux ou sistemas de contratos** (escopo exclusivo em documentos autorizados no Google Drive).
- **Não usa fallback de cofre em texto puro**, nem fallback silencioso de busca semântica para busca lexical.

---

## 2. Arquitetura geral e fluxo de dados

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                    Superfícies de Entrada                               │
│  • App Desktop Electron (packaging/windows/main.cjs)                    │
│  • Navegador local → LocalServer 127.0.0.1 (browser_setup.py)           │
│  • Clientes MCP externos (Codex / Claude Code / Kiro → mcp_server.py)   │
│  • CLI (cli.py / bootstrap.py)                                          │
└───────────────────┬───────────────────────────────┬─────────────────────┘
                    │                               │
                    ▼                               ▼
     ┌────────────────────────────┐   ┌────────────────────────────┐
     │   ChatController           │   │   FastMCP ("Documenta      │
     │   (chat_controller.py)     │   │   Works", stdio)           │
     │   • @-menções, paginação   │   │   • 6 ferramentas          │
     │   • auto-expansão (2x)     │   │   • timeout 90s / 600s     │
     │   • Prompt + citações [n]  │   │   • RequestJournal         │
     │   • Codex / Claude / Kiro  │   └─────────────┬──────────────┘
     │     (zero-tool / efêmero)  │                 │
     └──────────────┬─────────────┘                 │
                    └───────────────┬───────────────┘
                                    ▼
     ┌─────────────────────────────────────────────────────────────┐
     │            Núcleo de Busca e Autorização                    │
     │  AuthorizedSearch (search.py)                               │
     │   ├── DocumentIndex (catalog.py)     ← inventory_latest.json│
     │   ├── SemanticContext                ← semantic-index.enc   │
     │   │    ├── LocalEmbeddings (ONNX-Q)    (AES-256-GCM)        │
     │   │    └── SemanticStore (DWS2)                             │
     │   ├── document_content.py + local_ocr.py + read_recovery.py │
     │   └── SelectedFolders / DriveClient (drive.py, GET-only)    │
     └──────────────────────────────┬──────────────────────────────┘
                                    │
                                    ▼
     ┌─────────────────────────────────────────────────────────────┐
     │   Segurança e Estado Local                                  │
     │   • OAuth2 PKCE (oauth.py) ↔ SecureVault (vault.py, OS)     │
     │   • RequestJournal (30d, sem PII) · operation_budget.py     │
     │   • Sync incremental (incremental_sync.py / sync.py)        │
     └─────────────────────────────────────────────────────────────┘
```

---

## 3. Mapa completo de módulos (`src/documenta_works/`)

### 3.1 Núcleo de busca, catálogo e embeddings
| Módulo | Função exata no código |
|---|---|
| `catalog.py` | Carrega `inventory_latest.json` (fallback `candidate.json`) e `folder_associations.json`; normalização NFKD, stopwords pt-BR, `TOPICS`, `is_noise_file`, `resolve_client`, pontuação lexical e reconstrução de árvore de pastas (inclui leitura `?mode=ro` de `sync-progress.sqlite3`). |
| `search.py` | `AuthorizedSearch`: fail-closed sobre `DocumentIndex`, `_FolderCache`, `_authorized()` (até 64 saltos), `_snapshot()` (100 candidatos / 8 workers / 15s), `search`, `clients`, `resolve_filename_mentions`, `chat_clients`, `read_documents_for_chat`, `related_metadata`, `_refresh_document_metadata`. |
| `semantic_context.py` | `SemanticContext`: indexação incremental (`prepare`, lotes de 100 docs / 16 chunks, checkpoint a cada 20 docs ou 25s) e busca híbrida (`search`: cosseno + bônus lexical + tiers de título + diversificação por cliente + releitura ao vivo + verificação SHA-256 + pós-checagem de ACL). |
| `semantic_store.py` | `SemanticStore`: arquivo único `semantic-index.enc` criptografado com AES-256-GCM (formato `DWS2`, AAD `[context_id, fingerprint]`, chave 32B no `SecureVault`, teto 1 GiB / 10.000 docs / 200.000 chunks). |
| `local_embeddings.py` | `LocalEmbeddings` e `prepare_local_model`: FastEmbed `0.7.4` (ONNX CPU), modelo `paraphrase-multilingual-MiniLM-L12-v2` (384d) verificado por 5 hashes SHA-256, chunker determinístico (112 tokens / 900 chars / 16 overlap). |
| `context_search.py` | Busca auxiliar via Drive `fullText` restrita a Google Docs (`MAX_PAGES=3`, `MAX_READS=10`, `45s`, `select_window` sobre `content_spans`), exposta apenas via `search_keyword_context` (nunca fallback da semântica). |

### 3.2 Extração de conteúdo, Google Drive e sincronização
| Módulo | Função exata no código |
|---|---|
| `document_content.py` | `read_authorized()` com dupla checagem de ACL e 11 extratores: Google Docs/Sheets/Slides (APIs nativas), PDF (stdlib CMap/Flate + fallback `pypdf`/OCR), DOCX/XLSX/PPTX (`zipfile`/`ET` protegidos), MD/TXT/JSON/CSV (streaming até 128 MiB), normalização e detecção de templates. |
| `local_ocr.py` | `recognize_pdf_image()`: OCR local sobre imagens XObject de PDFs sem texto selecionável (`Windows.Media.Ocr` via PowerShell no Windows; `tesseract stdin stdout` no Linux/macOS; timeout 12s; guards `<50px` e `>12 MP`). |
| `read_recovery.py` | `find_live_folder_path()` (BFS priorizado de até 100 pastas / 10.000 entradas / 15s para recuperar ancestrais) e `recover_pdf_text()` (`pypdf` até 500 páginas + até 4 tentativas de OCR). |
| `drive.py` | `DriveClient`: cliente HTTP `GET`-only (TLS keep-alive por thread, sem redirects, 3 tentativas com backoff exponencial em `429`/`5xx`/rate limit), `resourceKey` em memória (`X-Goog-Drive-Resource-Keys`), `supportsAllDrives`, `VIRTUAL_ROOTS` (`all_shared`, `all_drive`) e catálogo de erros sanitizados `DRIVE_ERROR_GUIDANCE`. |
| `folder_scope.py` | `parse_selection()` (1–100 pastas reais, rejeitando raízes virtuais), `selection_id()` (`selection-<sha256>`) e proxy `SelectedFolders` que aplica fronteira fail-closed multi-pasta. |
| `folder_selection.py` | Persistência de rascunhos de seleção de pastas por conta em `folder-selections/<sha256>.json` com `resourceKey` isolado no `SecureVault`. |
| `folder_names.py` | `NameCache`: substitui rótulos placeholder (`Pasta por link/ID · ...`) pelo nome real da pasta no Drive (supressão de retry de 300s em falhas). |
| `sync.py` | Dispatcher `sync_inventory()` (incremental ou completo), varredura BFS retomável (`auto_resume`) para raízes virtuais, lock `.sync.lock` e promoção atômica para `inventory_latest.json`. |
| `incremental_sync.py` | Motor de baseline + delta via Drive Changes API (`user` + Shared Drives), `incremental-baseline.json`, poda recursiva segura de itens removidos/movidos e revalidação de raízes pré-promoção. |
| `sync_checkpoint.py` | `checkpoint_lock()` (advisory lock OS `flock`/`msvcrt.locking`) e `SyncCheckpoint` (`sync-progress.sqlite3` em modo `0o600`, `PRAGMA synchronous=FULL`). |
| `operation_budget.py` | `operation_budget(seconds)` e `check_budget()` baseados em `contextvars.ContextVar` monotônico (escopos internos só podem reduzir o prazo). |

### 3.3 Orquestração de Chat, provedores de IA e MCP
| Módulo | Função exata no código |
|---|---|
| `chat_controller.py` | `ChatController`: validação de entrada (`1..900` chars, até 5 `@fileIds`/`@folderIds`), autocompletar local (`suggest_documents`), detecção de cliente/menções de arquivo, continuidade conversacional, até 2 ondas automáticas de expansão, paginação `"Ler o próximo documento"`, proteção contra prompt injection, sanitização de URLs/campos internos e persistência opcional de conversas (`saved_chats/`, máx. 50 × 512 KiB). |
| `chat_providers.py` | `configured_provider()` e `AssistantCLI`: abstração para **Codex CLI** (`exec --sandbox read-only --ephemeral --ignore-user-config --disable ... -c approval_policy=never -c web_search=disabled --json`), **Claude Code CLI** (`--print --safe-mode --tools "" --no-session-persistence --output-format json`) e **Kiro CLI** (`KiroACPProvider`). |
| `kiro_chat.py` | `KiroACPProvider`: cria workspace temporário `0o700` com agente zero-tool (`tools: []`, `includeMcpJson: false`, `chat.disableInheritingDefaultResources: true`), conecta via SDK `agent-client-protocol` (`kiro-cli acp --agent-engine v2`), nega todas as permissões/RPCs de filesystem/terminal e limita saída a 48.000 chars. |
| `kiro_version.py` | Contrato de versão mínima do Kiro CLI: `MIN_KIRO_VERSION = "2.20.1"`, `KIRO_ENGINE = "v2"`. |
| `mcp_server.py` | `FastMCP("Documenta Works")` sobre `stdio`, pré-carregamento nativo (`numpy`/embeddings), 6 ferramentas registradas com timeout em daemon thread (`90s`, `600s` em `prepare_context_index`) e auditoria fail-closed. |
| `assistants.py` | Detecção de binários/apps (Windows PATH/Appx/npm, Linux login-shell + diretórios conhecidos + walk limitado de 2,5s), orquestração de integração (`prepare_integration`, `auto_integrate`). |
| `global_integration.py` | Instalação, diagnóstico e remoção segura da integração MCP + agente nomeado no escopo do usuário para Codex, Claude Code e Kiro, com recibo `global-integrations.json`, backups em `global-backups/`, marcadores `.owned` e proteção contra sobrescrita de edições manuais. |
| `profiles.py` | Gera e valida o perfil Kiro (`render_profile`, `install_profile`, `validate_profile`) com allowlist exata das 6 ferramentas `@documenta_works/*`. |
| `codex_detection.py` | Cascata de detecção do Codex no Windows: CLI nativa → Codex Desktop Appx (`Get-AppxPackage`) → sonda diagnóstica WSL (sem ponte implícita). |
| `wsl_probe.py` | Sonda somente leitura de até 4 distribuições WSL (`wsl.exe --list --quiet` + `/bin/sh -c` para `codex --version`), ignorando `docker-desktop*`. |

### 3.4 Interface local, segurança, CLI e ciclo de vida
| Módulo | Função exata no código |
|---|---|
| `browser_setup.py` | `LocalServer(ThreadingHTTPServer)` em `127.0.0.1:0`, token de sessão de 32 bytes na URL + CSP nonce + `X-Documenta-Session`, 6 rotas `GET` + 20 rotas `POST`, `SetupController` para jobs em background (sync, indexação semântica em loop, OAuth, diagnóstico). |
| `setup_page.py` | HTML/CSS/JS autocontido (zero ativos externos) da Visão Geral, Configuração em 3 etapas e Ajuda da TI. |
| `chat_page.py` | HTML/CSS/JS autocontido do Chat em 3 colunas (trilho + conversas salvas, área de conversa com `@`-menções e painel Fontes com parser seguro de citações `[n]` sem `innerHTML`). |
| `browser_launcher.py` | Detecta perfil Chrome/Chromium existente via `Local State` (`<= 8 MiB`, sem ler cookies/senhas), priorizando e-mail informado ou `@dati.com.br`, com fallback para `webbrowser.open`. |
| `oauth.py` | Fluxo OAuth2 Desktop PKCE (`InstalledAppFlow`), servidor loopback descartável `127.0.0.1:0` (timeout 180s), CSRF `hmac.compare_digest`, supressão de logs de bibliotecas OAuth, checagem estrita de escopos, validação de conta (`permissionId`/e-mail) e refresh persistido no cofre. |
| `desktop_oauth.py` | Validação estrita do JSON `{"installed": {...}}` (`<= 64 KiB`, `auth_uri`/`token_uri` oficiais, sem tokens de usuário nem service accounts). |
| `oauth_provision.py` | Importa o JSON OAuth Desktop para `<paths.config>/google-oauth-client.json` preservando arquivo válido já existente. |
| `vault.py` | `SecureVault`: fail-closed sobre `WinVaultKeyring`, `macOS.Keyring` ou `SecretService.Keyring`. Divide segredos `> 900` chars em blocos de `600` bytes sob manifesto `dwv3:<hex32>:<count>:<sha256>` para respeitar o limite do Windows Credential Manager com integridade SHA-256. |
| `config.py` | `read_config()` (sem segredos, apenas referências ao cofre) e `load_service()` (monta `SecureVault` + `DriveClient`/`SelectedFolders` + `AuthorizedSearch` + `SemanticContext`). |
| `paths.py` | `resolve_paths()` (Windows `~/AppData/Local/DocumentaWorks` e Linux/WSL XDG), `context_key()`, `atomic_json()` (`0o700`, `fsync`, sem symlinks) e `operation_lock()`. |
| `request_audit.py` | `RequestJournal`: registros JSON sem PII em `<paths.logs>/requests/YYYY-MM-DD/<uuid4>.json`, retenção automática de `30` dias com verificação TOCTOU (`st_dev`, `st_ino`, `st_size`, `st_mtime_ns`). |
| `error_reports.py` | Opt-in separado (`gmail-reports.json`) que envia exclusivamente `(timestamp UTC, versão, operação, código de erro)` em thread limitada por `BoundedSemaphore(4)`. |
| `cli.py` | Entrypoint `documenta-works` com 19 subcomandos e sanitização de exceções. |
| `bootstrap.py` | Despacho autenticado (`main`, `mcp_main`) que verifica recibo Ed25519 e árvore SHA-256 do release ativo antes de executar em subprocesso isolado `-I -B`, além de `install_update` e `uninstall_owned`. |
| `release.py` | Verificação de manifestos assinados com **Ed25519**, proteção contra traversal/downgrade/zip-bomb (`<= 256 MiB`) e ativação atômica em `releases/`. |
| `doctor.py` | `probe_mcp()` (testa `stdio_client` + exatas 6 ferramentas em 12s) e `run_doctor(online=...)` (runtime, ambiente, config, integrações globais, cofre e status online do Drive). |
| `preflight.py` | Verificação dos 6 módulos obrigatórios (`anyio`, `mcp`, `keyring`, `google.auth`, `google_auth_oauthlib`, `sqlite3`), plataforma (`windows`/`linux`/`wsl`), arquitetura `x86_64`, Python `>= 3.12` e assistentes. |
| `runtime_cleanup.py` | Remove runtimes órfãos em `<base>/runtimes/` com marcador `.documenta-owned`, protegendo `runtime`/`previous_runtime`, referências em `global-integrations.json` e processos ativos (`EnumProcesses` / `/proc/<pid>/exe`). |
| `shortcuts.py` | Cria/remove atalhos do usuário (`.vbs` no Windows, `.desktop` no Linux/WSL) protegidos por recibo SHA-256 (`shortcuts.json`). |
| `setup_context.py` | Valida arquivo descartável `documenta-works-setup.json` (`<= 8 KiB`, `st_nlink == 1`) para pré-preencher IA, e-mail e raiz na tela de configuração. |
| `wizard.py` | Assistente interativo de terminal em 9 passos retomáveis (`documenta-works setup`). |
| `uninstall.py` | Remoção conservadora de arquivos de release verificados por Ed25519 + SHA-256, preservando dados e credenciais do usuário. |

---

## 4. Orquestração de Chat e provedores de IA

### 4.1 Ciclo de um turno no `ChatController` (`chat_controller.py`)

1. **Validação**: pergunta entre `1` e `900` caracteres; no máximo `5` `fileIds` e `5` `folderIds` (`[A-Za-z0-9_-]{1,200}`); limite de `32` mensagens por conversa.
2. **Auditoria e prazo**: inicia `RequestJournal.begin("chat_turn", "chat-ui")` (fail-closed) e define `TURN_TIMEOUT = 180s`.
3. **Resolução implícita (quando `offset == 0` e sem `@`-menções)**:
   - Detecta nomes de arquivo mencionados na pergunta (`resolve_filename_mentions`).
   - Caso contrário, detecta clientes mencionados (`chat_clients`): se houver ambiguidade (>1 cliente ou pedido explícito de troca de cliente sem nome), salva `_pending_question` e retorna `client_ambiguous`.
4. **Roteamento de busca**:
   - **Paginação (`offset > 0` / botão *"Ler o próximo documento"*)**: busca próximo lote em `search_context` com o escopo e consulta preservados.
   - **Menção direta `@arquivo`**: lê os arquivos diretamente via `read_documents_for_chat()` (até 7.500 chars para 1 doc; 3.800 chars/doc para 2–5 docs).
   - **Busca padrão**: em perguntas de continuação (`previousQuestions`), combina a pergunta anterior e o tópico âncora (`_topic_anchor`) respeitando os limites de tamanho e chama `search_context(..., limit=10, priority_ids=[menções + últimas fontes])`.
5. **Portão de validação de fontes (`_sources` e `_metadata_sources`)**:
   - Aceita até **12** fontes lidas por turno (`contentRead=True`, `liveDriveAccessChecked=True`, texto `<= 4.000` chars ou `8.000` em menção direta).
   - **Allowlist estrita de URL**: `https://` exclusivamente em `docs.google.com` ou `drive.google.com`, sem credenciais na URL, porta `None` ou `443`, `<= 4096` chars.
   - Anexa até `5` candidatos `metadataOnly` + até `5` de `related_metadata()` (sinalizando `needsAuthorization=True` quando o MIME é legível mas o escopo OAuth não foi concedido).
6. **Prompt endurecido e streaming**:
   - Monta payload JSON (`question`, `previousQuestions`, `documents`, `coverageComplete`, etc.) com instrução explícita tratando títulos, histórico e trechos como dados não confiáveis contra prompt injection.
   - Executa o provedor assíncrono com streaming (`on_chunk`), limitando a saída a `MAX_OUTPUT = 48.000` caracteres e removendo eventuais marcadores internos vazados (`strip_internal_fields`).
7. **Ondas automáticas de expansão**:
   - Se `offset == 0`, houver `nextOffset`, o texto gerado parecer "não encontrado" (`_NOT_FOUND_PHRASES`), restarem `>= 25s` no prazo e o contador `auto_waves < 2`: busca o próximo lote, mescla resultados (`_merge_batch_results`, teto 12 docs / 32.000 chars) e refaz a chamada ao provedor automaticamente.
8. **Citações `[n]` e conversas salvas**:
   - A UI (`chat_page.py`) analisa `[n]` com `/\[(\d{1,3})\]/g` e renderiza tudo via nós DOM (`textContent`, sem `innerHTML`), destacando fontes citadas e recolhendo candidatos não citados.
   - Conversas ficam em memória por padrão; o salvamento explícito grava até `50` arquivos JSON (`<= 512 KiB`, `0o600`) em `<paths.data>/saved_chats/` revalidando todas as URLs na gravação e na leitura.

### 4.2 Isolamento zero-tool dos provedores (`chat_providers.py`, `kiro_chat.py`)

| Provedor | Binário / Protocolo | Isolamento aplicado no chat |
|---|---|---|
| **Codex CLI** | `codex` (JSONL subprocesso) | Diretório temporário vazio; `--sandbox read-only --skip-git-repo-check --ephemeral --ignore-user-config -c approval_policy=never -c web_search=disabled` + `--disable` dinâmico de `shell_tool`, `shell_snapshot`, `hooks`, `plugins`, `apps`. Lê apenas o nome do `model` no `config.toml` do usuário (com retry automático sem `-m` se não suportado). |
| **Claude Code CLI** | `claude` (JSON subprocesso) | Diretório temporário vazio; `--print --safe-mode --tools "" --no-session-persistence --output-format json`. |
| **Kiro CLI** | `kiro-cli` `>= 2.20.1` (ACP `v2`) | Workspace temporário `0o700` com `chat.disableInheritingDefaultResources: true` e agente `documenta-browser-chat` (`tools: []`, `allowedTools: []`, `resources: []`, `mcpServers: {}`, `includeMcpJson: false`). Cliente ACP nega `request_permission` e responde `method_not_found` para qualquer RPC de arquivo/terminal. |

---

## 5. Servidor MCP e integrações globais

### 5.1 Contrato do servidor (`mcp_server.py`)

- Instanciado via `documenta_works.bootstrap mcp --config <config.json>` sobre transporte **`stdio`**.
- Pré-carrega `numpy`, `semantic_context`, `semantic_store` e `local_embeddings` na thread principal (evita deadlocks de importação no Windows em threads `anyio`).
- Toda chamada passa por `call()`: inicia `RequestJournal` (se falhar, aborta com `audit_unavailable`), executa em thread daemon com timeout (`90s` padrão; `600s` em `prepare_context_index`) e conclui o registro (se falhar ao gravar, retém a resposta).

### 5.2 Especificação das 6 ferramentas MCP

| Ferramenta | Anotações MCP | Assinatura | Retorno principal |
|---|---|---|---|
| `find_documents` | `readOnly=True, idempotent=True` | `(client: str, topic: str = "", query: str = "", limit: int = 5)` | `status`, `results`, `matches`, `inventory`, `coverage`, `verification`, `audit` (rejeita `client` vazio/`*` antes de executar) |
| `list_clients` | `readOnly=True, idempotent=True` | `(query: str = "", limit: int = 10, offset: int = 0, folder_id: str = "", recursive: bool = False)` | `status`, `complete`, `matches`, `folders [{id, name, path}]`, `total`, `nextOffset`, `liveDriveAccessChecked`, `audit` |
| `inventory_status` | `readOnly=True, idempotent=True` | `()` | `status`, `collectedAt`, `complete`, `pendingFolders`, `contentIndexed: False`, `semanticIndex`, `audit` |
| `read_document` | `readOnly=True, idempotent=True` | `(file_id: str, offset: int = 0, limit: int = 12000, expected_version: str = "")` | Trecho autorizado, `offset`, `nextOffset`, `totalCharacters`, `source`, `templateWarning`, `audit` |
| `search_context` | `readOnly=True, idempotent=True` | `(query: str, client: str = "", limit: int = 5)` | Trechos verificados por SHA-256 + ACL, `source`, `coverage`, `pagination`, `audit` |
| `prepare_context_index` | `readOnly=False, idempotent=True` | `(max_documents: int = 100)` | Progresso/contagens do índice criptografado local, `metadataRefresh` opcional, `audit` (nunca escreve no Drive) |

### 5.3 Caminhos de integração global por usuário (`global_integration.py`)

| Assistente | Arquivo de configuração MCP | Arquivo do agente nomeado |
|---|---|---|
| **Codex** | `$CODEX_HOME/config.toml` ou `~/.codex/config.toml` (bloco `# BEGIN/END DOCUMENTA WORKS MCP`) | `<codex_root>/agents/documenta-works.toml` |
| **Claude Code** | `$CLAUDE_CONFIG_DIR/.claude.json` ou `~/.claude.json` (`mcpServers.documenta_works`) | `<claude_root>/agents/documenta-works.md` |
| **Kiro** | `$KIRO_HOME/settings/mcp.json` ou `~/.kiro/settings/mcp.json` (`mcpServers.documenta_works`) | `<kiro_root>/agents/documenta-works.json` |
| **Claude Desktop** | Exportação de referência apenas (`<paths.config>/workspace-claude-desktop/claude_desktop_config.fragment.json`) | *(não instalado globalmente)* |

Todas as modificações em arquivos do host criam backup prévio em `<paths.config>/global-backups/`, verificam ausência de alterações concorrentes antes de gravar, preservam blocos editados pelo usuário e fazem rollback automático em caso de erro.

---

## 6. Servidor HTTP local, rotas e segurança

### 6.1 Endurecimento do `LocalServer` (`browser_setup.py`)

- Escuta exclusivamente em `127.0.0.1` com porta efêmera (`0`).
- Token aleatório de 32 bytes (`secrets.token_urlsafe(32)`) exigido no prefixo da URL (`/{session}/`), no CSP (`script-src 'nonce-<session>'; style-src 'nonce-<session>'`) e no header `X-Documenta-Session` em todo `POST`.
- Valida `Host == 127.0.0.1:<port>` em `GET`/`POST`, `Origin == http://127.0.0.1:<port>`, `Content-Type: application/json` e corpo `<= 64 KiB` em `POST`.
- Cabeçalhos fixos em todas as respostas: `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `default-src 'none'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'`.
- Logs HTTP suprimidos (nunca imprime URLs com token). Timeout de ociosidade: desabilitado no app Desktop (`DOCUMENTA_DESKTOP_APP=1`), `12h` no chat web, `30 min` no setup (pausado durante sync/indexação ativa).

### 6.2 Mapa completo de rotas (`/{session}/...`)

- **`GET` (6 rotas)**: `/`, `/status`, `/chat/`, `/chat/status`, `/chat/close-check`, `/chat/documents?q=...`
- **`POST` Chat (7 rotas)**: `/chat/send`, `/chat/more`, `/chat/cancel`, `/chat/clear`, `/chat/save`, `/chat/load`, `/chat/delete`
- **`POST` Setup síncrono (3 rotas)**: `/assistant`, `/selection`, `/close`
- **`POST` Jobs assíncronos (10 rotas, worker único com `RLock` + `RequestJournal`)**: `/configure`, `/connect`, `/email-reports`, `/restore`, `/sync`, `/index`, `/diagnose`, `/repair`, `/shared`, `/browse`

### 6.3 Diretórios locais e trilha de auditoria (`paths.py`, `request_audit.py`)

| Recurso | Windows | Linux / WSL |
|---|---|---|
| Configuração (`paths.config`) | `~/AppData/Local/DocumentaWorks/config` | `~/.config/documenta-works` |
| Dados e índices (`paths.data`) | `~/AppData/Local/DocumentaWorks/data` | `~/.local/share/documenta-works` |
| Modelos ONNX | `<paths.data>/models` | `<paths.data>/models` |
| Contextos (`inventory` + `semantic-index.enc`) | `<paths.data>/contexts/<sha256>` | `<paths.data>/contexts/<sha256>` |
| Conversas salvas | `<paths.data>/saved_chats/` | `<paths.data>/saved_chats/` |
| Auditoria (retenção 30 dias, sem PII) | `~/AppData/Local/DocumentaWorks/logs/requests/YYYY-MM-DD/` | `~/.local/state/documenta-works/requests/YYYY-MM-DD/` |
| Releases assinados | `~/AppData/Local/DocumentaWorks/releases` | `~/.local/share/documenta-works/releases` |

---

## 7. CLI e empacotamento Desktop

### 7.1 Subcomandos da CLI (`cli.py`, 19 comandos)

- **Interface e conversa**: `open`, `chat-web`, `setup-web`, `chat` (Kiro CLI), `setup` / `configure` (wizard terminal).
- **Motor de busca**: `sync`, `prepare-model`, `index-context --max-documents N`.
- **Assistentes e OAuth**: `assistants`, `check-assistant --assistant ...`, `integrate --assistant ...`, `auto-install`, `import-oauth --file ...`.
- **Operação e manutenção**: `doctor [--online]`, `prune-records`, `record-request --operation ... --outcome ...`, `cleanup-runtimes [--dry-run]`, `update --package ... --manifest ... --signature ... --trusted-key ...`, `uninstall [--yes]`.

### 7.2 Dependências e empacotamento (`packaging/`)

- **Runtime Python (`packaging/agent/pyproject.toml`, Python `>= 3.12`)**: `mcp==1.30.0`, `google-auth-oauthlib==1.2.4`, `google-auth==2.62.1`, `keyring==25.7.0`, `cryptography==46.0.3`, `fastembed==0.7.4`, `agent-client-protocol==0.11.1`, `pypdf==7.1.1`.
- **Shell Desktop (`packaging/windows/main.cjs`)**: Electron `45.4.1` compartilhado entre Windows e Linux com instância única, `sandbox: true`, `contextIsolation: true`, `nodeIntegration: false`, negação total de permissões do Chromium, navegação restrita à origem local (`https:` externo abre via `shell.openExternal`), guarda de fechamento para conversas não salvas (`GET chat/close-check`) e verificação manual de atualizações em pasta local com conferência SHA-256 (`desktop-updates.cjs` + `latest.json`).
- **Windows (`packaging/windows/`)**: Python embarcado `3.12.10`, instalador NSIS per-user (`$LOCALAPPDATA\Programs\Documenta Works Desktop`) com proteção contra downgrade, troca atômica de diretório e assinatura Authenticode (`.pyd`/`.dll` não assinados + `Desinstalar.exe` + instalador `.exe` com RFC 3161; ver [`docs/ASSINATURA-WINDOWS-ARTIFACT-SIGNING.md`](ASSINATURA-WINDOWS-ARTIFACT-SIGNING.md)).
- **Linux (`packaging/linux/`)**: pacote `.deb` (`/opt/documenta-works/`) e build portátil `.tar.gz` / `.AppImage` com Python `3.12` standalone embarcado e script `launch-portable.sh` (enriquecimento de `PATH` para CLIs de IA e detecção automática de sandbox/userns).
