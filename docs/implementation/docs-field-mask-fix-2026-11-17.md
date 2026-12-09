# Correção de leitura compacta Google Docs

2026-11-17, America/Sao_Paulo. Ambiente teste 0.6.15-qswj7fvn com patch local; fonte 0.6.16 recebe mesma correção.
Diagnóstico read-only de pendentes: 13 respostas HTTP 400 INVALID_ARGUMENT de docs.googleapis.com; mensagem sanitizada: Field mask may not contain legacy text-level Document resource fields while requesting tabs content. Consulta completa ultrapassa limite e fallback misturava body legado e tabs com includeTabsContent=true.
Correção: remover body no nível Document da máscara compacta, mantendo tabs. Nenhuma autorização ou filtro de escopo alterado. Backup do módulo instalado em /home/davidwp/documenta-works-teste/backup-docs-fieldmask/document_content.py. ZIP não regerado nesta etapa.
Teste reproduziu falha antes e passou depois; 40 testes de conteúdo/integração aprovados; suíte completa 819 passed in 64.53s; Ruff aprovado. Indexação real recuperou documentos antes bloqueados, sem imprimir conteúdo. Demais erros de ancestralidade e versões divergentes são independentes.
Referências: https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/get e https://developers.google.com/workspace/docs/api/how-tos/field-masks
