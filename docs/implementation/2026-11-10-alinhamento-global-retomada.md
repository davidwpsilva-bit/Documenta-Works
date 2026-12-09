# Documenta Works — alinhamento de instalação global e retomada

Data: 2026-11-10T11:28:15.588152-03:00
Projeto: /home/davidwp/smart-folder-local-only

## Requisito confirmado pelo usuário

Instalador deve instalar agente Documenta Works e ferramenta local de Drive/MCP; utilizável por Codex, Claude e Kiro, globalmente para o usuário, sem depender de projeto dedicado. Cada pessoa mantém acessos próprios. Usuário pediu nesta rodada alinhamento, explicação de comportamento após desligar e recomendação de persistência/retomada. Não realizar alteração de configurações globais nesta investigação.

## Observado no código 0.2.13

paths.py/config.py: config.json e dados por conta/raiz são persistentes em diretórios de usuário. sync.py promove coleta completa para inventory_latest.json com escrita atômica; candidato incompleto não substitui inventário válido. vault.py usa cofre nativo, sem plaintextfallback. oauth.py renova credenciais expiradas quando possível; falha exige reconexão. mcp_server.py serve stdio, iniciado pelo aplicativo cliente. browser_setup.py oferece restore de conexão existente e servidor de tela temporário (URL/porta variáveis).

assistants.py ainda exporta workspaces dedicados, e Kiro também é configurado em workspace próprio. Portanto o requisito de instalação GLOBAL do agente/MCP não está cumprido só porque runtime e inventário estão em diretórios de usuário. Agente nativo e MCP são componentes distintos e exigem adaptador por IA. Disponibilidade pode ser limitada por política/projeto da IA.

## Direção recomendada, ainda não implementada

Uma instalação do runtime/conector por usuário e ambiente; agente/instruções e registro MCP no escopo global de usuário de cada IA instalada, com merge/backups e preservação de entradas pessoais. Detectar Windows/WSL e usar caminhos/cofre no mesmo ambiente do cliente. Não converter automaticamente configurações nem copiar tokens entre sistemas. Configuração global não concede permissão sobre outra pasta/conta.

Após desligar, processos/UI param, arquivos/cofre permanecem. Ao abrir IA, cliente inicia/reconecta MCP; atalho persistente Abrir Documenta Works abre página nova, lê estado salvo, valida conexão e mostra última coleta. Botões Atualizar inventário, Reconectar Google, Abrir IA e Diagnóstico são proposta de experiência. Não reinstalar nem iniciar nova varredura por abrir a tela. Nova autenticação só se autorização/credencial não puder ser reutilizada/renovada. Link efêmero127.0.0.1 não é atalho permanente.

JSON persistente é suficiente para configuração estruturada e inventário atual (já existente); CSV só exportação para planilha. Credenciais permanecem no cofre, fora de JSON/CSV. SQLite pode ser considerado por necessidade de escala/concor­rência, sem necessidade de migração agora. Contexto temporário documenta-works-setup.json da0.2.12 é consumido no preenchimento inicial e não substitui config.json/inventário persistentes. Reinício não depende de restaurar esse contexto.

## Referências consultadas

Código: src/documenta_works/paths.py, config.py, vault.py, oauth.py, sync.py, mcp_server.py, assistants.py, browser_setup.py e scripts/bootstrap_install.py.

[Codex MCP global/config.toml](https://learn.chatgpt.com/docs/extend/mcp): padrão ~/.codex/config.toml, projeto opcional. [Claude Code escopo usuário](https://code.claude.com/docs/en/mcp#user-scope): ~/.claude.json/user scope. [Kiro MCP usuário](https://kiro.dev/docs/mcp/configuration/): ~/.kiro/settings/mcp.json global. Esses locais são de MCP, não provam instalação de agentes nativos nomeados nem homologação em cada versão. Claude Code e Claude Desktop têm integrações distintas.

Validação desta rodada: inspeção somente leitura e documentação oficial; sem testes novos nem instalação/globalconfig alterada. Próximo passo: implementar e testar os adaptadores globais e o atalho de retomada conforme o requisito, preservando as integrações pessoais existentes. Não anunciar esses itens como já entregues.
