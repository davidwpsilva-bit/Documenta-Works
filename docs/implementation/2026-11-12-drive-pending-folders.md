# Documenta Works — correção de duas falhas reais na coleta Drive

Data: 2026-11-12T09:29:32.875420-03:00. Projeto: /home/davidwp/smart-folder-local-only.
Evolução de [[2026-11-12-092341-codex-documenta-listagem-direta-implementada]] e [[2026-11-11-153317-codex-documenta-coleta-folder-unavailable]].

## Evidência e causa
Usuário autorizou teste manual read-only da raiz de documentação usada pelo portal. Conector Google do chat retornou 404; autenticação nativa do aplicativo funcionou e identidade correspondeu à configuração da instalação de teste /home/davidwp/documenta-works-teste/ambiente. Nenhum novo login necessário.
Checkpoint tinha duas pastas pendentes. Primeira: files.get retornava not_found; files.list do pai forneceu resourceKey própria; repetição do get com essa chave funcionou. Segunda: get retornava pasta sem parents, embora listagem atual do pai comprovasse associação. Isso provocava outside_scope. Não registrado nome/ID de cliente, chave de recurso ou credenciais.

## Correções
src/documenta_works/drive.py passa a solicitar resourceKey e retê-la somente em memória, removendo-a dos itens enumerados. sync.py recupera chave via listagem atual do pai na retomada de not_found e repete get; 403 continua bloqueado. Quando get omite parents, confirma associação por ID em listagem atual do pai, validando recursivamente a hierarquia. Checkpoint serve somente para localizar candidatos; não prova escopo. Ambiguidade de nomes de pais falha fechada. Sem alterações de dados/permissões no Google.

## Teste manual e validação
Retomada em cópia SQLite temporária, preservando inventário e checkpoint da instalação: complete, 651 pastas, 1555 arquivos, 0 pendências, errors=[], 37.05s. Teste de listagem nova contra fetch_gdrive do portal, mesma sessão e raiz: 161 pastas em ambos, conjuntos de IDs idênticos; nova consulta 2.12s. Não é benchmark universal nem nova varredura integral: a retomada aproveitou checkpoint anterior.
Suíte completa: 494 passed in 29.90s. Teste adicional posterior de retenção de resourceKey sem exposição passou com módulo de retomada (15 testes); Ruff passou. Casos incluem ausência de pais, checkpoint obsoleto, recuperação de chave, revogação e movimentação para fora do escopo.

## Limites
Fonte corrigida; instalação 0.3.5 e instaladores existentes não atualizados. Busca documental individual conserva checagem própria de ancestralidade e pode omitir resultado se faltar evidência atual. Pastas com nomes de caminhos duplicados não são inferidas. Próximo passo de distribuição: gerar instalador versionado e atualizar ambiente para aplicar permanentemente.
Fonte oficial: https://developers.google.com/workspace/drive/api/guides/resource-keys .
