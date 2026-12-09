Data: 2026-11-17T09:41:38.734671-03:00

# Documenta Works — escopo de cliente persistente no chat

Projeto: /home/davidwp/smart-folder-local-only
Ambiente de teste: /home/davidwp/documenta-works-teste/ambiente
Evolui [[2026-11-17-091707-codex-documenta-rag-versao-atual]] e [[2026-11-16-153009-codex-auto-expansao-continuidade-fontes-0612]].

## Contexto e causa confirmada
Usuário demonstrou que terceira pergunta, longa e sem repetir Intelbras, recebia fontes de outros clientes. ChatController dependia de concatenar pergunta anterior e priorizar documentos em follow-ups curtos (até 160 caracteres); não mantinha escopo independente de cliente. Regressão com sequência de três perguntas falhou antes da correção: chamadas receberam client vazio. Teste de ambiguidade também falhou antes da alteração.

## Implementação
search.py: chat_clients reconhece nomes explícitos nos dois primeiros níveis de pastas, clientFolder e aliases conhecidos; não usa saída do modelo. related_metadata recebe client e filtra candidatos antes da leitura, além de revalidar cliente depois de autorizar metadados atuais.
chat_controller.py: mantém active_client somente em memória; passa filtro client para busca inicial, fallback de pergunta, expansão automática, paginação manual e metadados. Paginação guarda cliente do lote. Troca explícita de cliente limpa perguntas/prioridades anteriores. clear e troca de conta/raiz removem cliente ativo. Vários clientes ou pedido de outro cliente sem identificação geram esclarecimento e não chamam busca/modelo. Provedor recebe client no payload junto aos documentos atuais. Adaptadores sem suporte a client não fazem busca geral silenciosa com cliente ativo; fontes adicionais incompatíveis são omitidas.

## Validação
119 testes passaram usando .venv-agent/bin/pytest nas suites de controlador/chat HTTP, contexto semântico, incremental e integrações semântica/busca. Ruff exigido pelo projeto passou nos quatro arquivos alterados. Regressões cobrem sequência de três perguntas (terceira longa), paginação, expansão automática, metadados, troca de cliente sem prioridades antigas, clear, troca de conta, ambiguidade e filtro real do backend para fontes semânticas/metadados.
Harness com Google Drive real e embeddings locais executou a sequência das três perguntas no código fonte: cada turno concluiu com dez fontes, todas com Intelbras no caminho, incluindo Intelbras Segurança. Gerador simulado validou payload, sem inferência Kiro nem gravação de documentos. Não valida correção factual de respostas geradas.

## Instalação e limites
Módulos search.py e chat_controller.py copiados ao runtime instalado 0.6.13-san8ydx3; igualdade byte a byte confirmada. Backup: /home/davidwp/documenta-works-teste/backup-client-scope-20261117-094103. Para carregar o código em processo já aberto, encerrar/reabrir o aplicativo e iniciar conversa nova. Instalador ZIP não reconstruído; versão nominal permanece 0.6.13 com patch local. Reconhecimento é determinístico por nomes de pastas e aliases, não reconhecimento semântico de nomes desconhecidos. Sessão nova não herda cliente da sessão anterior. Rollback: restaurar os dois módulos do backup e reiniciar processo.
