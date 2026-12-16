# Documenta Works (`0.7.5`)

Aplicação local de busca documental e resposta com fontes verificáveis sobre o **Google Drive**, usando a própria conta Google do usuário, índice semântico local criptografado e validação ao vivo de permissões a cada consulta.

> **Documentação técnica detalhada:**
> - [Arquitetura e detalhes da aplicação (`docs/PROJETO-DOCUMENTA-WORKS.md`)](docs/PROJETO-DOCUMENTA-WORKS.md)
> - [Motor de busca em detalhe (`docs/MOTOR-DE-BUSCA.md`)](docs/MOTOR-DE-BUSCA.md)
> - [Interface local e diretrizes de UI (`DESIGN.md`)](DESIGN.md)
> - [Assinatura Authenticode do instalador Windows (`docs/ASSINATURA-WINDOWS-ARTIFACT-SIGNING.md`)](docs/ASSINATURA-WINDOWS-ARTIFACT-SIGNING.md)

---

## O que a aplicação faz

O **Documenta Works `0.7.5`** (`src/documenta_works/`) executa 100% na máquina do usuário (Windows x64 e Linux/WSL x86_64) e conecta a conta Google do usuário (somente leitura) a um motor de busca híbrido local, expondo esse motor por dois canais:

1. **Interface web / Desktop local (`Electron` + servidor HTTP em `127.0.0.1`)**:
   - **Configuração e Visão Geral (`setup_page.py`)**: importa o JSON OAuth Desktop da empresa, autentica a conta Google via PKCE, seleciona o escopo de pastas no Drive (todas as pastas, compartilhados ou seleção explícita de até 100 pastas/links), executa sincronização incremental de metadados e prepara o índice semântico local.
   - **Chat documental (`chat_page.py` + `chat_controller.py`)**: responde perguntas em linguagem natural sobre os documentos autorizados usando o assistente configurado (**Codex CLI**, **Claude Code CLI** ou **Kiro CLI via ACP**) em modo efêmero e **zero-tool**, exibindo citações `[n]`, links validados para `docs.google.com`/`drive.google.com`, suporte a menções `@arquivo`/`@pasta`, continuação paginada (*"Ler o próximo documento"*) e histórico de conversas salvas localmente.
2. **Servidor MCP local (`mcp_server.py`, transporte `stdio`)**:
   - Registra automaticamente o servidor `documenta_works` e agentes nomeados nos clientes de IA instalados no perfil do usuário (**Codex**, **Claude Code** e **Kiro**), expondo 6 ferramentas auditadas e fail-closed.

### Garantias estruturais do código

- **100% somente leitura no Google Drive**: `DriveClient` (`drive.py`) e `document_content.py` executam apenas requisições HTTP `GET` e solicitam exclusivamente escopos `.readonly` (`drive.metadata.readonly`, `documents.readonly`, `spreadsheets.readonly`, `presentations.readonly`, `drive.readonly`). *(O escopo opcional `gmail.send` só é solicitado em fluxo separado de opt-in para envio de códigos de erro técnicos em `error_reports.py`.)*
- **Zero texto de documento gravado em disco**: o catálogo local (`inventory_latest.json`) armazena apenas metadados; o índice semântico (`semantic-index.enc`) guarda apenas `(offset, length, sha256, vetor 384d)` criptografado com **AES-256-GCM**. Todo trecho exibido ou enviado à IA é lido ao vivo do Google Drive no momento da consulta e conferido por hash SHA-256.
- **Validação ao vivo de acesso (ACL) e escopo**: toda busca de metadados, busca semântica e leitura de documento confirma identidade da conta (`about.user.permissionId`), existência/não-lixeira da raiz e cadeia completa de pastas ancestrais no Drive em tempo real (com dupla checagem antes e depois da leitura de conteúdo).
- **Falha fechada (fail-closed)**: sem cofre nativo do SO, sem trilha de auditoria gravável, sem modelo local verificado por SHA-256 ou sem confirmação ao vivo de acesso no Drive, a consulta é bloqueada e nenhum dado em cache vaza.

---

## O que a aplicação busca

### Escopo de pastas suportado (`folder_scope.py`, `drive.py`)

- **Pasta única** (por ID ou URL do Drive, incluindo pastas compartilhadas com `?resourcekey=`).
- **Seleção explícita de 1 a 100 pastas** (`SelectedFolders`, ID determinístico `selection-<sha256>`), combinando Meu Drive, Compartilhados comigo e Shared Drives (`supportsAllDrives=true`, `includeItemsFromAllDrives=true`).
- **Raízes virtuais** (`all_shared` / `all_drive`), validadas por listagem ao vivo de fronteiras.
- **Atalhos do Drive** (`application/vnd.google-apps.shortcut`) são contabilizados na coleta, mas **nunca** seguidos nem lidos.

### Formatos suportados para leitura e busca semântica (`document_content.py`)

A aplicação extrai texto e indexa semanticamente **11 MIME types**:

| Grupo | Formatos (`MIME type`) | Origem da leitura | Limite de payload / extração |
|---|---|---|---|
| **Google Workspace** | Google Docs (`document`), Sheets (`spreadsheet`), Slides (`presentation`) | APIs nativas Docs v1, Sheets v4 e Slides v1 (sem `files/export`) | 2 MiB (Docs) · 16 MiB (Sheets/Slides) · 120.000 chars extraídos |
| **Office OpenXML** | `.docx`, `.xlsx`, `.pptx` | Drive v3 `alt=media` + `zipfile`/`xml.etree` stdlib com proteção contra zip-bomb e XXE | 16 MiB ZIP · 32 MiB descomprimido · 120.000 chars |
| **PDF** | `application/pdf` | Parser puro stdlib (`ToUnicode` CMap + `FlateDecode`) → fallback `pypdf` → OCR local (`Windows.Media.Ocr` no Windows / `tesseract` no Linux, até 4 imagens/PDF) | 16 MiB · até 500 páginas no fallback `pypdf` · 120.000 chars |
| **Texto estruturado** | `.md`, `.txt`, `.json`, `.csv` | Drive v3 `alt=media` (UTF-8 / Latin-1); `.csv` > 16 MiB usa leitura em streaming paginada | 16 MiB (ou até **128 MiB** para `.csv` em streaming) |

### O que é descartado ou não entra na leitura de conteúdo

- **Ruído filtrado no catálogo (`catalog.is_noise_file`)**: vídeos e áudios (`video/*`, `audio/*`, 17 extensões multimídia), temporários Office (`~$*`), metadados de sistema/export (`desktop.ini`, `thumbs.db`, `.ds_store`, `*.Zone.Identifier`, `metadata.json`, `manifest.json`, `*.metadata.json`, `*.supplemental-metadata.json`, dotfiles `.json`).
- **Não lidos como conteúdo** (aparecem apenas como referência de metadados quando relevantes): HTML (`text/html`), XML, imagens avulsas (`image/*`), `.drawio` e formatos Office legados (`.doc`, `.xls`, `.ppt`).

---

## Como o motor de busca funciona (visão resumida)

Detalhes matemáticos, constantes, pesos, limiares e diagramas completos estão em **[`docs/MOTOR-DE-BUSCA.md`](docs/MOTOR-DE-BUSCA.md)**.

```text
Google Drive (APIs v3/Docs/Sheets/Slides - GET readonly)
   │
   ├─► 1. Sync Incremental (incremental_sync.py / sync.py)
   │       • Drive Changes API por corpus (user + cada Shared Drive)
   │       • Checkpoint transacional (incremental-baseline.json / sync-progress.sqlite3)
   │       • Gera catálogo de metadados: inventory_latest.json (até 40.000 arquivos / 10.000 pastas)
   │
   ├─► 2. Indexação Semântica Local (semantic_context.py + local_embeddings.py + semantic_store.py)
   │       • Lê cada documento ao vivo, extrai texto em memória (document_content.py + local_ocr.py)
   │       • Divide em chunks de até 112 tokens / 900 chars com sobreposição de 16 tokens
   │       • Gera embeddings 384d (paraphrase-multilingual-MiniLM-L12-v2 ONNX-Q via FastEmbed 0.7.4)
   │       • Persiste APENAS (offset, length, sha256, vetor L2) em semantic-index.enc (AES-256-GCM)
   │
   └─► 3. Consulta (Chat Web ou MCP)
           ├── Busca de Metadados (search.py + catalog.py)
           │     • Normalização NFKD + stopwords pt-BR + sinônimos (TOPICS) + prefixo >= 3 chars
           │     • Revalidação ao vivo paralela (até 100 candidatos, 8 workers, 15s)
           │
           └── Busca Híbrida Semântica + Lexical (semantic_context.py)
                 • Escopo: folder_ids explícitos > cliente explícito > inferência de pasta (com fallback global <= 15s)
                 • Similaridade de cosseno (vectors @ qvec) + bônus lexical de título/caminho (até +0,60 / tiers 0,75)
                 • Limiares: 0,15 (escopado/prioritário) | 0,25 (global) | 0,22 (trechos secundários)
                 • Diversificação por cliente (máx. 3 docs/cliente no topo) + detecção de recência
                 • Releitura ao vivo paralela (5 workers) + conferência de sha256 do chunk + dupla checagem de ACL
```

---

## Estrutura do código (`src/documenta_works/` e `packaging/`)

O pacote distribuído (`packaging/agent/pyproject.toml`, Python `>= 3.12`) empacota exclusivamente `src/documenta_works/` (49 módulos):

| Camada | Módulos principais | Responsabilidade |
|---|---|---|
| **Catálogo e busca** | `catalog.py`, `search.py`, `semantic_context.py`, `semantic_store.py`, `local_embeddings.py`, `context_search.py` | Índice local de metadados, busca autorizada com revalidação ao vivo, embeddings ONNX locais, armazenamento vetorial AES-256-GCM, busca híbrida e busca `fullText` auxiliar |
| **Extração e Drive** | `document_content.py`, `local_ocr.py`, `read_recovery.py`, `drive.py`, `folder_scope.py`, `folder_selection.py`, `folder_names.py` | Cliente HTTP `GET`-only Drive/Docs/Sheets/Slides, 11 extratores, OCR local, recuperação de ancestrais/PDF, seleção multi-pasta e resolução de nomes |
| **Sincronização e budgets** | `sync.py`, `incremental_sync.py`, `sync_checkpoint.py`, `operation_budget.py` | Coleta completa e incremental via Drive Changes API, checkpoints SQLite/JSON com advisory lock e `ContextVar` de deadlines |
| **Chat e provedores IA** | `chat_controller.py`, `chat_providers.py`, `kiro_chat.py`, `kiro_version.py`, `chat_page.py` | Orquestração do chat, `@`-menções, paginação, ondas automáticas de expansão, isolamento zero-tool para Codex/Claude Code/Kiro ACP e UI autocontida |
| **MCP e integrações** | `mcp_server.py`, `assistants.py`, `global_integration.py`, `profiles.py`, `codex_detection.py`, `wsl_probe.py` | Servidor `FastMCP` (`stdio`, 6 ferramentas), registro global por usuário, detecção Windows/Linux/WSL e preservação de configurações existentes |
| **HTTP local e setup** | `browser_setup.py`, `setup_page.py`, `browser_launcher.py`, `setup_context.py`, `wizard.py` | Servidor `127.0.0.1` com token de sessão + CSP nonce, 26 rotas `GET`/`POST`, jobs assíncronos de sync/indexação/diagnóstico e wizard CLI |
| **Segurança, config e ops** | `oauth.py`, `desktop_oauth.py`, `oauth_provision.py`, `vault.py`, `config.py`, `paths.py`, `request_audit.py`, `error_reports.py` | OAuth2 Desktop PKCE, cofre nativo do SO (chunked `dwv3` para limite do Windows), trilha de auditoria JSON com retenção de 30 dias, relatórios opcionais |
| **Ciclo de vida e CLI** | `cli.py`, `bootstrap.py`, `release.py`, `doctor.py`, `preflight.py`, `runtime_cleanup.py`, `shortcuts.py`, `uninstall.py` | 19 subcomandos CLI, despacho autenticado por Ed25519, diagnósticos, limpeza de runtimes antigos e atalhos com ownership por SHA-256 |
| **Empacotamento Desktop** | `packaging/windows/*`, `packaging/linux/*`, `packaging/agent/*` | Shell Electron 45.4.1 endurecido, Python 3.12 embarcado, instalador NSIS per-user com assinatura Authenticode, `.deb`, `.tar.gz`/`.AppImage` portáteis e verificador de atualizações local |

---

## Ferramentas MCP expostas (`mcp_server.py`)

O servidor `FastMCP("Documenta Works")` roda sobre `stdio`, pré-carrega módulos nativos (`numpy` / embeddings) na thread principal e exige registro fail-closed em `RequestJournal` em toda chamada:

| Ferramenta | Parâmetros principais | Timeout | Função no motor |
|---|---|---|---|
| `find_documents` | `client`, `topic=""`, `query=""`, `limit=5` | 90s | Busca lexical em metadados + validação ao vivo de até 100 candidatos no Drive (não lê conteúdo) |
| `list_clients` | `query=""`, `limit=10`, `offset=0`, `folder_id=""`, `recursive=False` | 90s | Lista ou pesquisa pastas autorizadas (árvore local + verificação ao vivo ou BFS ao vivo) |
| `inventory_status` | *(nenhum)* | 90s | Estado agregado do inventário e do índice semântico (sem expor caminhos, IDs ou nomes) |
| `read_document` | `file_id`, `offset=0`, `limit=12000`, `expected_version=""` | 90s | Lê trecho autorizado de 1 dos 11 formatos suportados com paginação e dupla checagem de ACL/versão |
| `search_context` | `query`, `client=""`, `limit=5` | 90s | Busca semântica/híbrida local + releitura ao vivo verificada por SHA-256 e ACL |
| `prepare_context_index` | `max_documents=100` | 600s | Atualiza incrementalmente o índice vetorial criptografado (com 1 retry automático de metadados obsoletos) |

---

## Execução local, CLI e testes

### Requisitos de desenvolvimento

- Python `>= 3.12` (`packaging/agent/pyproject.toml`, dependências fixadas em `packaging/agent/requirements.lock`)
- Cofre nativo do sistema operacional ativo (`WinVaultKeyring` no Windows, `SecretService`/`gnome-keyring` no Linux/WSL)

### Principais comandos da CLI (`documenta-works`)

```bash
# Abrir interface local (visão geral / chat)
python3 -m documenta_works.cli open
python3 -m documenta_works.cli setup-web

# Sincronização e preparação do motor de busca
python3 -m documenta_works.cli sync
python3 -m documenta_works.cli prepare-model
python3 -m documenta_works.cli index-context --max-documents 100

# Diagnóstico e servidor MCP
python3 -m documenta_works.cli doctor
python3 -m documenta_works.cli doctor --online
python3 -m documenta_works.bootstrap mcp --config <caminho-do-config.json>
```

### Validação e testes automatizados

```bash
# Suíte completa (usando o ambiente com dependências do agente)
.venv-agent/bin/pytest -q

# Testes focados no motor de busca, extração, sync e chat
.venv-agent/bin/pytest \
  tests/test_semantic_store.py \
  tests/test_local_embeddings.py \
  tests/test_semantic_context.py \
  tests/test_semantic_incremental.py \
  tests/test_document_content.py \
  tests/test_incremental_sync.py \
  tests/test_chat_controller.py

# Lint
.venv-agent/bin/ruff check src/documenta_works tests
```
