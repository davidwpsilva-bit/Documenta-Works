# Documenta Works 0.3.8 — busca por contexto interno

Data: 2026-11-13, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.
Evolui a leitura sob demanda da 0.3.7. Pedido: achar documentos pelo assunto do conteúdo, sem exigir que esteja no título.

## Implementação

`search_context(query, client='', limit=5)` usa `fullText contains` no Drive para obter somente IDs. Intersecta com Google Docs do inventário da conta/escopo, lê conteúdo atual por Google Docs API e seleciona trecho com coincidência no corpo inteiro, inclusive depois de 12.000 caracteres. Resultado inclui título/link, versão, data da leitura, offset e posições dos termos. `read_document` aprofunda com controle de versão.

São removidas palavras funcionais das perguntas em português; a IA é orientada a usar palavras-chave e reformular sinônimos em consultas separadas. É busca lexical contextual, sem embeddings e sem índice persistente de texto. `fullText` também pode coincidir em metadados; candidatos sem todos os termos no texto atual não são retornados como evidência documental.

Identidade, raízes, cadeia atual de pais e versão são verificadas na leitura e novamente antes da entrega do conjunto. Cliente exige caminho atual exato normalizado ou alias confirmado da pasta correta. Renomeação ou movimento para outro cliente não preservam associação por nomes antigos. Candidatos externos não são lidos ou expostos em IDs/nomes/contagens.

Limites: query até300 caracteres e12termos, limite1–10 resultados, 3páginas Drive/100IDs, 10leituras e45s entre operações. Timeouts HTTP são separados, portanto não é prazo total rígido. Google Docs mantém teto2MiB por resposta e extração limitada em profundidade/nós. Limites, índice Google incompleto, inventário parcial e candidatos não verificáveis marcam `partial`. Ausência de resultado não comprova inexistência. Documentos novos fora do inventário exigem nova coleta.

MCP, auditoria sem texto/query, allowlists, prompt e diagnóstico agora expõem cinco ferramentas. Kiro recebeu timeout120000ms; Codex já tinha120s. O instalador e o pacote avançaram para0.3.8. Nenhum escopo OAuth novo: mantém metadadosDrive + documents.readonly da0.3.7. Não há aumento automático de privilégio em errosGoogle.

## Validação inicial

- 12 testes iniciais falharam por ausência da ferramenta; passaram após implementação. Testes de integração confirmaram falha de descoberta MCP e cliente renomeado antes das correções. Regressão de orçamento expirado falhou antes da correção de ordem das verificações.
- Suíte completa: **560 passed in59.27s**; ruff passou nos módulos e testes alterados. Log em `docs/implementation/pytest-0.3.8.txt`.
- Build local:36 módulos da wheel idênticos à fonte,24 hashes internos válidos, ZIP íntegro. Artefato: `dist/documenta-works-installer-0.3.8.zip`; SHA256 em `dist/SHA256SUMS-0.3.8`.

## Limitações

Somente Google Docs nesta entrega. Sem PDFs/Word/planilhas/apresentações/OCR. ÍndiceGoogle pode ter atraso e não equivale a similaridade semântica; sinônimos dependem de reformulação. Texto passa em memória para a IA, sem gravação em inventário/auditoria do conector; retenção da IA segue política própria. Google real e Windows nativo não homologados por testes sintéticos.

## Fontes

- https://developers.google.com/workspace/drive/api/guides/search-files
- https://developers.google.com/workspace/drive/api/guides/ref-search-terms
- Spec/plano: `docs/superpowers/specs/2026-11-13-busca-contexto-design.md`, `docs/superpowers/plans/2026-11-13-busca-contexto.md`.

## Revisão independente

Revisão identificou filtro de cliente inválido, título de aba contado como conteúdo, pertencimento ao inventário durante alteração, propagação do orçamento e alias revogado durante leitura. Todos foram reproduzidos em regressões vermelhas e corrigidos. ContextVar isola deadline por chamada; novas operações/autorizações/HTTP não começam após expiração. Spans elegíveis separam texto real de marcadores de aba mantendo offsets. Inventário e aliases são recarregados antes da entrega. Revisão final confirmou 31 testes de contexto e nenhuma falha restante identificada no escopo. Google real não foi consultado.

Artefato final: SHA256 fc2d5f03d50389114b8c807d61e95fbde4c90fc30c89462cc3a1d11e33c41aeb. Builds anteriores à correção preservados em dist/backup-context-038-*.

## Atualização do perfil de teste

Instalador0.3.8 executado em /home/davidwp/documenta-works-teste/ambiente, retorno0; versão anterior0.3.7 registrada/preservada e integrações locais de Codex/Kiro preparadas. Verificação pelo Python do runtime registrado em install.json: versão0.3.8 e probe_mcp ok=True, cinco ferramentas descobertas, sem chamar Google ou modelo. Arquivos pessoais do perfil principal não foram alterados. Consentimento Google real e conexão da ferramenta na sessão da IA seguem pendentes; reabra a IA no perfil de teste e confirme search_context no MCP. Quem ainda não concedeu documents.readonly precisa reconectar Google; nenhum novo escopo além da0.3.7 foi adicionado.

Rollback de código: runtime0.3.7 anterior permanece disponível e usa os mesmos escopos. Para qualquer restauração, use recibos/backups do instalador e preserve cofre/inventário; não sobrescreva runtime ativo ou integrações pessoais manualmente.
