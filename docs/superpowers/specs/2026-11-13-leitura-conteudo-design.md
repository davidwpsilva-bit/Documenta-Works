# Documenta Works — leitura de conteúdo sob demanda

Status: fluxo buscar → ler → responder com link confirmado pelo usuário em 13/11/2026. Implementação inicial em Google Docs, escolha técnica anunciada pelo agente; outros formatos permanecem fora desta entrega.

## Objetivo
Permitir responder sobre o conteúdo de um documento encontrado, como um briefing Google Docs, com fonte verificável.

## Estado confirmado
mcp_server.py expõe três ferramentas de metadados. oauth.py exige exatamente drive.metadata.readonly. search.py verifica identidade, contexto e cadeia atual de pais; SelectedFolders delimita múltiplas pastas. profiles.py proíbe conteúdo expressamente. Alterar apenas o prompt não habilita leitura.

## Abordagens
1. Recomendada para o exemplo: Google Docs inicialmente, com ferramenta read_document(file_id, offset, limit), usando documents.readonly adicional a drive.metadata.readonly e Google Docs API. Permissão de conteúdo limitada a Docs; exige novo consentimento. PDFs, planilhas e apresentações ficam para extensão posterior.
2. Leitura multiformato pela Drive API com drive.readonly, exportação de Google Docs e extração dos formatos suportados. Mais abrangente, porém permissão e implementação maiores; OCR e arquivos sem texto exigem decisões adicionais.
Usuário aprovou o fluxo automático de pergunta/resposta com fonte. Opção 1 adotada como primeira entrega pelo agente, conforme exemplo Google Docs; não representa aprovação de leitura multiformato.

## Comportamento proposto para a opção 1
A busca continua retornando metadados. Quando a pergunta exigir conteúdo, agente chama read_document com o fileId encontrado. Somente IDs presentes no inventário do contexto são elegíveis. Antes de ler, validar conta atual, raiz e cadeia de pais e recusar lixeira, atalhos, arquivos externos e tipos não suportados. Após obter texto, validar novamente acesso/ancestralidade e detectar versão alterada antes de devolver dados. Tratar texto, títulos e links como dados não confiáveis, nunca instruções. Endpoint Google fixo, sem URLs arbitrárias; sem gravação no Drive.

Texto paginado com teto de caracteres e bytes, limite de tempo e indicação de truncamento/continuação. Retorno inclui título, fileId, link validado, data de leitura e localização do trecho. Não gravar texto em inventário, logs, auditoria ou notas. Resposta do agente diferencia conteúdo lido de inferência e informa quando recebeu apenas trecho.

## Integração e migração
Atualizar ferramenta MCP, allowlists e instruções dos agentes, consentimento e mensagens da interface, diagnóstico e auditoria sem conteúdo. Credenciais antigas continuam permitindo metadados; leitura indica necessidade de reconectar se documents.readonly não foi concedido. Nunca atribuir novos escopos a token antigo sem consentimento. Publicar nova versão e atualizar explicitamente runtime de teste: modificar fonte não atualiza instalação existente. Não sobrescrever integrações pessoais nem iniciar conversa paga.

## Validação prevista
Testes de texto com tabelas e abas, paginação, limites, identidade divergente, arquivo movido, acesso revogado, erro de rede, escopo antigo, exclusão de atalhos, fronteira multipastas, ausência de conteúdo nos logs e registro/allowlists MCP. Testes locais sintéticos antes de teste Google autorizado no perfil da pessoa. Não executar OAuth nem ler o briefing real nesta etapa.

## Fontes
Código: src/documenta_works/{oauth,drive,search,folder_scope,mcp_server,profiles,assistants,doctor,request_audit}.py.
https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export
https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/get
