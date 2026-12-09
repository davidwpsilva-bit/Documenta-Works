# Documenta Works 0.3.4 — presença da integração e correção da abertura

Data: 2026-11-11, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.

## Pedido e evidências

O usuário relatou teste aparentemente bem-sucedido da 0.3.3 em WSL temporário e ausência de indicador do agente/MCP no Codex. Relatou também `unrecognized arguments: --resume` ao abrir a tela pelo instalador. Esses resultados do teste externo são relato fornecido, não execução reproduzida naquela instalação temporária.

Confirmado na fonte: `bootstrap_install.launch_web` envia `setup-web --resume`; `cli.main` não declarava esse argumento no subcomando. `browser_setup.main` já aceitava a opção. O teste novo reproduziu SystemExit 2 antes da correção. O teste antigo somente verificava argumentos de subprocesso simulado e não atravessava o parser CLI real.

Consulta somente leitura ao perfil WSL desta sessão: nenhuma integração própria verificável nem arquivo de agente encontrado para Codex, Claude Code ou Kiro. Isso se limita ao perfil consultado; não comprova ausência em outros ambientes, perfis, Windows ou na instalação temporária relatada. Nenhuma configuração pessoal foi alterada.

## Alterações

- `cli.py`: aceita e encaminha `setup-web --resume`, mantendo contexto e --no-browser.
- `global_integration.py`: resumo da presença com verificação dos arquivos próprios, registro global, runtime e estado do último probe correspondente à mesma entrada. Não retorna configuração inteira nem argumentos do MCP.
- `browser_setup.py`: conserva último resultado stdio por IA com horário, invalida falha e expõe resumo local de Codex/Claude/Kiro sem sondagem contínua ou OAuth.
- `setup_page.py`: indicador no cabeçalho abre diagnóstico do passo 1. Detalhes mostram ambiente/perfil, arquivos, último teste local, orientações e comando copiável. Conexão na sessão da IA permanece explicitamente não confirmada.
- Versão 0.3.4, guia de ajuda e instruções atualizados. Não cria selo dentro do aplicativo da IA nem instala skill/plugin adicional.

## Verificação na IA

Codex: `codex mcp list` lista configuração e `/mcp` na TUI mostra os servidores da sessão. Arquivo TOML de agente personalizado não comprova sua descoberta por uma sessão já aberta. Fontes oficiais consultadas: [MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) e [agentes personalizados](https://learn.chatgpt.com/docs/agent-configuration/subagents).

Claude Code: `claude mcp list`, `/mcp` e `/agents`, conforme [MCP](https://code.claude.com/docs/en/mcp) e [subagentes](https://code.claude.com/docs/en/sub-agents). Kiro: selecionar perfil e confirmar ferramentas na própria IA; sem inventar um comando de descoberta não homologado.

## Validação

- **461 passed in 20.52s** na suíte completa. Ruff: **All checks passed**.
- Testes RED→GREEN: parser --resume, presença ausente/instalada, invalidação após remover registro, ausência de conteúdo secreto da configuração e falha do probe apagando resultado positivo anterior. Teste atravessa argumentos gerados pelo instalador e o parser real do produto.
- Chromium + servidor HTTP/CSP com dados sintéticos: indicador abre detalhes, confirmação da sessão continua pendente, fluxo de configuração e múltiplas pastas passou, sem erros JS ou overflow mobile. Capturas desktop/mobile inspecionadas.
- Revisão independente do código: nenhum achado acionável no escopo de parser, propriedade de arquivos/perfil, cache, vazamento e afirmações de conexão. A revisão não executou testes; os resultados acima são da execução principal.
- Wheel comparado byte a byte à fonte. Em subprocesso com caminhos isolados, o wheel abriu e encerrou o servidor real com `setup-web --resume --no-browser`. MCP stdio inicializou as três ferramentas de leitura, sem consultar Google ou chamar modelo pela IA cliente.
- CRC e 24 hashes internos conferidos. Oito ZIPs anteriores de 0.3.0 a 0.3.3 mantiveram hashes.

## Artefatos e limites

- Entrega: `dist/documenta-works-entrega-0.3.4.zip` — SHA-256 `c5bf1eeca1c7cf5dc8553bd37358ad9e798f82bc6228297203116e1d3aa5bd2f`.
- Instalador: `dist/documenta-works-installer-0.3.4.zip` — SHA-256 `a6b484795ed4d0104362176098afb6894767cc702c4308cae399145c5b01c1a7`.

Pacotes genéricos sem cliente OAuth corporativo, credenciais ou dados pessoais. Instalação pessoal e Chrome do usuário não foram alterados. Windows nativo, login Google, prova de gravação/leitura no cofre e sessão real conectada no Codex/Claude/Kiro não foram homologados por estes testes sintéticos. Reconhecimento do backend do cofre permanece distinto de prova de armazenamento.
