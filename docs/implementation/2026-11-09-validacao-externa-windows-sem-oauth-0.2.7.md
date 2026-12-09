# Documenta Works 0.2.7 — validação externa Windows sem OAuth

Data de registro: 2026-11-09T14:32:08.819666-03:00
Projeto: /home/davidwp/smart-folder-local-only
Fonte: relato do usuário sobre testes executados por outra pessoa; não repetidos nesta sessão.

Resultado reportado: retenção testada com quatro JSONs sintéticos do schema real; concluído31d removido, started40d, inválido e recente preservados. prune-records exit0, deleted1/preserved2/failed0. preserved conta somente candidatos inspecionados, não arquivos em pastas recentes ignoradas. Sintéticos remanescentes removidos pelo tester sem tocar registros reais.

MCP stdio inicializou com cliente Python usando comando do .mcp.json, exit0, exatamente find_documents/list_clients/inventory_status. Aprovação no Claude Code ainda pendente: mcp list informa Pending approval. Não equivale a conexão aprovada dentro da IA.

find_documents sem Google retornou access_unverified com resultados vazios e gerou JSON source=mcp/selfReported=false, completed, outcome=access_unverified. ID do registro coincidiu com resposta; tester verificou ausência de argumento, cliente, link e credencial. Tempo94ms refere somente a esta chamada negativa, não benchmark de busca real.

Pendências: usuário aprovar servidor no Claude; arquivo OAuth Desktop aprovado pela TI, conta e raiz de teste; concluir setup e validar busca/sync/doctor online/escopo/revogação/rede com autenticação. Rota automática de retenção acionada via begin não foi testada com massa sintética nesse Windows; há cobertura local automatizada anterior. Nenhuma alteração de código, credencial, máquina remota ou configuração pessoal nesta sessão.

Evolução de [[2026-11-09-141235-codex-documenta-works-roteiro-teste-windows]]. [[Agentes]] [[Skills]] [[Documenta Works]].
