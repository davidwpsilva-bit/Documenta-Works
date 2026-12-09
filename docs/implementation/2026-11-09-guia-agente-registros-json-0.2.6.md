# Guia de agente e registros JSON — Documenta Works 0.2.6

Data: 09/11/2026, America/Sao_Paulo. Projeto: `/home/davidwp/smart-folder-local-only`.

Implementado o pedido de manter um guia para IA no instalador e registrar solicitações em JSON. `docs/AGENTS-INSTALADOR.md` é copiado para `AGENTS.md` e `CLAUDE.md` na raiz de cada pacote. O build tem teste de presença e hashes; o bootstrap exige os dois arquivos no manifesto de integridade. Perfis gerados recebem a política de registro, sem acrescentar ferramentas de shell.

## Registros

`request_audit.RequestJournal` grava JSON local com UUID, versão, origem, operação, UTC, duração, estado e resultado sanitizado. MCP grava `started` antes de consultar e conclui antes de retornar. Cada chamada tem arquivo próprio e retorna `audit.requestId`. Falha de gravação bloqueia consulta ou retém os resultados com `audit_unavailable`; nenhuma ferramenta pública adicional foi criada.

Entradas de busca, perguntas, respostas, nomes/IDs de clientes, URLs e credenciais não são incluídos nos registros. O resultado tem vocabulário fechado; mensagens brutas de exceção não são copiadas. UUIDs separam solicitações concorrentes. Escrita atômica e recusa de caminhos simbólicos usam as proteções locais existentes.

Para pedidos fora do MCP, `record-request --operation ... --outcome ...` produz autorrelato com `selfReported=true`; a duração nesse caso mede a gravação, não o trabalho original. Antes de instalar, o guia orienta JSON em `registros-agente/` no pacote extraído. Isso depende da execução pelo agente e de suas permissões. Não foram habilitados shell ou ferramentas de escrita no perfil Kiro restrito.

**Limite de cobertura:** MCP registra chamadas de ferramentas, não todas as mensagens do aplicativo de IA. Uma pergunta pode gerar vários JSONs e uma conversa sem ferramenta/comando pode não gerar nenhum. Cobertura obrigatória por mensagem requer hook específico do cliente, não implementado. Rejeições de protocolo anteriores à ferramenta e falhas de disco também não têm garantia de registro. Arquivo `started` após interrupção não significa sucesso. Logs são locais, editáveis pelo usuário, sem retenção ou envio automáticos.

## Evidência

- **292 passed in 13.99s**, `pytest-0.2.6.txt`.
- Ruff 0.15.0 e `bash -n`: exit 0.
- Testes cobrem concorrência (24 registros distintos), recusa de diretório simbólico, ausência de argumentos/erros privados nos logs, bloqueio antes da consulta quando não é possível registrar, retenção de resultados se conclusão falhar, CLI de autorrelato e presença obrigatória dos guias no pacote.
- Atualização real no HOME sintético isolado para 0.2.6: exit 0. MCP stdio instalado expôs as mesmas três ferramentas; três chamadas sem configuração Google geraram três JSONs `access_unverified`. CLI criou um quarto JSON de autorrelato. Argumento sentinela não apareceu nos registros. Sem OAuth, Drive ou modelo.
- Evidências: `artefatos-mcp-0.2.6/results.json`, `synthetic-records.json`, `update.log`, `verify_audit_local.py`.

## Entrega e pendências

`dist/documenta-works-installer-0.2.6.zip`, SHA256 `5715ffd7a60f17ecc5ea8292ae79a90f337bb1e6c4d9f76668aa8c2f5f355b02`; 12 hashes internos verificados, sem caches Python no ZIP. O ajuste final do guia apenas esclarece a duração do autorrelato.

Registros: Linux/WSL em `~/.local/state/documenta-works/requests/AAAA-MM-DD/UUID.json`; Windows em `%USERPROFILE%/AppData/Local/DocumentaWorks/logs/requests/AAAA-MM-DD/UUID.json`.

Windows nativo, OAuth/cofre e sessões reais dos provedores continuam pendentes. A TI precisa definir retenção/permissões e homologar as máquinas alvo. Pacote não publicado nem assinado corporativamente; configurações pessoais não foram alteradas nesta etapa.
