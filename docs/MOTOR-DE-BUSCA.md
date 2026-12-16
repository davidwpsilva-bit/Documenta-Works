# Motor de Busca — Documenta Works (`0.7.5`)

Referência técnica completa do motor de busca, sincronização, extração de conteúdo, embeddings locais e revalidação de permissões implementado em `src/documenta_works/`.

---

## 1. Visão geral do pipeline

O motor combina **quatro camadas locais** com **validação ao vivo na API do Google Drive**:

```text
┌───────────────────────────────────────────────────────────────────────────┐
│  1. SINCRONIZAÇÃO DE METADADOS (incremental_sync.py / sync.py / drive.py) │
│     Google Drive API v3 (GET readonly) → inventory_latest.json            │
└───────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  2. INDEXAÇÃO SEMÂNTICA LOCAL (semantic_context.py + document_content.py) │
│     Leitura ao vivo em memória → chunking 112 tokens / 16 overlap         │
│     → FastEmbed 0.7.4 (ONNX-Q 384d) → semantic-index.enc (AES-256-GCM)    │
│     * Nenhum texto de documento é gravado em disco                        │
└───────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  3. RECUPERAÇÃO E RANQUEAMENTO HÍBRIDO                                    │
│     • Metadados: catalog.py + search.py (lexical + sinônimos + ACL vivo)  │
│     • Conteúdo:  semantic_context.py (cosseno + bônus lexical + escopo)   │
│     • Auxiliar:  context_search.py (Drive fullText, uso interno)          │
└───────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  4. RELEITURA AO VIVO, DIGEST SHA-256 E DUPLA CHECAGEM DE ACL             │
│     read_authorized() antes/depois + conferência sha256(chunk)            │
│     → trechos estruturados + citações [n] + cobertura explícita           │
└───────────────────────────────────────────────────────────────────────────┘
```

### Invariantes fundamentais

1. **Isolamento por contexto**: cada par `(account_id, root_id)` usa seu próprio diretório `<paths.data>/contexts/<sha256(json([account_id, root_id]))>`.
2. **Zero texto persistido**: `inventory_latest.json` guarda apenas metadados de arquivo/pasta; `semantic-index.enc` guarda apenas `offset`, `length`, `sha256(chunk_text)`, `vector` (384 floats L2-normalizados) e `version` do Drive.
3. **Sem fallback silencioso**: `AuthorizedSearch.search_context()` exige o índice semântico (`SemanticContext`); se não estiver pronto, retorna `semantic_index_not_ready` e **nunca** cai silenciosamente para busca lexical.
4. **Falha fechada de permissões**: nenhuma resposta de documento é emitida sem verificação ao vivo da identidade da conta (`about.user.permissionId`), validade da raiz e cadeia completa de pastas ancestrais no Drive.

---

## 2. O que o motor coleta, busca e descarta

### 2.1 Escopo de pastas (`folder_scope.py`, `folder_selection.py`, `folder_names.py`, `drive.py`)

O motor opera sobre três tipos de raiz:

- **Pasta única**: ID de pasta (`[A-Za-z0-9_-]{1,200}`) ou URL `https://drive.google.com/folders/<id>[?resourcekey=<key>]`.
- **Seleção explícita multi-pasta (`SelectedFolders`)**: 1 a 100 pastas reais (`parse_selection`), com identificador determinístico `selection-<sha256(json(sorted(roots)))>`. Rejeita `all_shared`, `all_drive`, `"root"` e IDs `selection-*`. O proxy `SelectedFolders` reescreve o `parents` de cada pasta selecionada para `[selection_id]` e exige que **todas** as pastas selecionadas continuem acessíveis e fora da lixeira ao consultar a raiz agregada (falha fechada).
- **Raízes virtuais (`VIRTUAL_ROOTS`)**: `all_shared` (`sharedWithMe = true`) e `all_drive` (`"root"` + `all_shared` deduplicado). Em checagens `strict=True`, `AuthorizedSearch._authorized()` lista ao vivo as fronteiras da raiz virtual (`<= 10.000` itens, `<= 15s`).

Detalhes de suporte ao Drive:
- Todas as consultas usam `supportsAllDrives=true` e listagens/changes usam `includeItemsFromAllDrives=true`.
- `resourceKey` de pastas compartilhadas por link nunca é gravado em texto puro no catálogo: `DriveClient` remove o campo dos itens retornados, mantém em memória e envia via header `X-Goog-Drive-Resource-Keys`; seleções salvas guardam a chave no `SecureVault` (`folder-selection-resource-<context_key>`).
- **Atalhos (`application/vnd.google-apps.shortcut`)**: contabilizados na sincronização, mas **nunca** seguidos, lidos ou incluídos em fronteiras.
- **Resolução de nomes placeholder (`folder_names.py`)**: entradas `"Pasta por link · ..."` / `"Pasta por ID · ..."` são resolvidas via `api.get(fid)` (somente metadados, `NameCache` com supressão de retry de 300s em falhas).

### 2.2 Formatos elegíveis para leitura e indexação (`document_content.py`)

Existem exatamente **11 MIME types** em `ALL_READABLE_MIMES`, divididos por escopo OAuth necessário:

| Conjunto | MIME type | Label | Escopo OAuth exigido |
|---|---|---|---|
| `READABLE_MIMES` | `application/vnd.google-apps.document` | Google Docs | `documents.readonly` |
| `READABLE_MIMES` | `application/vnd.google-apps.spreadsheet` | Google Sheets | `spreadsheets.readonly` |
| `READABLE_MIMES` | `application/vnd.google-apps.presentation` | Google Slides | `presentations.readonly` |
| `BINARY_READABLE_MIMES` | `application/pdf` | PDF | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | Word (`.docx`) | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | Excel (`.xlsx`) | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | PowerPoint (`.pptx`) | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `text/markdown` | Markdown | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `text/plain` | Texto | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `text/csv` | CSV | `drive.readonly` |
| `BINARY_READABLE_MIMES` | `application/json` | JSON | `drive.readonly` |

Formatos fora desse conjunto (ex.: `text/html`, XML, imagens `image/*`, `.drawio`, `.doc`, `.xls`, `.ppt`) retornam `unsupported_type` em leitura de conteúdo, mas continuam visíveis na busca de metadados e no bloco `metadataOnly` do chat.

### 2.3 Filtro de ruído (`catalog.is_noise_file`)

Descartados durante a sincronização e o carregamento do catálogo:
- MIME iniciando com `video/` ou `audio/`.
- 17 extensões de mídia (`NOISE_EXTENSIONS`): `.mp4`, `.mov`, `.avi`, `.mkv`, `.wmv`, `.webm`, `.m4v`, `.mpg`, `.mpeg`, `.mp3`, `.wav`, `.m4a`, `.aac`, `.flac`, `.ogg`, `.wma`.
- Arquivos temporários do Office (`~$*`) e identificadores Windows (`*zone.identifier`).
- Nomes de sistema/export (`NOISE_NAMES`): `desktop.ini`, `thumbs.db`, `ehthumbs.db`, `.ds_store`, `metadata.json`, `manifest.json`.
- Sufixos `.supplemental-metadata.json`, `.metadata.json` e dotfiles terminados em `.json`.

---

## 3. Sincronização de metadados e checkpoints

Implementada em `sync.py`, `incremental_sync.py` e `sync_checkpoint.py`, protegida por lock exclusivo de sistema operacional (`checkpoint_lock` em `<context_dir>/.sync.lock`, `fcntl.flock` no POSIX / `msvcrt.locking` no Windows, marcador `documenta-sync-advisory-v1\n`, sem remover inode para evitar race conditions).

### 3.1 Seleção de modo (`sync.sync_inventory`)

- Se o adaptador suporta Changes API (`start_page_token` + `changes`) **e** `root_id not in VIRTUAL_ROOTS`: executa **`incremental_sync.incremental_inventory()`**.
- Caso contrário (raízes virtuais `all_shared`/`all_drive` ou adaptador sem Changes): executa a varredura completa retomável (`sync._sync_inventory`) com checkpoint SQLite (`sync-progress.sqlite3`).

### 3.2 Sincronização incremental via Drive Changes API (`incremental_sync.py`)

Cada raiz selecionada é mapeada ao seu corpus (`item["driveId"] or "user"`). Cada Shared Drive mantém seu próprio `pageToken` independente do corpus `"user"`.

1. **Modo `baseline`** (primeira coleta, ausência de cursor `driveChanges` versão 1 com mesmas raízes/corpora, ou `reset_baseline=True`):
   - Obtém `startPageToken` de cada corpus **antes** de abrir a primeira pasta e grava imediatamente em `incremental-baseline.json`.
   - Percorre as pastas em BFS (`Inventory.scan`), salvando `incremental-baseline.json` atomicamente após cada pasta (permite retomar de onde parou). Pastas não-raiz que desaparecem (`not_found`, `access_denied`, lixeira, fora de escopo) são podadas com `inv.prune(fid)`; raízes selecionadas falham fechado.
   - Ao terminar o `scan()`, consome imediatamente `inv.consume()` a partir dos tokens capturados antes da varredura, incorporando mutações ocorridas durante a coleta.
2. **Modo `incremental`** (coletas subsequentes):
   - Carrega `driveChanges.nodes` e `driveChanges.tokens` diretamente de `inventory_latest.json` sem revarrer pastas.
   - Pagina `api.changes(token, drive_id=...)` com `includeRemoved=true` e `includeCorpusRemovals=true`, descartando eventos `changeType == "drive"` e deduplicando por `fileId`.
   - Para cada `fileId` alterado:
     - Se for uma raiz selecionada: revalida `api.get(fid)` (renomeação atualiza o nó sem exigir nova varredura completa; remoção/lixeira levanta `root_unavailable`).
     - Caso contrário: poda `fid` e descendentes em memória (`inv.prune(fid)`, parando antes de qualquer sub-raiz também selecionada), consulta `api.get(fid)` ao vivo e executa `inv.chain(item)` (até 65 saltos, detectando ciclos `ancestry_cycle` e ambiguidade de múltiplos pais `ambiguous_ancestry`). Se continuar no escopo e for pasta, executa `inv.scan([fid])` para indexar a subárvore recém-criada ou movida.
3. **Promoção atômica**:
   - Revalida `api.identity()`, limpa o cache de nós vivos e relê cada raiz confirmando `FOLDER`, não-lixeira e mesmo `driveId`.
   - Grava atomicamente `candidate.json`, depois `inventory_latest.json` (com bloco `driveChanges = {version: 1, tokens, roots, corpora, nodes}`), e remove `incremental-baseline.json`. Em qualquer erro, o `inventory_latest.json` anterior permanece intacto.

Limites da sincronização incremental: `max_folders=10.000`, `max_files=40.000`, `max_changes=50.000`, `max_pages=1.000`, `deadline_seconds=900` (15 min) e teto de ticks `max_changes*65 + max_files + max_folders*65`.

### 3.3 Sincronização completa com checkpoint SQLite (`sync.py`, `sync_checkpoint.py`)

Usada em raízes virtuais (`all_shared`/`all_drive`):
- Grava progresso em `sync-progress.sqlite3` (`0o600`, `PRAGMA synchronous=FULL`) com 4 tabelas (apenas chaves primárias, sem índices secundários nem FTS):
  - `meta(key TEXT PRIMARY KEY, value TEXT)` — `version`, `account`, `root`, `collection`, `captured`, `complete`
  - `folders(id TEXT PRIMARY KEY, client TEXT, path TEXT, state TEXT)` — estados `queued`, `active`, `failed`, `done`
  - `files(id TEXT PRIMARY KEY, parent TEXT, data TEXT)`
  - `shortcuts(id TEXT PRIMARY KEY)`
- Retomada automática (`auto_resume=True`): quando interrompida apenas por `time_limit` com progresso real, reinicia pastas `active`/`failed` como `queued` até concluir ou atingir `max_folders=10.000` / `max_files=40.000`.
- `catalog.DocumentIndex._checkpoint_folders()` também pode abrir `sync-progress.sqlite3` em modo somente leitura (`?mode=ro`) para recuperar pastas intermediárias ou vazias na árvore local.

---

## 4. Extração de conteúdo e OCR local (`document_content.py`, `local_ocr.py`, `read_recovery.py`)

A extração de conteúdo é **100% efêmera em memória** (sem cache de texto em disco) e só usa requisições HTTP `GET` sem redirecionamento (`NoRedirect`, timeout 20s).

### 4.1 Extratores por formato

- **Google Docs (`extract_text`)**: lê `GET docs.googleapis.com/v1/documents/{id}?includeTabsContent=true&suggestionsViewMode=PREVIEW_WITHOUT_SUGGESTIONS` (com fallback compacto de `fields` em `document_too_large`). Percorre abas recursivamente (profundidade máx. 32), visita apenas chaves de conteúdo da lista branca (`content`, `paragraph`, `elements`, `table`, `tableRows`, `tableCells`, `tableOfContents`, `body`, `headers`, `footers`, `footnotes`), ignorando sugestões, estilos e metadados. Limites: profundidade `64`, `400.000` nós (`document_too_complex`). Injeta cabeçalhos `\n[Aba: <título>]\n` marcados com `eligible=False`.
- **Google Sheets (`extract_spreadsheet_text`)**: lê `GET sheets.googleapis.com/v4/spreadsheets/{id}?includeGridData=true` (fallback `ranges=A1:Z500` em `document_too_large`). Emite `\n[Planilha: <título>]\n` — sinalizando `(aba possivelmente desatualizada)` quando o título normalizado casa com `old|antigo|backup|copia|copy`. Preserva colunas esparsas via `startColumn` (teto `MAX_SHEET_COLUMNS = 16.384`), une células com `" | "` e remove células vazias à direita e linhas vazias.
- **Google Slides (`extract_presentation_text`)**: lê `GET slides.googleapis.com/v1/presentations/{id}` (formas, tabelas, grupos aninhados até profundidade `16` e `notesPage`). Emite `\n[Slide N]\n` (`eligible=False`).
- **DOCX / XLSX / PPTX**: baixa binário via Drive `alt=media` (`<= 16 MiB`) e usa exclusivamente `zipfile` + `xml.etree.ElementTree`:
  - Proteção ZIP (`_open_bounded_zip`): teto descomprimido `32 MiB`, máx. `512` entradas (ou `4096` totais / `512` selecionadas no PPTX), `8 MiB` por XML, sem nomes duplicados.
  - Proteção XXE (`_safe_parse_xml`): rejeita `<!DOCTYPE` ou `<!ENTITY` nos primeiros 4096 bytes.
  - **DOCX**: extrai `word/document.xml` e `word/(header|footer)*.xml`.
  - **XLSX**: resolve `sharedStrings.xml`, `styles.xml` (`numFmtId`/`formatCode` para percentuais, datas 1900/1904, horas, durações e números até 4 casas), `workbook.xml` e `worksheets/sheetN.xml` com indexação esparsa A1.
  - **PPTX**: percorre `ppt/slides/slideN.xml` em ordem numérica, emitindo `\n[Slide N]\n`.
- **PDF (`extract_pdf_text` → `read_recovery.recover_pdf_text` → `local_ocr.recognize_pdf_image`)**:
  1. **Camada 1 (stdlib puro)**: valida assinatura `%PDF-` nos primeiros 1024 bytes (`<= 16 MiB`), constrói tabelas `ToUnicode` CMap (`bfchar`/`bfrange`, até 400 referências de fonte), descomprime `FlateDecode` (teto `2 MiB`/stream), ignora `/Subtype /Image` e reconstrói linhas a partir de operadores `BT..ET` (`Tj`, `TJ`, `Tm`, `Td`, `TD`, `Tf`, `TL`, limiar de kerning `-200`, tolerância de linha `0.3`).
  2. **Camada 2 (fallback `pypdf`)**: se a Camada 1 retornar texto vazio, `recover_pdf_text()` abre o buffer com `pypdf.PdfReader(strict=False)` (rejeita PDFs criptografados e `> 500` páginas).
  3. **Camada 3 (OCR local em imagens embutidas)**: nas páginas onde `page.extract_text()` for vazio, extrai imagens XObject (`page.images`) e chama `local_ocr.recognize_pdf_image()` até o limite de **4 tentativas de OCR por PDF**:
     - Ignora imagens `< 50px` em qualquer dimensão ou `> 12 MP`; redimensiona em memória para no máximo `2400×2400` e converte para PNG em `BytesIO` (sem arquivo temporário).
     - **Windows**: `Windows.Media.Ocr.OcrEngine.TryCreateFromUserProfileLanguages()` via PowerShell isolado (`-NoProfile -NonInteractive -EncodedCommand`).
     - **Linux / macOS**: `tesseract stdin stdout` se presente no `PATH` (retorna `""` se ausente).
     - Timeout de **12 segundos** por imagem.
- **Texto puro / Markdown / JSON / CSV**:
  - Arquivos `<= 16 MiB`: rejeita byte nulo `\x00` nos primeiros 4096 bytes, decodifica UTF-8 com fallback Latin-1.
  - **CSV > 16 MiB (`fetch_csv_page`)**: até **`128 MiB`**, faz streaming em blocos de `64 KiB` com decodificador incremental `utf-8-sig` + `surrogateescape` e para assim que `position > offset + limit`.

### 4.2 Normalização, `content_spans`, detecção de templates e paginação

- **`normalize_extracted_text`**: converte `\x0b` em `\n`, remove caracteres de controle `[\x00-\x08\x0c\x0e-\x1f]+`, colapsa 3+ quebras de linha em 2 e remapeia os intervalos `content_spans` (intervalos elegíveis para busca/chunking, excluindo cabeçalhos sintéticos `[Aba: ...]`, `[Planilha: ...]`, `[Slide N]`).
- **Detecção de documento-modelo (`detect_template_signals`)**: identifica 6 sinais (`sequencia_de_x`, `zeros_000000000000`, `marcador_#placeholder`, `nome_fantasia_razao_social`, `lorem_ipsum`, `muitas_linhas_vazias` ≥ 15 linhas e ≥ 40%). Com ≥ 2 sinais, anexa `templateWarning` e `templateSignals` à resposta.
- **Limites de leitura (`read_authorized`)**:
  - Extração máxima por documento: `MAX_EXTRACTED_CHARS = 120.000`.
  - Fatia retornada por chamada: `MAX_CHARS = 12.000` (`offset >= 0`, `1 <= limit <= 12.000`).
  - Se `offset > 0`, `expected_version` é obrigatório (previne leitura inconsistente se o documento foi editado entre páginas).
  - **Dupla verificação de ACL**: chama `service._authorized(original, strict=True)` **antes** do download e **novamente depois** do download, rejeitando com `document_changed` caso a `version` tenha mudado durante a leitura.

---

## 5. Camada de busca em metadados (`catalog.py` + `search.py`)

### 5.1 Normalização, tokenização e sinônimos (`catalog.py`)

- **`normalize(value)`**: decomposição Unicode `NFKD` → ASCII (`ignore`) → minúsculas → substitui `[^a-z0-9]+` por espaço.
- **`STOP_WORDS`** (26 palavras pt-BR): `de da do das dos e a o as os com para sobre em no na nos nas por ao aos pelo pela que se ou`.
- **`NUMBER_WORDS`**: converte por extenso `um/uma` (`1`) até `dez` (`10`) na função `canonical()`.
- **`tokenize(value)`**: `normalize(value).split()` removendo `STOP_WORDS` e `{"um", "uma"}`.
- **`term_matches(term, words)`**: casa palavra exata (`w == term`) ou prefixo quando `len(term) >= 3` (`MIN_PREFIX_LENGTH = 3`).
- **Pontuação lexical (`rank_terms`, `name_score`)**:
  - Cada termo casado no **título** soma `+2` (`TITLE_WEIGHT = 2`).
  - Se não casou no título, mas casou no **caminho**, soma `+1` (`PATH_WEIGHT = 1`).
  - Em `name_score(query, name)`, se `normalize(query)` for substring contígua de `normalize(name)`, o score tem piso `len(terms) * 2`.
- **Grupos de sinônimos de tópico (`TOPICS`)**, testados com fronteira de palavra (`phrase_in`) no título normalizado:
  - `kickoff`: `kickoff`, `kick off`, `reuniao inicial`, `inicio de projeto`
  - `assessment`: `assessment`, `assessments`, `diagnostico`, `diagnosticos`
  - `encerramento`: `encerramento`, `encerramentos`, `fechamento de projeto`
  - `finops`: `finops`, `custos`, `otimizacao de custos`
  - `migracao`: `migracao`, `migracoes`, `modernizacao`
  - `backup`: `backup`, `backups`, `recuperacao`
- **Resolução de cliente (`resolve_client`)**:
  - Constrói candidatos a partir de `path[:2]`, `clientFolder.name` e aliases confirmados em `folder_associations.json`.
  - Match exato normalizado resolve imediatamente; caso contrário compara `canonical(client)` por prefixo ou inclusão de todos os tokens não-stopword.
  - 1 match → resolvido; >1 → `client_ambiguous` (até 20 nomes); 0 → `client_not_found` com sugestões por `difflib.get_close_matches(..., n=5, cutoff=0.6)` + substrings relacionadas (máx. 5).
- **Ordenação final (`DocumentIndex.search`)**: decrescente por `(matchScore, readability_rank(mimeType), modifiedTime, name)`, onde `readability_rank` é `2` para documentos/textos legíveis, `0` para mídia e `1` para demais tipos.
- **Reconstrução de árvore de pastas**: percorre cadeias de pais em `driveChanges.nodes` alinhadas ao `file["path"]`; para prefixos sem ID real conhecido, sintetiza ID determinístico `path_<sha256[:24]>`.

### 5.2 Revalidação ao vivo de permissões e auxiliares (`search.py`)

`AuthorizedSearch` encapsula o `DocumentIndex` com revalidação ao vivo:

- **`_authorized(original, strict=False, folder_cache=None)`**:
  1. `api.get(original["id"])` ao vivo — rejeita lixeira, pasta ou atalho (`ineligible`).
  2. Sobe a cadeia de `parents` até **64 saltos** (`MAX_FOLDER_DEPTH = 64`), detectando ciclos e validando que cada ancestral é `FOLDER` não-lixeira.
  3. Se `api.get(parent_id)` retornar `not_found`, faz BFS limitado (`<= 100` pastas, `<= 10.000` entradas, `<= 15s`) a partir das raízes configuradas para recuperar `resourceKey` de pastas compartilhadas por link.
  4. Se `parents` vier vazio mas houver dica local (`membership_parent`), lista ao vivo `api.children(membership_parent)` sem cache confirmando presença do ID e igualdade de `trashed`, `mimeType` e `version`.
  5. Para cadeias sem `parents`, aciona `read_recovery.find_live_folder_path()` (BFS priorizado pela dica de caminho, `<= 100` pastas, `<= 10.000` entradas, `<= 15s`).
  6. `_FolderCache` deduplica chamadas concorrentes à mesma pasta dentro da mesma fase usando `threading.Lock` + `threading.Event`.
- **`_snapshot(candidates)`**: verifica até **100 candidatos** em paralelo (`ThreadPoolExecutor(max_workers=8)`, orçamento de **15s**), reconstrói um `DocumentIndex` em memória apenas com arquivos verificados e reexecuta a busca sobre ele. Mesmo sugestões de `client_not_found`/`client_ambiguous` passam pela verificação ao vivo.
- **Funções especializadas para o Chat**:
  - `resolve_filename_mentions(query, limit=5)`: detecta menções explícitas a nomes de arquivo no texto da pergunta (Tier 1: nome + extensão `.pdf/.docx/.xlsx/.pptx/.csv/.txt/.md` com score `120 + len`; Tier 2: nome completo/stem com ≥ 3 tokens ou ≥ 18 chars, score `100/95 + len`).
  - `chat_clients(query)`: identifica nomes de cliente/pasta na pergunta ignorando nomes genéricos (`documentacao tecnica`, `documentos padrao`, etc.) e protegendo 16 termos técnicos ambíguos (`dms`, `openvpn`, `harbor`, `waf`, `rds`, `ecs`, `eks`, `iam`, `s3`, `ec2`, `vpc`, `vpn`, `backup`, `api gateway`, `escudo`, `executiva`), que só contam como cliente quando precedidos por `cliente|empresa|pasta|conta de|projeto de`.
  - `read_documents_for_chat(file_ids)`: leitura direta de 1 a 5 arquivos mencionados via `@` (orçamento 45s; até 7.500 chars para 1 arquivo ou 3.800 chars/arquivo para 2–5 arquivos; fallback para metadados ao vivo se o formato não for legível).
  - `related_metadata(query, exclude_ids, limit=5, ...)`: orçamento de 8s; encontra arquivos não indexados (ou referenciados por link de pasta colado na pergunta), pontua (`+100` pasta colada, `+40` todos os tokens no título, `+15/token`, `+20` cliente, `+5` MIME não genérico) e verifica ao vivo em paralelo (`5` workers).
  - `_refresh_document_metadata(file_ids)`: sob `.sync.lock` e orçamento de 90s, atualiza metadados de até 100 documentos obsoletos detectados durante a indexação semântica (exigindo caminho inalterado e dupla verificação `strict=True`).

---

## 6. Embeddings locais e armazenamento criptografado

### 6.1 Runtime de embeddings (`local_embeddings.py`)

- **Modelo fixado**: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (pesos quantizados ONNX de `qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q` no commit exato `faf4aa4225822f3bc6376869cb1164e8e3feedd0`).
- **Fingerprint**: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2@faf4aa4225822f3bc6376869cb1164e8e3feedd0:mean:fastembed0.7.4:chunker112tokens16overlap`.
- **Dimensão**: **`384`** floats por vetor, todos validados quanto à finitude e **L2-normalizados** (`norm == 1.0`).
- **Runtime**: `fastembed==0.7.4` verificado por `importlib.metadata.version`, executando `TextEmbedding(..., local_files_only=True, threads=2, providers=["CPUExecutionProvider"])` + `tokenizers.Tokenizer` sem truncamento/padding silencioso.
- **Integridade offline (sem fallback)**: antes de tokenizar, dividir chunks ou gerar vetores, `_verify_files()` valida os **5 arquivos** do modelo (`model_optimized.onnx`, `config.json`, `tokenizer.json`, `tokenizer_config.json`, `special_tokens_map.json`) contra hashes **SHA-256 hardcoded** e recusa symlinks. Não há fallback para hashing ou outro modelo.
- **Preparação do modelo (`prepare_local_model`)**: única rotina que acessa a rede (`huggingface_hub.snapshot_download(..., token=False)`), baixa em diretório `.staging-*`, valida todos os hashes, move para `<REVISION>-<uuid>` em `<paths.data>/models/`, executa um embedding de teste e atualiza `current.json` atomicamente.
- **Chunker determinístico (`LocalEmbeddings.chunks`)**:
  - Limite por chunk: **112 tokens** e **900 caracteres** (`add_special_tokens=False`).
  - Re-tokeniza cada fatia `text[start:end]` e recua `end` se a divisão gerar mais de 112 tokens.
  - **Sobreposição**: **16 tokens** entre chunks consecutivos.
  - `embed(texts)` rejeita qualquer texto acima de 112 tokens ou 900 caracteres com `EmbeddingError("invalid_input")` (nunca trunca silenciosamente).

### 6.2 Armazenamento vetorial criptografado (`semantic_store.py`)

O índice semântico **não usa SQLite**: é gravado em um único arquivo binário autenticado `<context_dir>/semantic-index.enc`.

- **Criptografia**: **AES-256-GCM** (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`).
- **Layout binário**: `magic (4 bytes: b"DWS2")` + `nonce (12 bytes aleatórios via secrets.token_bytes(12))` + `ciphertext + GCM tag (16 bytes)`. (Leitura mantém compatibilidade com `b"DWS1"`.)
- **Dados autenticados (AAD)**: `json.dumps([context_id, fingerprint], separators=(",", ":")).encode()` — impede transplantar um índice para outro contexto ou outro modelo.
- **Chave**: 32 bytes aleatórios (`secrets.token_bytes(32)`) guardados exclusivamente no `SecureVault` do SO sob a referência `semantic-<context_id>` (com leitura de confirmação imediata na criação; em arquivos existentes, exige `vault.get()` estrito).
- **Compactação de vetores (`DWS2`)**: cada vetor de 384 dimensões é empacotado em doubles little-endian IEEE 754 (`struct.Struct("<384d")`) codificados em Base64 ASCII dentro do JSON criptografado.
- **Limites rígidos e validação de esquema**:
  - Tamanho máximo do arquivo: **`1 GiB`** (`1.073.741.824` bytes).
  - Máximo de documentos: **`10.000`** (`MAX_DOCUMENTS`).
  - Máximo de chunks: **`200.000`** (`MAX_CHUNKS`).
  - Cada chunk exige exatamente `{offset: int>=0, length: int>0, digest: hex64, vector: 384 floats finitos com norma ~1.0 (±1e-4)}`.
- **Escrita atômica e cache em memória**: escrita via `mkstemp` + `chmod 0o600` + `fsync` + `os.replace` (recusando symlinks). O cache `_STORE_CACHE` usado por `load_readonly()` confere `(st_ino, st_mtime_ns, st_size)`, `sha256(key)` **e** `sha256` completo do arquivo em disco antes de reusar o estado deserializado.

---

## 7. Indexação semântica incremental e motor de busca híbrida (`semantic_context.py`)

### 7.1 Indexação incremental (`SemanticContext.prepare`)

Executada sob lock exclusivo `<context_dir>/.semantic.lock` e `operation_budget(180)` (1–100 documentos por lote):

1. Valida integridade do modelo local (`model._verify()`), carrega `SemanticStore` e exige correspondência exata de `model` (fingerprint) e `dimension` (`model_mismatch` caso contrário); poda documentos que saíram do inventário.
2. Calcula `inventory_stamp = sha256(json([fingerprint, dimension, complete, sorted((fid, version))]))`; reinicia `cursor = 0` se o stamp mudou.
3. Um documento está atualizado se e somente se `state["documents"][fid]["version"] == item["version"]` (não usa `modifiedTime` nem `md5`).
4. Percorre circularmente a partir de `cursor` os documentos elegíveis (`mimeType in authorized_mimes(api)`). Para cada documento:
   - Pré-checagem ao vivo `_authorized(..., strict=True)` conferindo `mimeType` e `version` (divergência registra `staleInventoryIds`, disparando 1 retry automático com `_refresh_document_metadata` em `AuthorizedSearch.prepare_context_index`).
   - Leitura completa ao vivo (`read_authorized(..., _return_full=True, _defer_post_check=True)`).
   - Chunking sobre `contentSpans` (`model.chunks`): **sem limite de chunks** para Google Docs (`DOC_MIME`); teto de **`60` chunks** para todos os outros formatos (Sheets, Slides, PDF, Office, texto).
   - Inferência em lotes de **`16` chunks** (`model.embed`), validação de norma unitária e `sha256(chunk_text)`.
   - Pós-checagem ao vivo sem cache (`_authorized(..., strict=True)`) garantindo que `version` e `mimeType` não mudaram durante leitura/embedding.
   - Falhas permanentes (`PERMANENT_SKIP_REASONS`: `pdf_text_unavailable`, `document_too_large`, `document_too_complex`, `invalid_document`, `ineligible`) gravam `{version, chunks: []}` para não reprocessar a mesma versão repetidamente.
5. Persiste checkpoints criptografados a cada **`20` documentos atualizados** ou **`25,0` segundos**, além de no fim do lote ou estouro de budget.

Na interface web (`browser_setup.py`), o modo automático (`POST /{session}/index` ou pós-sync) itera lotes de 100 documentos até concluir (teto de `5.000` lotes ou `24h`), interrompendo caso o número de pendentes pare de cair.

### 7.2 Pipeline de consulta híbrida (`SemanticContext.search`)

Orçamento total por consulta: **`45` segundos** (`operation_budget(45)`). Limites de entrada: `query` de 1 a 1000 chars (o modelo de embedding rejeita entradas acima de 112 tokens / 900 chars), `limit` `1..10`, `offset` `0..500`, `folder_ids <= 5`.

#### Etapa 1 — Resolução de escopo e fallback global
Ordem de precedência:
1. `folder_ids` explícitos (menção `@pasta` no chat).
2. `client` explícito (parâmetro MCP ou cliente ativo/detectado no chat via `resolve_client_key`).
3. Inferência implícita `_infer_client_fids(originals, query)` olhando profundidades `0..1` do caminho e `clientFolder.name` (match de frase não-genérica, ou tokens de `>= 4` chars que apareçam em no máximo **2 clientes**).
- Se a inferência implícita retornar 0 resultados e o tempo decorrido for `<= 15s` (`_FALLBACK_MAX_ELAPSED_SECONDS`), `_search_with_fallback` executa uma segunda passada global (`infer=False`).

#### Etapa 2 — Similaridade de cosseno + pontuação híbrida
1. Carrega a matriz `float32` normalizada em cache (`_matrix_cache`) e calcula `vectors @ qvec` via NumPy (com fallback em produto escalar Python).
2. Extrai `content_tokens` (`len >= 3`, removendo stopwords, palavras de descoberta/recência/extensão e tokens do nome do cliente) e `topic_tokens` (descarta tokens que aparecem em `>= ceil(0.6 * N)` caminhos do escopo).
3. Casamento lexical (`_token_hits_text`): casa palavra exata ou substring (`len >= 4`), com singularização simples em português (`-s` para `len >= 5`, `-oes -> -ao` para `len >= 6`).
4. **Bônus de título e caminho (`title_bonus`)**:
   - Base: `min(0.60, 0.25 * title_hits + 0.05 * path_hits)`.
   - **Tiers de título forte (`strong_title_fids`)**:
     - Tier 3 (`exact_name`): nome completo ou stem (`len >= 6`) casado como frase na pergunta → piso **`0.75`**.
     - Tier 2 (`all_name_hits`): `>= 2` tokens distintos do stem todos presentes na pergunta → piso **`0.60`**.
     - Tier 1 (`multi_query_hits`): `title_hits >= 2` e todos os `topic_tokens` casados no título → piso **`0.60`**.
5. **Pontuação combinada por chunk**:
   `score_boosted = cosine_score + title_bonus + (0.25 se matched_eligible) + (0.25 se em priority_ids)`
6. **Limiares de corte (cosseno bruto)**:
   - **`0.15`** para documentos dentro do escopo (`matched_eligible`) ou prioritários (`priority_ids`).
   - **`0.25`** para busca global.
   - **`0.22`** para chunks secundários do mesmo documento, exigindo distância `>= 1200` caracteres do chunk primário (até 2 chunks secundários guardados).

#### Etapa 3 — Ranqueamento, recência e diversificação
- **Busca escopada (`matched_eligible` não vazio)**: combina score vetorial, `title_bonus`, prioridade (`+0.25`), boost de pasta (`+0.25`) e inclui documentos ainda não indexados de MIME permitido com score `0.0` (para não perder arquivos recentes). Se a pergunta pedir recência (`recente/s`, `ultimo/a/os/as`), reordena priorizando relevância alta + `modifiedTime`.
- **Busca global (`matched_eligible` vazio)**: promove até `10` documentos de `strong_title_fids` (piso `0.50`), seleciona até `60` candidatos distintos, aplica ordenação por recência se solicitada e passa por `_cap_per_client`: mantém no máximo **`3` documentos por cliente** (`_MAX_DOCS_PER_CLIENT = 3`, agrupado pelos 2 primeiros níveis do caminho) no bloco principal, movendo excedentes para trás, e aplica penalidade **`-0.08`** (`_NO_CLIENT_PENALTY`) a documentos sem pasta de cliente.

#### Etapa 4 — Releitura ao vivo, verificação SHA-256 e extração de trechos (`_extract_passage`)
1. Seleciona fatia `candidates[offset : offset + max(limit * 2, 10)]` e lê os documentos em paralelo (`ThreadPoolExecutor(max_workers=5)`).
2. Passa `expected_version=version` quando há chunk indexado; se receber `document_changed`, relê sem `expected_version`, descarta o chunk obsoleto e sinaliza `indexStale=True`.
3. **Extração do trecho retornado**:
   - Documento curto (`<= 4.000` caracteres, `SHORT_DOCUMENT_CHARS`): retorna o texto completo (após verificar `sha256(full_text[offset:offset+length]) == chunk["digest"]`).
   - Documento longo com chunk verificado: abre janela `[off - 400 .. max(off + len + 400, start + 2200)]`, ajusta fronteiras em quebras naturais (`_snap_bounds`: `-120` para `\n`/`. `, `+220` para `\n[Slide `, `\n[Aba: `, `\n[Planilha: `, `\n\n`, `.\n`, `. `), teto primário `2.600` chars. Quando há espaço (teto total `3.000` chars se `limit > 5`, ou `3.800` chars caso contrário), anexa 1 chunk secundário não sobreposto (também verificado por SHA-256, margem `200` chars) ou a melhor janela lexical (`_best_keyword_window`, passo `400`, janela `800`), separados por `"\n\n[...]\n\n"`.
   - Documento longo sem chunk válido: usa `_best_keyword_window(..., width=3000)` ou `full_text[:3000]`.

#### Etapa 5 — Pós-validação de ACL e relatório de cobertura
- Recarrega `_current_index()` e revalida **todos** os resultados em paralelo (`5` workers) via `_authorized(..., strict=True)`, checando `version`, `mimeType`, pastas explícitas, cliente, `path`, `name` e `webViewLink`. Qualquer item que falhe é descartado e marca `read_failure`.
- Para corpora pequenos (`<= 10` docs legíveis) ainda não parciais, verifica versões ao vivo de todos os documentos contra o índice. Corpora maiores sinalizam `partial` (`more_candidates` ou `large_corpus`) com `pagination.nextOffset` para continuar lendo em lotes.

---

## 8. Busca contextual via Drive `fullText` (`context_search.py`)

Mantida como caminho auxiliar interno (`AuthorizedSearch.search_keyword_context`, **nunca** usada como fallback de `search_context`):

- Restrita a Google Docs (`DOC_MIME`), catálogo `<= 40.000`, orçamento `45`s (`SEARCH_BUDGET`).
- Extrai 1 a 12 termos (`len >= 2`, `<= 80` chars, removendo 52 stopwords pt-BR/EN e termos conversacionais).
- Consulta `api.search_content(terms)` (`fullText contains '...'`) por até `MAX_PAGES = 3` páginas (100 IDs/página), cruza com o catálogo local, lê até `MAX_READS = 10` Docs (`limit=1200` chars) exigindo presença de **todos** os termos dentro de `content_spans` (`select_window`, início `min(pos) - 200`), e executa nova passagem de `_authorized(..., strict=True)` ao final.

---

## 9. Tabela consolidada de orçamentos e limites (`operation_budget.py`)

`operation_budget(seconds)` usa `contextvars.ContextVar` com tempo monotônico — orçamentos aninhados só podem **reduzir** o prazo externo (`min(previous, deadline)`), nunca estendê-lo.

| Operação | Prazo (`operation_budget`) | Limites de volume / concorrência |
|---|---|---|
| Sync incremental (`incremental_sync.py`) | `900s` (15 min) | `10.000` pastas · `40.000` arquivos · `50.000` changes · `1.000` páginas · profundidade `65` |
| Sync completo (`sync.py`) | `900s` (checagem monotônica local) | `10.000` pastas · `40.000` arquivos · profundidade `64` |
| Preparo do índice semântico (`semantic_context.py`) | `180s`/lote (UI loop até `24h` / `5.000` lotes) | `100` docs/lote · `16` chunks/inferência · `60` chunks/doc (não-Docs) · `10.000` docs / `200.000` chunks / `1 GiB` totais |
| Busca semântica/híbrida (`semantic_context.py`) | `45s` (fallback global só se `<= 15s`) | `limit 1..10` · `offset 0..500` · `<= 5` pastas · `5` workers paralelos · máx. `3` docs/cliente no topo |
| Busca de metadados (`search.py`) | `15s` no `_snapshot` | Até `100` candidatos verificados em paralelo (`8` workers) · profundidade `64` |
| Leitura direta `@arquivo` (`search.py`) | `45s` | `1..5` arquivos · `7.500` chars (1 doc) ou `3.800` chars/doc (2–5 docs) |
| Metadados relacionados (`search.py`) | `8s` | Até `5` itens (`5` workers paralelos) |
| Refresh de metadados obsoletos (`search.py`) | `90s` | Até `100` IDs por execução |
| Recuperação de ancestral (`read_recovery.py`) | `15s` (dentro do budget do chamador) | `100` pastas expandidas · `10.000` entradas |
| Leitura de documento (`document_content.py`) | Herda do chamador (`20s`/HTTP) | `2 MiB` Docs · `16 MiB` Sheets/Slides/binários · `128 MiB` CSV streaming · `120.000` chars extraídos · `12.000` chars/chamada · `4` OCRs/PDF (`12s` cada) |
| Turno de Chat (`chat_controller.py`) | `180s` | `<= 900` chars/pergunta · `<= 12` fontes/turno · até `2` ondas de auto-expansão (se `>= 25s` restantes) · saída `<= 48.000` chars · histórico `<= 32` msgs |
| Chamada MCP (`mcp_server.py`) | `90s` (`600s` em `prepare_context_index`) | Daemon thread isolada + registro fail-closed em `RequestJournal` |
