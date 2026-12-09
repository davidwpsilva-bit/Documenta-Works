# Documenta Works 0.2.13 — verificar Codex nativo, aplicativo e WSL

Data: 10/11/2026, America/Sao_Paulo. Projeto /home/davidwp/smart-folder-local-only.

## Evidência e causa ainda limitada

Usuário relatou erro de versão do Codex no Windows e pediu verificar também WSL. O fluxo anterior parava em erro do binário nativo e só tentava o aplicativo se não houvesse binário. Não havia descoberta WSL. Defeitos de cobertura confirmados por inspeção e testes red; motivo do exitcode na máquina Windows do usuário ainda não confirmado. Não acessar/registrar URL efêmera da página fornecida.

Confirmação real neste ambiente: `check-codex-wsl-local-0.2.13.json` registra platform=wsl, Python3.12.3, x86_64, Codex0.167.0, exitCode0 e blockers[]. Isso é o WSL do desenvolvedor, não confirmação do Windows/WSL do usuário. `codex --version` direto também retornou0.167.0, com aviso de tentativa de criar aliases de PATH recusada pelo filesystem de leitura; nenhuma remediação/alteração de perfil foi feita.

## Implementado

Codex detection separado em codex_detection.py: tenta versão da CLI resolvida no ambiente atual, valida assinatura codex/codex-cli, tenta pacote do aplicativo mesmo se CLI retornou erro e então diagnostica WSL se estiver no Windows. Captura status e exitCode, sem stdout/stderr do provedor ou caminhos pessoais no diagnóstico. Alternativa nativa válida não inicia WSL.

wsl_probe.py: usa wsl.exe --list --quiet e até4distros já instaladas, ignora Docker Desktop, timeout5s por comando (limite nominal25s). Trata bytes UTF16LE/UTF8 e nomes com espaços. Script shell fixo sem perfis de inicialização busca PATH, .local/bin, .npm-global/bin e nvm, executando só codex --version. Nome da distribuição é argumento separado, não código. Não instala distribuições/IA, não lê auth, não inicia login/modelo e não copia credenciais. Executar consulta pode iniciar uma distro parada. Timeout/erro/lista truncada não significam ausência de Codex.

Se apenas WSL validar, o preflight continua bloqueando o runtime Windows e explica distribuição encontrada e como executar bash install.sh --web na pasta do pacote dentro desse WSL. Nenhuma ponte ou compartilhamento de configuração/cofre ativado implicitamente. Esta versão diagnostica a alternativa, não implementa instalação cruzada automática.

Novo comando `documenta-works check-assistant --assistant codex`: diagnóstico independente de conta/configuração Google. JSON informa plataforma, disponibilidade, modo, versão e alternativas; code1 com WSL encontrado não significa que o MCP Windows esteja pronto. A tela mostra etapa de verificação antes do Google.

## Validação

Cinco falhas red e um teste já aprovado antes de implementar o fallback; testes direcionados depois passaram. Novo comando teve teste red específico. Suite final em pytest-0.2.13.txt: **376 passed in20.80s**. Ruff passou. Cobertos CLI que falha→app válido, WSL exclusivo sem aprovar Windows, UTF16LE, timeout sanitizado, limite4distros/scriptfixo, CLI válida sem iniciar WSL, versão de ferramenta errada rejeitada e diagnóstico anterior ao Google.

Orquestração Windows→WSL foi testada com mocks, não Windows nativo real. A verificação CLI no WSL local foi real, sem sessão paga. Nenhum conteúdo de Drive lido ou modificado; nenhum token de usuário exposto. Wheel offline, bundle/entregaZIP com manifesto e CRC verificados. Hash comprova integridade, não publicador.

## Pendências

Executar0.2.13 e check-assistant no Windows onde ocorreu falha. Confirmar qual modo deseja usar. Se escolher WSL, instalar dentro dele e homologar cofre, Google e MCP nesse ambiente. Scripts que dependem de aliases/login shell, caminhos personalizados, distribuição indisponível ou timeout ainda podem exigir diagnóstico de TI. Não homologar ponte com base em teste de versão. Mudança não resolve por si só a causa do binário Windows retornar erro.

Fontes oficiais: [Microsoft comandos WSL](https://learn.microsoft.com/en-us/windows/wsl/basic-commands), [OpenAI Windows/WSL](https://learn.chatgpt.com/docs/windows/windows-app). Essas fontes sustentam seleção por distribuição e separação de configurações; não comprovam o PC do usuário.
