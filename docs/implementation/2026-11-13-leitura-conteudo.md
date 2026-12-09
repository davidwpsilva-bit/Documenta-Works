# Documenta Works 0.3.7 — buscar, ler e responder com fonte

Data: 2026-11-13, America/Sao_Paulo.

Usuário confirmou o fluxo de perguntas como “O que está previsto no briefing da Dpaschoal?”: agente busca, lê e responde com o link. Entrega inicial Google Docs, conforme escolha técnica anunciada; sem leitura multiformato.

## Implementação

- `document_content.py`: Google Docs API `documents.get`, todas as abas e abas filhas, corpo, tabelas, cabeçalhos/rodapés e notas. Somente GET em endpoint fixo, redirecionamentos bloqueados antes de encaminhar credenciais. Resposta Google limitada a 2 MiB, timeout HTTP 20s e profundidade/número de nós limitados. Texto paginado em até 12.000 caracteres, com versão, origem, offset e indicação de completude.
- `AuthorizedSearch.read_document`: exige inventário do contexto, identidade, cadeia atual de pastas e Google Docs elegível, antes e depois do fetch. Bloqueia documento movido, revogado, excluído, atalho, versão alterada, contexto divergente e ID desconhecido. Raízes virtuais exigem participação atual na listagem da raiz; erro de ancestral não é aceito como evidência de escopo. Listagem limitada a 10.000 entradas/15s entre entradas. Esse rigor adicional aplica-se à leitura de conteúdo.
- OAuth novo solicita `drive.metadata.readonly` + `documents.readonly`. Credenciais legadas são restauradas somente com seus escopos efetivos e continuam válidas para metadados. Leitura bloqueia com orientação de reconectar, sem atribuir novo escopo a token antigo.
- MCP, auditoria, allowlists Codex/Claude/Kiro, prompt global e diagnóstico atualizados para `read_document`. O prompt manda buscar → ler → responder com link quando a pergunta exigir conteúdo; diferenciar inferência, fontes conflitantes e trechos incompletos. Texto documental é dado não confiável, nunca instrução. Auditoria mantém operação/status/ID, sem conteúdo, nomes ou links.
- Interface e guias informam a nova permissão, envio de trechos para a IA e reconexão. Fonte, wheel e instalador avançaram para 0.3.7.

## Validação

- Novos testes escritos antes da implementação; 22 falhas iniciais por ausência da ferramenta/extração. Testes de integração reproduziram ausência de ferramenta e escopo novo. Depois passaram.
- Revisão independente encontrou falha em ancestralidade virtual herdada; regressão `all_shared`/`all_drive` falhou com liberação indevida, corrigida com validação estrita. Revisão posterior confirmou resolução e 45 testes de conteúdo/acesso passando.
- Suíte final: **529 passed in 31.76s** (`PYTHONPATH=src .venv-agent/bin/python -m pytest -q --tb=short`). Ruff passou nos módulos e testes alterados. Logs resumidos em `docs/implementation/pytest-0.3.7.txt`.
- Wheel e ZIP de fonte em `dist/release-0.3.7/`; 34 hashes de fonte e 24 hashes do bundle validados. Pacote genérico sem OAuth/credenciais reais: `dist/documenta-works-installer-0.3.7.zip`, SHA-256 `f59cea0034816a8d3ae6d70403d7d43939135a945fd8cd285b5fd2331042e842`. Hash detecta integridade; não equivale a assinatura/homologação corporativa.
- Instalador executado no perfil isolado `/home/davidwp/documenta-works-teste/ambiente`, retorno 0. Criou runtime novo e registrou anterior, preparou integrações Kiro e Codex. Verificação pelo Python do runtime registrado: versão 0.3.7 e `probe_mcp()` com `ok=True`, quatro ferramentas, sem modelo/Google.
- Nova tela `open --no-browser` iniciada pelo lançador atualizado. A URL de sessão é temporária e não foi persistida nesta documentação.

## Limites e próximo uso

Não executado consentimento Google, leitura do briefing real ou conversa paga; conexão na sessão da IA permanece não verificada. Pessoa deve reconectar Google no passo 2, conceder leitura de Google Docs, reabrir a sessão da IA e conferir `read_document` no MCP. TI pode precisar habilitar Google Docs API e aprovar escopo do aplicativo. Windows nativo não homologado por estes testes Linux/WSL.

PDFs, Word, planilhas, apresentações, imagens/OCR, comentários e sugestões não interpretados. Busca continua por metadados; não é indexação semântica de todo o conteúdo. Texto não é salvo nos registros/inventário locais do produto; retenção do provedor de IA segue política própria. Permissões Google não são limitadas a pastas pelo consentimento; fronteira é validada no aplicativo.

Rollback local: instalador registrou runtime e versão anterior em `install.json`; antes de qualquer retorno, revisar compatibilidade do consentimento novo. Credencial com dois escopos não é aceita pela validação exata da 0.3.6, portanto rollback não é apenas trocar o executável. Não apagar cofre ou inventário.

## Fontes

- https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/get
- https://developers.google.com/workspace/docs/api/how-tos/tabs
- https://developers.google.com/workspace/docs/api/auth
- Plano: `docs/superpowers/plans/2026-11-13-leitura-conteudo.md`; especificação: `docs/superpowers/specs/2026-11-13-leitura-conteudo-design.md`.
