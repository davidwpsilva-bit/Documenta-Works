# Teste de instalação e atualização — MCP Documenta Works 0.2.3

Data: 2026-11-09, 10:32–10:50 (-03:00)
Projeto: `/home/davidwp/smart-folder-local-only`
Pacote testado: `dist/documenta-works-installer-0.2.3.zip`
Executor: agente Kiro CLI, em ambiente isolado, sem corrigir código (primeira rodada de avaliação).

> Escopo honesto: todos os testes abaixo foram executados em **Linux (WSL2)**. **Não** foram
> executados testes em Windows nativo, **não** houve OAuth real do Google e **não** foram
> iniciadas sessões pagas de Kiro/Codex/Claude. Afirmações sobre Windows e sobre homologação
> de sessão dos provedores permanecem **não verificadas** aqui.

---

## 1. Plataforma e versões

| Item | Valor |
|---|---|
| SO / kernel | Linux WSL2 — `6.6.87.2-microsoft-standard-WSL2` (x86_64) |
| Host | `Dati-104` |
| Python | 3.12.3 (`/usr/bin/python3`) |
| Versão do pacote / `bootstrap_install.VERSION` | 0.2.3 (conferem) |
| Fonte do código testado | árvore `src/documenta_works` (`__version__ = 0.2.3`) e wheel `documenta_works-0.2.3-py3-none-any.whl` do bundle |
| pytest / pytest-asyncio | 9.0.2 / 1.3.0 |
| ruff | 0.17.4 (instalado do PyPI na venv temporária) |
| Deps de runtime | conforme `requirements.lock` do bundle (mcp 1.30.0, cryptography 46.0.3, google-auth 2.62.1, keyring 25.7.0, etc.) |

### Ambiente isolado
- Diretório base temporário **com espaços e acento**: `"/tmp/dw teste acentuação <sufixo>"`.
- HOMEs isolados por cenário, também com espaços/acentos: `HOME isolado`, `HOME atualização`,
  `HOME integrações`, `HOME falha deps`, `HOME downgrade`, `HOME simultâneo`,
  `HOME lançador alterado`.
- Virtualenv temporária própria (`$BASE/venv`), com dependências instaladas **apenas** dela,
  a partir de `--index-url https://pypi.org/simple` (o índice padrão do ambiente é AWS
  CodeArtifact e retornou HTTP 401; o README autoriza o PyPI explícito nesse caso).
- O código 0.2.3 foi resolvido via `PYTHONPATH=src` (a venv temporária **não** tem
  `documenta_works` instalado, garantindo que os testes usam a árvore 0.2.3, não a cópia
  antiga 0.2.1 presente em `.venv-agent`).
- Configurações reais de Kiro/Codex/Claude **não** foram tocadas; detecção controlada por
  um `fakebin` com stubs.

---

## 2. Comandos executados e códigos de saída

Caminhos abreviados: `$BASE` = diretório base temporário; `$V` = `$BASE/venv/bin/python`;
`$EXTRACT` = `$BASE/artefatos/cenario1/extract`.

| # | Comando (essência) | Exit | Resultado |
|---|---|---|---|
| Checksum zip | `sha256sum -c dist/SHA256SUMS-0.2.3` | 0 | `documenta-works-installer-0.2.3.zip: OK` |
| Checksum interno | verificação de `checksums.json` (9 arquivos + wheel único + lock) | 0 | 9/9 OK |
| Cenário 1 | `env -i HOME="$BASE/HOME isolado" PATH=... $V $EXTRACT/bootstrap_install.py` (consent `s`, wizard `c`) | **130** | instalação real + cancelamento do wizard |
| C1 runtime | smoke `create_server()` = 3 tools; launcher → `doctor` | 3 tools OK / doctor exit 1 | runtime funcional; doctor sinaliza kiro incompatível |
| Cenário 2 | reexecução do instalador no mesmo HOME (consent `s`) | **1** | "já instalada", sem pip/login; exit 1 vem do `auto-install` |
| Cenário 3 | instalador 0.2.3 sobre install sintético 0.2.1 (consent `s`) | **1** | update real; preserva config/inventário; exit 1 do `auto-install` |
| Cenário 4A | update com `https_proxy=127.0.0.1:9` (falha real de pip) | **1** | "Instalação não concluída…"; lançador/receipt preservados |
| Cenário 4B | update com prior 99.0.0 | **1** | "downgrade recusado"; sem pip |
| Cenário 4C | `.install.lock` presente | **1** | "Outra instalação está em andamento…"; lock preservado |
| Cenário 4D | launcher on-disk ≠ sha do receipt | **1** | "Lançador pessoal existente ou alterado; preservado." |
| Cenário 5 detect | `detect_assistants()` sob fakebin | — | kiro/codex/claude-code = True |
| Cenário 5 auto-install | `cli auto-install` via runtime instalado, sob fakebin | **0** | 3 integrações preparadas, 0 erros |
| Cenário 5 MCP stdio | handshake MCP real (sem config) | 0 | 3 tools; todas `access_unverified` |
| Cenário 5 fail-closed | MCP com config sintética sem credenciais | 0 | `access_unverified`, sem vazar inventário sintético |
| pytest | `pytest -q` nas suites do agente (PYTHONPATH=src) | **0** | **181 passed** |
| ruff (README) | `ruff check src tests` | **1** | 78 achados de estilo/lint (ver §6) |

---

## 3. Cenários: aprovados / reprovados / bloqueados

| Cenário | Status | Observações |
|---|---|---|
| 1 — Primeira instalação | **APROVADO** | checksums OK; runtime + lançador + receipt criados; cancelamento (130) antes do login Google (passo 4/9); distinto de falha (1) |
| 2 — Mesma versão | **APROVADO** | sem pip, sem setup/OAuth; apenas verifica integrações; receipt/launcher/runtime inalterados |
| 3 — Atualização | **APROVADO** | config + inventário preservados; `previous_runtime`/`previous_version` gravados; runtime anterior retido; sem setup |
| 4 — Falhas | **APROVADO** | deps, downgrade, simultâneo e lançador alterado: lançador/registro e arquivos pessoais preservados (1 observação não-bloqueante, §6) |
| 5 — Integrações | **APROVADO** | Kiro/Codex/Claude Code detectados; Claude Desktop não confundido; arquivos MCP corretos; MCP stdio lista as 3 tools; fail-closed sem Google |

Nenhum cenário reprovado. Nenhum cenário bloqueado no escopo Linux.
Bloqueado **por escopo** (não executado): Windows nativo, OAuth Google real, sessões pagas dos provedores.

---

## 4. O que foi real vs. simulado

**Executado de verdade (sem mock):**
- Verificação de checksums do zip externo e dos 9 arquivos internos.
- Instalador `bootstrap_install.py` completo: criação de virtualenv real e `pip install` real
  do wheel + dependências fixadas, baixadas do PyPI, nos cenários 1 e 3.
- Smoke test real do runtime (`create_server()` com 3 tools) e `doctor` real via lançador.
- Falha real de dependências no 4A (pip retornou `ResolutionImpossible` por rede bloqueada via
  `https_proxy` inválido) — não é mock de exceção.
- Recusas reais: downgrade (4B), lock de concorrência (4C), lançador alterado (4D).
- `auto-install` real gerando arquivos de integração para Kiro, Codex e Claude Code.
- Handshake MCP **real por stdio** contra o runtime instalado (cliente `mcp`), listagem de
  ferramentas e chamadas reais que retornaram `access_unverified`.
- Suíte pytest e ruff reais.

**Simulado / sintético (sem credenciais reais):**
- Instalação anterior 0.2.1 (cenário 3) e 99.0.0 (4B) construídas sinteticamente
  (receipt + marcador de runtime + lançador), pois reproduzem exatamente o que
  `existing_install()` valida.
- `config.json` e `inventory_latest.json` sintéticos, **sem tokens** (`credential_ref` é apenas
  uma referência de cofre, não um segredo).
- Binários `kiro-cli` (versão 2.20.1), `codex` e `claude` substituídos por **stubs** em um
  `fakebin`, para detecção determinística sem depender do ambiente real nem iniciar sessões.
- Nenhum OAuth, nenhum acesso ao Drive, nenhum modelo pago foi chamado em nenhum momento.

**Nota sobre o Kiro real do ambiente:** `kiro-cli` real existe em `/usr/bin` e `/bin`
(versão **2.2.1**). Quando o PATH incluía `/usr/bin`, a detecção encontrava esse binário e o
portão de versão (exige 2.20.1) marcava `errors.kiro` — comportamento correto e preservador,
não uma falha. Por isso os exit codes 1 dos cenários 2 e 3 vêm do `auto-install` (nada
preparado para o Kiro real incompatível), e **não** de pip ou setup.

---

## 5. Caminhos de artefatos e logs (sem segredos)

Cópia durável no repositório: `docs/implementation/artefatos-mcp-0.2.3/`
- `logs/` — todos os logs de execução (`cenario1-install.log`, `cenario1-launcher-doctor.log`,
  `cenario2-samever.log`, `cenario3-update.log`, `cenario4a-depfail.log`,
  `cenario4b-downgrade.log`, `cenario4c-concurrent.log`, `cenario4d-modlauncher.log`,
  `cenario5-autoinstall.log`, `cenario5-stdio.log`, `cenario5-failclosed-withconfig.log`,
  `pytest-agent.log`, `ruff.log`, `ruff-readme.log`).
- `mcp-configs/` — arquivos MCP gerados (sem segredos): `kiro-documenta-works.json`,
  `codex-config.toml`, `claude-code.mcp.json`.
- `arvore-artefatos.txt` — árvore dos HOMEs isolados (config, lançador, nomes de runtimes).

Ambiente efêmero (apagável): `"/tmp/dw teste acentuação <sufixo>"` com `venv/`, `artefatos/`,
`logs/` e os HOMEs isolados. Os runtimes/venvs binários não foram copiados para o repositório.

Confirmação de ausência de segredos: varredura por padrões de chave/token/senha nos logs só
retornou nomes de pacote (`SecretStorage`) e o texto de diagnóstico "Cofre seguro"/"SecretService".
Nenhuma credencial, token ou chave privada foi gravada.

Evidências pontuais:
- Receipt de atualização (cenário 3):
  `{"owner":"documenta-works","version":"0.2.3","runtime":".../runtimes/0.2.3-zcwqw4pq",`
  `"previous_runtime":".../runtimes/0.2.1-prioroldr","previous_version":"0.2.1", ...}`.
- MCP por stdio (cenário 5): `TOOLS: ['find_documents','inventory_status','list_clients']`,
  todas `readOnlyHint` e `openWorldHint`; 3 chamadas → `access_unverified`, sem `Traceback`.
- pytest: `181 passed in 3.48s` (exit 0).

---

## 6. Problemas encontrados e correções recomendadas

Não houve correção de código nesta rodada (conforme a regra da tarefa). Achados:

### 6.1 Runtime parcial órfão em falha de dependências (observação, baixa severidade)
No cenário 4A (pip falha), a virtualenv do **novo** runtime é criada em um diretório
`tempfile.mkdtemp(prefix=VERSION+"-", dir=runtimes/)` **antes** do `pip install`. Quando o pip
falha, esse diretório parcial (ex.: `runtimes/0.2.3-57agr9j3`) **permanece** no disco.
- Impacto: cosmético/limpeza. As garantias de segurança são mantidas — o lançador e o receipt
  anteriores ficam intactos e **não** há troca de lançador. Consistente com a documentação
  ("o runtime anterior não é removido"), mas o runtime *novo e incompleto* fica órfão.
- Recomendação: envolver a criação do runtime/pip em um bloco que remova o diretório recém-criado
  em caso de exceção (cleanup do `mkdtemp` em falha), mantendo o atual comportamento conservador
  com os artefatos anteriores. Alternativa: documentar que a TI pode apagar `runtimes/<versão>-*`
  sem receipt associado.

### 6.2 Exit code do fluxo feliz depende do `auto-install` (ruído operacional)
Nos cenários 2 e 3, a operação concluiu corretamente (sem pip/sem setup; update preservando
contexto), mas o **exit code foi 1**, porque `install_components` retorna o resultado do
`auto-install`, que sinaliza 1 quando há `errors`/nada `prepared` (aqui, Kiro real 2.2.1
incompatível). 
- Impacto: um instalador que preservou tudo corretamente pode "parecer" ter falhado para quem
  só observa o código de saída. Não há dano aos dados.
- Recomendação: considerar diferenciar "componentes OK, integrações a revisar" de "falha de
  instalação" no código de saída (ex.: 0 para componentes OK com aviso de integração, reservando
  ≠0 para falha real), ou documentar explicitamente que exit≠0 pós-update pode significar apenas
  integração pendente.

### 6.3 Lint (ruff) — estilo, não defeito funcional
`ruff check src tests` (ruff 0.17.4) → **78 achados, exit 1**. Restritos aos arquivos do agente
(`src/documenta_works` + `scripts/bootstrap_install.py`) → **49 achados**:
`I001` import desordenado (24), `BLE001` `except Exception` amplo (18, **por design** fail-closed),
`PLW1510` `subprocess.run` sem `check` (3), `FURB162`/`FURB167` (2), `SIM117` (1),
`S110` try/except/pass (1). Em `tests/test_agent_mcp.py`, `F401` imports `json`/`os` não usados.
- Observação: o `pyproject.toml` não define `[tool.ruff.lint] select`, então o ruff usa seus
  defaults atuais; o `.ruff_cache` do projeto guardava 0.15.0/0.16.4, ou seja, o projeto foi
  lintado com ruff mais antigo (ruleset menor). Parte dos achados é esperada e intencional
  (blind-except em caminhos fail-closed).
- Recomendação: (a) fixar a versão do ruff (em `dev` extras) e/ou declarar `select` explícito no
  `pyproject.toml` para resultado reprodutível; (b) remover os 2 imports não usados do teste;
  (c) avaliar `# noqa: BLE001` nos pontos de fail-closed se quiser manter o lint limpo sem mudar
  o comportamento.

### 6.4 Não verificado nesta rodada (gaps de escopo)
- Windows nativo (lançador `.cmd`, caminhos `AppData`): **não testado** aqui. A matriz Windows
  permanece coberta apenas por mocks no código, como a própria doc declara.
- OAuth Google real, `doctor --online`, `sync` com Drive real: **não executados** (sem
  credenciais, por regra). O fail-closed foi validado, mas o caminho de sucesso online não.
- Homologação de sessão de Kiro/Codex/Claude: **não executada** (nenhuma sessão paga iniciada).

---

## 7. Conclusão

Para o pacote 0.2.3 em **Linux/WSL2**, os cinco cenários solicitados foram **aprovados** com
execução majoritariamente **real** (pip, smoke test, MCP stdio, recusas de falha). A instalação
cria runtime + lançador + receipt; a reexecução na mesma versão não repete pip/OAuth; a
atualização preserva conta/inventário e registra `previous_runtime`; as falhas preservam
lançador, registro e arquivos pessoais; e o MCP expõe exatamente `find_documents`,
`list_clients` e `inventory_status`, bloqueando (`access_unverified`) sem configuração Google e
sem recorrer a inventário/credenciais do piloto. pytest: 181 passed. Dois pontos de atenção
não-bloqueantes (órfão de runtime em falha de pip; exit code atrelado ao auto-install) e achados
de lint de estilo ficam registrados para revisão, sem alteração de código nesta rodada.
