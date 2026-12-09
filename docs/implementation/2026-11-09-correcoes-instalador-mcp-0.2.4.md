# Correções do instalador Documenta Works 0.2.4

Data: 09/11/2026, America/Sao_Paulo. Projeto: `/home/davidwp/smart-folder-local-only`.

Evolução da revisão `2026-11-09-revisao-teste-mcp-0.2.3.md`. Implementados os três pontos aprovados; nenhuma configuração pessoal de IA foi alterada nesta execução.

## Implementado

- `prepare_runtime` isola venv/pip/smoke test. Em exceção ou cancelamento tratável, remove somente o diretório recém-criado, após verificar caminho e marcador. Não percorre/remedia runtimes órfãos de outras execuções. Limpeza impedida gera aviso sem ocultar a falha de preparação.
- Saídas: `0` componentes/integrações preparados, `2` componentes prontos com integração pendente, `1` falha, `130` cancelamento. `auto-install` não anuncia MCP configurado quando não preparou nenhum workspace. O instalador mantém o estado pendente mesmo quando o primeiro setup termina com sucesso.
- Ruff fixado em `0.15.0` nos extras de desenvolvimento e exigido na configuração raiz. Regras explícitas `E4`, `E7`, `E9`, `F`. Removidos imports de testes sem uso, substituídas duas atribuições lambda e formatados trechos legados com múltiplas instruções por linha. Reexports de compatibilidade mantidos explicitamente. Não foram retirados tratamentos fail-closed para satisfazer lint.

## Evidência automatizada

- Regressão completa: **272 passed in 14.21s**, em `pytest-0.2.4.txt`.
- Lint: `ruff check src tests scripts/bootstrap_install.py tools/build_agent_release.py tools/build_installer_bundle.py`, Ruff 0.15.0, exit 0, `ruff-0.2.4.txt`.
- `bash -n scripts/install.sh`: exit 0.
- Rotas Linux/Windows com mocks: falha e interrupção na preparação, falha de smoke test, falha da limpeza preservando o erro original, preservação do runtime anterior e diretório de terceiros, primeira configuração, atualização, mesma versão e saída pendente. Isso não homologa Windows nativo.

## Execução real isolada em WSL2

Artefatos em `artefatos-mcp-0.2.4/`; comandos reproduzíveis em `verify_installer_local.py`; resultados em `results.json`. Cada processo recebeu HOME temporário com espaços/acentos e ambiente restrito, sem credenciais herdadas. Pip usou PyPI público em venv própria.

| Caso | Resultado observado |
|---|---|
| Baseline 0.2.3 real | Venv, pip, lançador e registro criados; assistente cancelado antes do login, exit 130. |
| Atualização real 0.2.3 → 0.2.4 | Exit 0; hashes da configuração e inventário sintéticos preservados; runtime anterior retido e registrado. |
| Mesma versão 0.2.4 | Exit 0; sem reinstalação pip; hashes do lançador, registro, contexto e inventário inalterados. |
| Kiro incompatível | PATH restrito a `/usr/bin:/bin`, Kiro 2.2.1; exit 2 e mensagem de integração pendente; arquivos anteriores preservados. |
| Pip indisponível | Instalação anterior sintética; falha real de pip por proxy loopback indisponível. Exit 1, nenhum runtime novo órfão; registro e lançador anteriores preservados. |
| MCP stdio instalado | Inicialização e descoberta das três ferramentas confirmadas, sem invocar modelo ou consultar Drive. |

O PATH do caso de sucesso encontrou Kiro 2.20.1 em `~/.local/bin`; a versão antiga não foi aprovada nem atualizada. Codex presente gerou configuração; Claude Code não está instalado nesta máquina. Sua rota continua coberta com mocks, sem sessão real.

## Entrega

Pacote: `dist/documenta-works-installer-0.2.4.zip`.

SHA256: `20283549ec50e04037363585c89b08d7e185f0d3f8d14260e125a9258f6725ea`.

Nove hashes internos conferidos. Wheel construído: `dist/agent-0.2.4/documenta_works-0.2.4-py3-none-any.whl`.

## Limites e pendências

Windows nativo, OAuth/cofre e sessões autenticadas dos provedores permanecem sem homologação. Os testes não consumiram sessão paga, não leram documentos reais nem alteraram Drive ou AWS. O pacote não foi publicado nem assinado corporativamente.

Encerramento forçado pelo SO durante preparação pode deixar runtime/lock; a curta ativação de lançador e registro continua sendo duas substituições, sem transação multiparquivo. Runtime válido cuja ativação falha é preservado para revisão; a limpeza automática aplica-se somente à preparação incompleta. Processos MCP já iniciados devem ser reiniciados após atualizar.

Próximo passo: a TI pode repetir a homologação com o pacote 0.2.4 e depois validar OAuth/cofre e Windows nativo com conta e pasta autorizadas.
