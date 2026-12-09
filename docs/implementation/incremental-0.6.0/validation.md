# Documenta Works 0.6.0 — atualização incremental

Projeto: /home/davidwp/smart-folder-local-only. Data: 2026-11-16, America/Sao_Paulo.

Pedido: preparar busca e embeddings numa ação, sem percorrer pastas nem reler conteúdos iguais a cada atualização.

Inventário: primeira baseline captura tokens antes da leitura; snapshot e cursores publicados juntos. Cada Drive compartilhado selecionado possui feed separado; conta, raízes canônicas e corpora vinculam o checkpoint. Eventos usam metadados e ancestralidade atuais; pasta adicionada/movida é reconciliada na subárvore afetada. Falhas preservam snapshot/cursores anteriores. Atualização explícita, sem polling Google ao abrir página. Escopos all_shared/all_drive mantêm varredura completa de metadados, indicada na UI; para evitar isso escolher pastas específicas.

Índice semântico: compara versões do inventário e fingerprint/modelo; documentos inalterados não recebem leitura de conteúdo nem autorização individual no preparo. Novos/alterados são lidos e embutidos; removidos saem. Consultas continuam verificando fontes online antes de responder. Consistência de preparo é relativa ao inventário local, não garantia de que nenhum documento mudou após a sincronização.

UI inicia preparo semântico após coleta completa, inclusive retomada após falha de integração; até 20 lotes, limite cooperativo de 900 s para continuação automática e 180 s por lote. Falhas ou ausência de avanço encerram continuação. Disponibilidade da integração e preparo do índice têm estados distintos; falha composta é registrada como falha sem conteúdo sensível.

Revisão independente corrigiu: retomada pulando embeddings, auditoria marcando falha como sucesso, mensagem prematura de conclusão, contadores perdidos após orçamento, capacidade de 10.000 trechos agregada. Regra de root alias corrigida com regressão: Meu Drive resolve boundary atual via API. Nenhum prompt pago, credencial pessoal copiada ou coleta real iniciada para os testes.

Validação preliminar: suíte 739 passou em 39,77 s; Ruff passou; Playwright sintético de setup e retomada passou, com verificação de preparo semântico completo. Testes de progresso também passaram. Fontes: tests/test_incremental_sync.py, test_drive_changes.py, test_incremental_search.py, test_semantic_incremental.py e testes de setup/retomada. Revisão de recuperação de pasta removida durante baseline concluída: removida/negada/movida/lixeira são expurgadas, falhas transitórias e perda de raiz continuam bloqueando. Testes específicos finais Drive+busca: 49 passaram.

Referências oficiais: https://developers.google.com/workspace/drive/api/guides/manage-changes e https://developers.google.com/workspace/drive/api/guides/about-changes (exigência de feeds separados por Drive compartilhado). Código: src/documenta_works/{incremental_sync,drive,sync,semantic_context,search,browser_setup,setup_page}.py.


Build final: dist/documenta-works-installer-0.6.0.zip. SHA256: 26ede9c1477754ae03e9e4a27f73f4d8077bfe1017d4b31c5755836cbb6ee442. Wheel SHA256: 0281f95c007c2cb606056c61bcd970ceb62e8b7c0b7174c4d91756df5c3c9007.

Limitações: integração autenticada real da Changes API e Windows nativo não homologados nesta tarefa. Sem mudança de documentos remotos. Baseline inicial inevitável para instalação sem cursor; alterações estruturais podem reler metadados da subárvore afetada. Vetores iguais reaproveitados; contadores de versão podem mudar também por metadados e levar ao reprocessamento do documento. Escopos virtuais mantêm coleta completa, declarada na UI.


Validação final: 745 testes passaram em 37,24 s; Ruff passou. Instalador atualizou perfil isolado para 0.6.0; runtime /home/davidwp/documenta-works-teste/ambiente/.local/share/documenta-works/runtimes/0.6.0-kj9_nuo3. Comparação byte a byte confirmou fontes == wheel == arquivos instalados. Smoke de página/status confirmou HTTP 200, versão0.6.0 e processo ocioso; abertura não iniciou indexação. O instalador validou seis ferramentas MCP e modelo local. Processos antigos não foram encerrados.
