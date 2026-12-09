# Embeddings locais — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans; componente independente delegado sob superpowers:dispatching-parallel-agents, com revisão final independente.

**Goal:** Recuperação semântica local por embeddings, releitura autorizada e resposta com fonte.
**Architecture:** Modelo ONNX multilíngue local, chunks tokenizados, vetores cifrados sem texto em disco, índice incremental por conta/escopo. search_context vira semântico, sem gate fullText/termos.
**Tech Stack:** Python, FastEmbed0.7.4, ONNX CPU, AESGCM/cofre nativo, FastMCP, pytest.
**Spec:** docs/superpowers/specs/2026-11-13-embeddings-locais-design.md

## Global Constraints
Google Docs apenas; nenhum Google real ou embedding remoto em testes. Modelo384dim/pin de revisão/pooling/chunker; conta/escopo e live-access continuam obrigatórios. Sem texto no índice/auditoria. Índice perdido/incompatível falha fechado.

## Review Focus
Pergunta e passagem semanticamente relacionadas sem palavras coincidentes; alteração/revogação/remoção após ranking; índice misturado entre contas/modelos; chunk longo truncado; checkpoint/lote parcial; cofre indisponível.

### Task1: Modelo e armazenamento (delegado)
- [x] Tests RED→GREEN em tests/test_local_embeddings.py e tests/test_semantic_store.py.
- [x] local_embeddings.py: LocalEmbeddings(model_dir), fingerprint/dimension, embed(texts), chunks(text), prepare_local_model explícito.
- [x] semantic_store.py: SemanticStore(directory,context_id,vault,fingerprint,dimension), load/save cifrados e validados.

### Task2: Serviço semântico (pai)
- [x] Tests RED→GREEN: indexação incremental/sem texto, recuperação sem gate lexical, versão/hash/alias/access e orçamento.
- [x] semantic_context.py: SemanticContext(service,store,embedding_factory), prepare(max_documents), search(query,client,limit), status().
- [x] Extração integral privada com spans para indexação; query relê somente trecho atual e revalida conjunto.
- [x] config.load_service anexa serviço semântico lazy; API Google mantém privilégios existentes.

### Task3: Integração e entrega
- [x] Expor prepare_context_index, atualizar search_context/inventory_status, agentes/allowlists/doctor/smokes para6ferramentas.
- [x] CLI prepare-model/index-context e botão na UI para preparo explícito, sem indexação automática ao reabrir.
- [x] Versão0.4.0, dependências/modelo no instalador, docs atualizadas; suíte+ruff+revisão e smoke real sintético com modelo.
- [x] Pacote verificado, atualização somente perfil isolado e nota local antes da resposta final.

## Ledger
Usuário escolheu local via pergunta assíncrona. Fonte não tem Git; não fabricar branches/commits. Componente modelo/store delegado para arquivos disjuntos; pai implementa serviço/integracao e valida resultados. Teste offline real inicial de similaridade passou sem ler corpus do Obsidian.

Conclusão: 619 testes passaram; ruff e revisão final sem pendências bloqueantes no escopo. Modelo real+fonteGoogle sintética+índicecifrado validaram recuperação semântica. Fonte/wheel/ZIP verificados; perfil isolado0.4.0 com seis ferramentas e inferência CPU384dim. CorpusGoogle real não indexado. Evidências: docs/implementation/2026-11-13-embeddings-locais.md e semantic-model-0.4.0.json.
