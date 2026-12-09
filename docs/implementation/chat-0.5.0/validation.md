# Documenta Works 0.5.0 — chat Kiro

Data: 2026-11-13, America/Sao_Paulo.

Chat local no navegador com Kiro CLI 2.20.1/engine v2 via ACP 0.11.1. Busca semântica e releitura autorizada antecedem o envio dos trechos ao provedor. Fontes são links verificados pelo backend. `open` e o atalho existente abrem o chat; `chat-web` também está disponível. Claude e Codex no chat são etapas futuras, nessa ordem; MCP existente permanece disponível.

Validação: 667 testes passaram em 39,87 s; Ruff passou. Playwright sintético confirmou desktop/mobile, ausência de requisições externas, sugestões sem envio automático, fontes, defesa contra HTML e cancelamento. Inspeção visual realizada. Revisão independente identificou e confirmou correções para histórico após troca de configuração e cancelamento/timeout durante busca bloqueada, com quatro regressões. Worker bloqueado pode terminar em background sem publicar resultado; no máximo um por controlador. Enquanto não terminar, novas buscas falham de forma controlada.

Build final e atualização do perfil isolado concluídos. Runtime: /home/davidwp/documenta-works-teste/ambiente/.local/share/documenta-works/runtimes/0.5.0-pcxkexoo. Arquivos de chat instalados comparados byte a byte com o fonte. Smoke do runtime confirmou seis ferramentas MCP e modelo preparado. Página/chat/status retornaram HTTP 200, histórico vazio, Kiro 2.20.1 disponível, sem envio de pergunta. Atalho existente usa o launcher atualizado.

Instalador: dist/documenta-works-installer-0.5.0.zip
SHA256: 5d030dbb2b5647fb61fc064dc0a4e8f7ceb9ee061d41d893b3a82787316f675c

Limitações: não executada conversa real/paga com Kiro nem indexação real de documentos nesta tarefa; login pessoal precisa existir no mesmo ambiente. Homologação Windows nativo pendente. Perfil tools:[] validado pelo CLI, porém conjunto de ferramentas visível ao modelo não foi inspecionado em inferência real. Histórico do Documenta fica em memória; Kiro segue sua política própria. Fechar aba não encerra servidor; botão Interromper cancela o turno. Servidor expira após 12 horas.

Fontes: código src/documenta_works/{chat_controller,kiro_chat,chat_page,browser_setup}.py; tests/test_chat_*.py e test_kiro_chat.py; docs/implementation/chat-0.5.0/results.json; docs/superpowers/specs/2026-11-13-chat-kiro-design.md. Referências ACP/Kiro consultadas no desenho: https://kiro.dev/docs/cli/acp/ e https://agentclientprotocol.com/libraries/python . Auditoria UI usou https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md; sem alegação de conformidade integral.
