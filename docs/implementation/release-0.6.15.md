Data: 2026-11-17T11:48:00-03:00

# Documenta Works 0.6.15 — instalador com RAG unificado, formatos adicionais e redesign visual 0.6.13

Projeto: /home/davidwp/smart-folder-local-only
Evolui [[2026-11-17-110800-codex-documenta-avisos-cobertura-formatos-passo5]], [[2026-11-17-104400-codex-documenta-runtime-benchmark-passo4]] e [[2026-11-17-103800-codex-documenta-unificacao-cliente-lotes]].

## Resultado
Instalador gerado: dist/documenta-works-installer-0.6.15.zip
Wheel: dist/release-0.6.15/documenta_works-0.6.15-py3-none-any.whl
SHA-256 do ZIP: beb64d40f44b6b963c418747e8d5f7c6fbbc876d1297ab6328de5377e38cbac0
Tamanho do ZIP: 258818 bytes.

Inclui:
1. Unificação do caminho de seleção de candidatos (`matched_eligible`) para cliente explícito e inferido, preservando documentos por título e documentos ainda não indexados.
2. Remoção de adjetivos ambíguos (`novo`, `nova`, `atual`) de `_RECENCY_WORDS` para impedir que GMUDs de 2026 ocultem documentos-alvo de 2025.
3. Associações explícitas de pastas (`folder_associations.json` com `confirmed: True`) e proteção contra colisões de termos técnicos (`DMS`, `OpenVPN`, `WAF`, etc.) em `chat_clients()`.
4. Preservação de assunto (`_topic_anchor`) e consolidação de evidências entre lotes (`_merge_batch_results`) com deduplicação por `fileId` e numeração sequencial `[1..N]`.
5. Avisos de cobertura distintos por causa real (`more_candidates`, `metadata_only_files`, `needs_authorization`, `index_stale`, `read_failure`, `large_corpus`).
6. Extratores seguros via biblioteca padrão Python para `.docx`, `.xlsx`, `.pptx`, `.pdf`, `.md`, `.txt`, `.csv` e `.json` quando a leitura de mídia estiver autorizada.
7. Redesign visual da 0.6.13 (`DESIGN.md`, `setup_page.py`, `chat_page.py`, `browser_setup.py`): tema claro/escuro (`dw-theme`), renderização Markdown em DOM sem `innerHTML`, cartões tipados com ícones, linguagem simples e correção do timeout ocioso durante preparo ativo (`serve_until_idle` / `preparation_active`), preservando avisos específicos de cobertura (`coverage.message`) e paginação no chat.
8. Resiliência do preparo do índice semântico (`semantic_context.py`, `document_content.py`, `folder_scope.py`, `setup_page.py`): cache de ancestrais (`_FolderCache`) e reuso do inventário na pré-validação (eliminando chamadas redundantes que estouravam o orçamento de 180s), retry com backoff em HTTP 429/5xx no fetch Docs/Sheets/Slides, fallback delimitado `A1:Z500` em planilhas acima de 16 MB e exposição das causas reais de falha no lugar de `prepare_error`/`access_unverified` genéricos.

## Validação
- Suíte completa em `/home/davidwp/smart-folder-local-only`: executada com `PYTHONPATH=src:tests:scripts:. .venv-agent/bin/pytest -q`.
- Ruff 0.15.0 aprovado sem alertas.
- Wheel comparado byte a byte aos fontes em `src/documenta_works`.
- Integridade de `checksums.json`, CRC do arquivo ZIP e runtime `0.6.15-qswj7fvn` do ambiente de teste validados.
