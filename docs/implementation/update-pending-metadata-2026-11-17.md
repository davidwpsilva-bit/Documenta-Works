# Documenta Works — atualização recupera versões divergentes sem revarredura

Data: 2026-11-17T16:04:56.097216-03:00
Projeto: /home/davidwp/smart-folder-local-only
Ambiente: /home/davidwp/documenta-works-teste/ambiente; runtime 0.6.15-qswj7fvn com patches locais.
Evolui [[2026-11-17-155516-codex-documenta-cinco-versoes-revarredura]].

## Problema e correção
Confirmado: Atualizar busca consulta Changes e chama preparo automático, mas não conciliava versões divergentes observadas pelo preparo quando ausentes dos eventos consumidos. A causa externa de o feed não trazer esses eventos reais permanece não confirmada; o teste simula ausência de evento de modo controlado.
SemanticContext agora reporta IDs que efetivamente falharam por stale_inventory, inclusive no checkpoint de orçamento. AuthorizedSearch.prepare_context_index detecta esses casos, atualiza somente metadados desses documentos com _refresh_document_metadata, e tenta preparar novamente uma vez. Não faz varredura global e não valida automaticamente documentos com falha de acesso. Apenas reconcilia os IDs observados, com limite de 100 e orçamento de 90s.
Atualização sob lock de sync: verifica identidade/contexto, acesso e cadeia ao vivo, caminho e pai compatíveis com grafo, versão/MIME e nova validação sem cache antes de publicar. Preserva relacionamentos e tokens de Changes, atualiza os metadados do documento em files e driveChanges.nodes de forma coerente, publica candidate e inventário por escrita atômica. Falha ou sincronização ativa preserva inventário; nenhuma invenção de versão e nenhuma alteração no Drive. Documento mudando novamente no retry fica pendente, sem repetição ilimitada. Texto da interface orienta Atualizar busca para versões pendentes e explica revarredura completa como alternativa.

## Validação
Novos testes test_pending_metadata_refresh.py: atualização sem evento, documento com parents omitido, preservação do cursor/grafo e da versão após próxima atualização incremental, bloqueio de movimento fora da seleção, mudança durante o retry, erro de rede e sync ativo. Reproduzidas três falhas antes da mudança; depois 76 testes das áreas afetadas passaram. Suíte completa: 848 passed in 53.75s. Ruff aprovado. Contra runtime instalado: 71 passed in 4.74s.
Aplicados somente blocos correspondentes em search.py e semantic_context.py e texto da setup_page.py, preservando diferenças de outros patches. Backup: /home/davidwp/documenta-works-teste/backup-atualizar-busca-20261117-160342. Sem nova versão ou ZIP. Código-fonte e runtime diferem do instalador original.

## Estado e limites
A revarredura iniciada no aplicativo terminou enquanto trabalhávamos; preparo existente continua ativo em outro processo. Última consulta de checkpoint: 634 documentos da versão atual preparados e 8 pendentes (novo inventário tem 642 elegíveis), semantic lock ocupado. Não iniciar preparo concorrente nem afirmar que todos estão prontos. Não houve nova escrita no inventário/índice pela nossa validação real nesta etapa; testes de escrita usaram diretórios temporários. Usuário deve aguardar operação atual terminar, reiniciar processo para carregar patch e usar Atualizar busca. Não foi feita interação visual no navegador ou conversa Kiro de ponta a ponta.
