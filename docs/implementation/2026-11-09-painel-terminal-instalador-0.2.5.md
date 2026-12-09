# Painel do instalador no terminal — 0.2.5

Data: 09/11/2026, America/Sao_Paulo. Projeto: `/home/davidwp/smart-folder-local-only`.

Implementado painel no próprio terminal, usando apenas a biblioteca padrão Python, antes de instalar dependências. Mostra sete etapas reais, estados, animação de atividade e tempo total. Não apresenta percentual estimado de download ou conclusão.

`scripts/installer_ui.py` cuida da apresentação; `scripts/bootstrap_install.py` informa as etapas e mantém as regras de segurança e atualização. O painel pausa para consentimento, saída das integrações e assistente Google, e restaura o cursor ao terminar ou cancelar. Dependências são instaladas com saída capturada no modo visual; `--no-ui` mantém a saída detalhada. `--demo` não instala, autentica ou acessa o Drive e é identificado como demonstração.

Sem TTY, com `TERM=dumb`, terminal pequeno na inicialização ou console Windows sem suporte VT, usa texto simples. Os wrappers Bash e PowerShell encaminham `--demo` e `--no-ui`. Windows nativo e a ativação VT via WinAPI ainda precisam de homologação.

## Validação

- Suíte completa: **284 passed in 13.67s** (`pytest-0.2.5.txt`).
- Ruff 0.15.0: exit 0 para `src`, `tests`, instalador, painel e ferramentas de build.
- `bash -n scripts/install.sh`: exit 0.
- Testes cobrem TTY simulado, modo texto, tamanho pequeno, pausa para entrada, cancelamento, limpeza de sequências de controle, restauração do cursor, demo sem instalação e sequenciamento real das etapas nas rotas Linux/Windows com mocks.
- Demonstração e atualização **reais em PTY WSL2 90×30**: animação ANSI confirmada, cursor restaurado, saída 0. Atualização 0.2.4 → 0.2.5 no HOME temporário sintético da validação anterior preservou hashes de contexto e inventário. Sem OAuth, Drive, sessão paga ou alteração de configurações pessoais.

Evidências: `artefatos-mcp-0.2.5/results.json`, `01-demo-pty.ansi`, `02-update-pty.ansi` e `verify_terminal_local.py`. O teste real antecedeu apenas o ajuste final de texto que identifica a demonstração no cabeçalho e na mensagem de encerramento; esse ajuste está coberto pela regressão final.

## Usar

Extraia `dist/documenta-works-installer-0.2.5.zip` e execute `bash install.sh` ou `./Install-DocumentaWorks.ps1`. Para visualizar sem instalar: acrescente `--demo`. Para texto simples: `--no-ui`.

SHA256 do ZIP: `924cd3a4932ffdd82932572ceccf3e075e4e9df1c99e2549c7078c98e91687af`. Dez hashes internos verificados; sem caches Python no ZIP.

O pacote continua candidato de desenvolvimento, sem publicação ou assinatura corporativa. Windows nativo, OAuth/cofre e sessões autenticadas dos provedores permanecem pendentes. As limitações da ativação multiparquivo e de encerramento forçado do processo permanecem conforme o guia.
