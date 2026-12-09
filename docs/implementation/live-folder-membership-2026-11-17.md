# Documenta Works — localização por listagem ao vivo aplicada

Data: 2026-11-17T15:30:46.466367-03:00
Projeto: /home/davidwp/smart-folder-local-only
Ambiente: /home/davidwp/documenta-works-teste/ambiente
Evolui [[2026-11-17-152640-codex-documenta-testes-localizacao-alternativa]] e [[2026-11-17-144219-codex-documenta-validacao-24-bloqueios]].

## Implementação
AuthorizedSearch._authorized usa parent do inventário somente como candidato quando files.get omite parents; exige exatamente um ID candidato válido. Valida cadeia de ancestrais atual até raiz física, seleção explícita ou limite virtual válido. Só depois lista a pasta ao vivo e exige ID exato, MIME, versão e ausência de lixeira compatíveis com metadados atuais. Sem confirmação: bloqueia. Não usa fallback para múltiplos pais reais. Limite de 10.000 itens/15 segundos e orçamento global; iterador percorre páginas. Prova de pertencimento não é armazenada em cache, portanto pós-leitura e pós-embedding revalidam via método existente.
Retirados seis xfail e adicionados cinco casos: ID, lixeira, versão/MIME divergentes e limite de listagem. Corrigida expectativa do teste de seleção múltipla: caminho inclui nome da raiz selecionada, comportamento existente. Nenhuma ampliação de permissões, leitura global ou uso de conteúdo anterior como evidência.

## Validação
Antes: seis regressões falharam. Depois: 16 testes específicos aprovados, suíte completa 835 passed in 46.22s, Ruff aprovado. Verificação real com fontes novos e credenciais atuais: 17 dos 31 pendentes passam em autorização; 10 deles especificamente por listagem ao vivo, 14 continuam not_found. Aplicado apenas método _authorized no runtime ativo 0.6.15-qswj7fvn; preservadas outras diferenças do rollback e patches anteriores. Testes contra runtime instalado: 30 passed in 2.17s. Leitura real de um documento antes bloqueado retornou ok, 8439 caracteres e liveDriveAccessChecked=true; conteúdo não registrado.

## Instalação e limites
Backup: /home/davidwp/documenta-works-teste/backup-localizacao-20261117-153014/search.py
Runtime search.py SHA256: 1aa90fb9b683475ddea9d7c6e58b799568164f2a2d3939e16a8988666b1338f0
Código-fonte alterado: src/documenta_works/search.py. Testes: tests/test_scope_membership_validation.py.
Não houve novo ZIP, troca de versão, alteração de OAuth, inventário ou índice. Runtime segue 0.6.15 com patch local; pacote original não contém esta correção. Processos abertos precisam ser reiniciados e preparo continuado para indexar documentos recuperados. Autorização dos 10 confirmada; conteúdo real lido em apenas um, indexação e geração de respostas não executadas nesta etapa. Os 14 not_found exigem acesso/localização da pasta, sem liberação automática.
