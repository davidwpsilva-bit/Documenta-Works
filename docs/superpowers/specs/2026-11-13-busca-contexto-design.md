# Busca de contexto — Documenta Works 0.3.8

Pedido: implementar a busca pelo assunto presente dentro do documento, além do fluxo buscar → ler → responder com link já confirmado.

## Abordagem
Usar `fullText contains` do Google Drive para descobrir IDs, intersectar com o inventário autorizado, ler Google Docs com a validação estrita da 0.3.7 e selecionar trechos por termos no texto completo. Ferramenta `search_context(query, client='', limit=5)`. Agente transforma pergunta em palavras-chave e reformula sinônimos por consultas distintas quando necessário. Busca lexical contextual, sem prometer embeddings/similaridade semântica.

Alternativa considerada: indexação local com embeddings, mais adequada a similaridade semântica, mas exigiria persistir conteúdo/vetores, serviço ou modelo de embeddings e novas decisões de retenção. Nesta entrega, preservar conteúdo apenas em memória e reaproveitar Google Docs/Drive e consentimentos da 0.3.7.

## Contrato
- Conteúdo atual prevalece sobre índice remoto: resultados só por coincidência confirmada no texto lido, nunca só título/descrição.
- Somente IDs no inventário da conta/raiz; filtro opcional de cliente por nome exato normalizado/alias confirmado, sem inferir equivalência.
- Escopo e versão verificados antes/depois da leitura e antes da entrega do conjunto. Nenhum nome, ID, contagem ou snippet de candidato externo é exposto.
- Até 300 caracteres e 12 termos de consulta; até 3 páginas Drive de 100 IDs, 10 leituras e 45s entre operações por consulta. Limites de leitura Google Docs permanecem 2 MiB e profundidade limitada. Operações HTTP têm timeout próprio, não prazo total rígido.
- Trecho de até 1.200 caracteres, posições dos termos e versão para aprofundar com read_document. Procurar no texto inteiro, inclusive após os primeiros 12.000 caracteres.
- Informar cobertura parcial para limites, páginas remanescentes, índice Google incompleto, arquivos não verificáveis ou inventário parcial. Zero resultados não comprova inexistência.
- Consulta não grava índice, texto, pergunta, trecho ou metadados em auditoria. Somente operação/status/ID operacional.
- Sem novo escopo OAuth: Drive pesquisa metadados/IDs; conteúdo somente com documents.readonly efetivamente concedido. Erros de permissão não provocam aumento automático de escopo.
- Atualizar MCP, agentes/allowlists, diagnósticos, instalador e docs para 0.3.8. Preparar pacote novo e atualizar apenas perfil isolado de teste.

Fontes: https://developers.google.com/workspace/drive/api/guides/search-files e https://developers.google.com/workspace/drive/api/guides/ref-search-terms . Leitura real/índice Google exigem teste posterior autorizado com consentimento; usar somente Google sintético no desenvolvimento.
