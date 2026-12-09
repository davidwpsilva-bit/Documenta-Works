# Atualização incremental e preparo unificado

Autorização: usuário pediu implementar o fluxo discutido: primeira coleta completa, depois somente mudanças do Drive e novos/alterados embeddings; não percorrer pasta inteira sempre.

A coleta inicial captura marcador antes de ler pastas. Inventário e marcador são promovidos juntos, vinculados a conta e escopo. Atualizações consultam Changes API; itens excluídos/sem acesso saem, itens novos/alterados são atualizados. Alterações de pasta podem exigir leitura da subárvore afetada para descobrir descendentes que não tiveram evento próprio. Falha de paginação preserva snapshot e cursor anteriores. Instalação antiga sem marcador precisa estabelecer baseline uma vez. Não afirmar completa uma atualização com lacunas.

Após inventário completo, UI inicia preparo semântico no mesmo fluxo. Índice cifrado compara versões do inventário; documentos iguais reutilizam vetores, novos/alterados são lidos e embutidos em lotes; removidos são expurgados. Retomada preserva checkpoints. Pesquisa continua revalidando acesso/versão/hash ao ler fontes atuais. Falhas não geram loop infinito; progresso permanece visível.

Escolha de implementação: registro de mudanças em vez de varredura recorrente, com busca localizada para mudanças estruturais. Não há cron/polling automático nesta entrega; atualização explícita pelo usuário. Testes sintéticos, sem chamadas reais Google ou prompts pagos. Atualizar instalador e ambiente isolado; não encerrar processos em uso.

Referência: https://developers.google.com/workspace/drive/api/guides/manage-changes .
