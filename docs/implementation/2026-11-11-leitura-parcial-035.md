# Documenta Works 0.3.5 — consultas com coleta incompleta

Pedido: permitir leitura mesmo sem concluir toda a coleta.

Comportamento: DocumentIndex prefere inventory_latest.json; na ausência dele, lê candidate.json. Não promove candidato parcial. AuthorizedSearch continua verificando conta, raiz e cada arquivo/cadeia de pais na API antes de devolver metadados. Pesquisa informa completeInAccessibleScope e pendingFolders, avisa cobertura incompleta inclusive quando não encontra cliente; list_clients também avisa cobertura incompleta. Status não confunde parcial com completo.

SetupController prepara a IA após resultados complete ou partial, mantendo pending-sync.json para partial. Erros failed continuam bloqueando. A configuração consultável é salva após teste MCP. Restore de configuração sem pendências permite inventário parcial validado. Pendências continuam sendo retomadas pelo fluxo existente.

Decisão: preservar e preferir o último inventário completo quando existir, sem misturar snapshots de coletas. Sem inventário completo, permitir consulta ao candidato parcial. Nenhuma alteração de permissões Drive ou expansão de limites.

Validação: teste novo inicialmente falhou por busca vazia e SetupUIError em sync parcial; depois passou. Suíte completa: 471 passed in 33.42s. Ruff sem erros. 33 testes contra o wheel gerado passaram, incluindo validação de acesso revogado, conta/escopo incorreto, avisos de incompletude e retomada até completo. CRC ZIP, checksums do bundle e igualdade dos módulos principais entre fonte e wheel verificados.

Entrega: dist/documenta-works-installer-0.3.5.zip, SHA256 f7e163e2bf3026f2cce82989f9c4b47a7cb181b2ec6b727cf0b7df73bff5aa4b. Wheel em dist/release-0.3.5/documenta_works-0.3.5-py3-none-any.whl. Não contém credenciais de usuário ou configuração OAuth corporativa.

Limites: sem consulta autenticada real ao Drive, instalação no ambiente pessoal ou teste nativo Windows. Processo UI já aberto permanece na versão antiga; instalar atualização e reabrir é necessário. Erros de acesso das duas pastas pendentes não foram corrigidos por esta alteração; agora não impedem consultar os demais metadados.
