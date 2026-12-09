# Implementation ledger — 2026-11-06 installer plan
User explicitly authorized implementation, synthetic tests and local project changes.
Audit: core hardcoded panel_data; pilot profile points to Obsidian runtime; legacy launcher replaces personal profiles. No git repository; no worktree/commits introduced. Existing launcher retained for compatibility; portable entry independent.
Pre-flight interfaces: account/root context feeds sync and access search; OAuth stores only credential refs; MCP depends on authorized service, never raw core in product. Release and OAuth workers disjoint.
Ruling: request narrows proposed drive.readonly to drive.metadata.readonly (no content); OAuth approval still external. V3 must fail closed until actual homologation.
T1/T2 RED: portable import missing, existing pilot baseline 5 passed. Extracted core with explicit data path and optional associations; legacy adapter preserves default path.

## Implementação e verificação final
- T1/T2: extraído documenta_works.catalog; adaptador smart_folder preserva API/default do portal. Wheel independente via staging allowlist; imports -I fora do projeto. Contratos usam dicionários e InstallPaths dataclass, evitando outra camada de modelos sem necessidade.
- T3: OAuth PKCE/state/loopback e cofre nativo implementados; 58 testes de OAuth/cofre, sem conta ou cofre real. Escopo final metadata.readonly. WSL requer SecretService, sem bridge Windows nesta candidata.
- T4/T5: contexto isolado, snapshot candidato/ativo, locks, limites, GETs, parent chain atual e candidatos autorizados antes de qualquer dado MCP. A busca não varre todo o catálogo online por pergunta. Contagens e sugestões vêm apenas do conjunto validado.
- T6: nove etapas e comandos; CLI bloqueia chat sem preflight/profile/discovery/MCP/acesso. Doctor local não autentica nem altera perfis. Native Windows/WSL/Linux têm rotas simuladas; apenas WSL2 foi executado realmente nesta sessão.
- T7: release Ed25519, hashes, path/symlink/downgrade guards, troca atômica e despacho comum CLI/MCP; instalador prepara runtime novo. Uninstall conservador remove integrações próprias, preserva dados/cofre/runtime. Signing/canal corporativo pendentes.
- Ruling: lançador legado foi adaptado (em vez de manter a cópia automática inicial) para não sobrescrever perfis pessoais; wrapper MCP antigo passa ao bootstrap autorizado, sem fallback para dados do piloto. Custo: exige novo setup antes de voltar a servir resultados no agente antigo. O portal/index mantém compatibilidade.
- Ruling: engine v3 e Kiro diferente de 2.20.1 são bloqueados em vez de presumir migração; template v3 não ativável. Custo: Windows nativo depende da homologação de Kiro/engine apropriada antes de suporte real.

## Revisão independente
Quatro achados importantes corrigidos com testes que falharam antes da correção: recibo conflitante da mesma versão; temporário previsível do launcher; reinstalação no runtime em uso; entrypoint MCP fora do dispatcher. Proteção de owner do perfil corrigida; expectativa antiga de packaging atualizada. Verificação adicional encontrou e corrigiu owner do launcher na desinstalação (teste vermelho observado). CLI/MCP bloqueiam release corrompida; locks recusam operações simultâneas.
Achado real Kiro: agent list usa stderr para tabela e sidecar *.owned.json era tratado como perfil. Parser agora exige linha Workspace em stdout+stderr; sidecar usa extensão .owned.

## Evidência real e limites
Build wheel, instalação por Bash em HOME temporário com espaços/acentos e venv nova sem site-packages herdado; assistente cancelado antes de login. Busca sintética e handshake MCP instalados fora do projeto passaram. Perfil e descoberta Kiro 2.20.1/v2 passaram com sessão existente e workspace temporário; não houve modelo ou alteração de perfil pessoal.
Suíte completa e build: ver pytest-final.txt e build.txt; detalhes de plataforma em evidence.json. Não houve Google OAuth/cofre real, Drive privado, AWS, publicação ou consumo de modelo. Native Windows/Linux, v3, cofre/consentimento corporativo, assinatura inicial e piloto humano continuam pendentes. Manual e matriz em ../instalacao-documenta-works.md.

Final: 211 passed (18.98s), Ruff passed, build wheel successful. Bundle initial and repeated installs ran in temporary HOME; repeated install creates a new runtime and preserves old runtime; setup canceled before login (expected exit 130). No deferred review findings remain from the independent review; corporate/platform gates are documented in the manual.

## Evolução 0.2.1 — IA existente do cliente
Pedido do usuário: cliente já tem Codex/Kiro/Claude; orientar conexão em vez de exigir Kiro/assinatura nova. Implementados assistants.py, seleção no setup/configure, preflight por host, comandos assistants/integrate e doctor conforme seleção. Exports próprios com hash/owner: Codex TOML+AGENTS; Claude Code MCP JSON+CLAUDE; Desktop fragmento+guia de TI. MCP/Google/cofre são compartilhados, sem ampliar acesso. Uninstall remove somente exports não alterados. Nenhum perfil pessoal/global de provedor foi alterado.
Decisão: Codex/Claude têm integração preparada e instruções, não abertura de chat não homologada. Claude Desktop só guia/fragmento, sem extensão .mcpb ou ponte WSL. Kiro mantém chat restrito 2.20.1/v2. Codex/Claude Code exigem CLI no preflight do setup; export separado pode ser gerado para orientar aplicativo/TI mesmo sem CLI.
Testes: 15 novos casos (incluindo parâmetros), suíte completa 226 passed/15.61s e Ruff aprovado. Fluxos setup Google/cofre simulados asseguram zero Kiro/modelo para as novas opções. Codex CLI 0.167.0 aceitou parâmetros de export com overrides efêmeros em mcp get; não aprovada confiança de projeto nem aberta sessão. MCP instalado stdio passou; integrate instalado rodou com HOME temporário, sem globalconfig. Claude real/Windows/piloto OAuth continuam pendentes.
Artefatos novos preservam 0.2.0: dist/agent-0.2.1, dist/documenta-works-installer-0.2.1.zip, docs/integracao-ia-existente.md e assistants-evidence.json. Wheel sem dados ou caminhos do piloto; bundle possui checksums (integridade, não assinatura corporativa).


## 0.2.3 — instalador reconhece instalação e atualiza

2026-11-09T10:30:00.634682-03:00. Bootstrap diferencia primeira instalação, atualização e mesma versão. Valida owner/hash/marcador, recusa downgrade, serializa via .install.lock, prepara runtime separado antes de ativar e mantém previous_runtime/previous_version. Conta/contexto/inventário/cofre não são alterados; setup é omitido em updates e quando contexto já existe. Mesma versão: verifica runtime e integrações sem pip. Fluxo assinado com current.json exige update assinado. Rollback do launcher em erro de gravação do registro; encerramento forçado entre dois replaces ou lock órfão requer TI. Não há transação multiparquivo ou remoção automática dos runtimes anteriores.

Validação: 255 testes passaram em 20.35s (pytest-0.2.3.txt); após mensagens de erro tipadas, 30 testes de bootstrap passaram em 0.28s; ruff e bash -n passaram. Rotas Windows simuladas, não homologadas nativamente. Bundle SHA256 4e9aed72c313e54b29a07a5fa05ba1778182df655e23da2923d18691c8f444e4, checksums internos verificados. Sem login, Drive privado, modelo, publicação ou mudança da instalação pessoal nesta etapa.


## 0.2.4 — correções da revisão de instalação

2026-11-09T11:15:02.097359-03:00. Implementada limpeza limitada ao runtime novo em falha/cancelamento tratável de preparação; runtimes anteriores e diretórios de terceiros preservados. CLI/instalador distinguem 0 pronto, 2 integração pendente, 1 falha, 130 cancelamento. Ruff fixado 0.15.0 com regras E4/E7/E9/F e achados corrigidos sem retirar fail-closed.

Validação: 272 testes passaram em 14.21s; lint e bash -n passaram. Teste real isolado: baseline 0.2.3 instalada com pip e cancelamento pré-login; update 0.2.4 exit 0 preservando hashes; mesma versão exit 0 sem pip; Kiro 2.2.1 exit 2; falha real de pip exit 1 com zero runtimes novos órfãos; handshake MCP stdio passou. Sem Google/credenciais/modelos. Windows nativo, OAuth/cofre e sessões dos provedores pendentes. Evidências em artefatos-mcp-0.2.4/, relatório 2026-11-09-correcoes-instalador-mcp-0.2.4.md. ZIP SHA256 20283549ec50e04037363585c89b08d7e185f0d3f8d14260e125a9258f6725ea. Pacote não publicado nem assinado corporativamente.


## 0.2.5 — painel no terminal

2026-11-09T11:57:44.502443-03:00. Criado scripts/installer_ui.py sem dependências externas, sete etapas reais, atividade/tempo e estados, pausa para consentimento/integrações/wizard e restauração do cursor. Bootstrap aceita --demo e --no-ui; Bash/PowerShell encaminham argumentos. Fallback texto para pipe/TERM=dumb/tamanho pequeno/VT indisponível.

Validação: 284 testes em 13.67s, Ruff e bash -n passaram. Demo e update 0.2.4→0.2.5 reais em PTY WSL2 90x30, cursor restaurado, configuração/inventário sintéticos preservados, exit 0. Evidências em artefatos-mcp-0.2.5 e relatório 2026-11-09-painel-terminal-instalador-0.2.5.md. Sem OAuth/Drive/modelo ou configs pessoais alteradas. Windows nativo/VT e sessões reais continuam pendentes. ZIP SHA256 924cd3a4932ffdd82932572ceccf3e075e4e9df1c99e2549c7078c98e91687af; 10 hashes internos, sem pycache.


## 0.2.6 — guia de agente e registros JSON

2026-11-09T13:10:27.923923-03:00. AGENTS.md e CLAUDE.md obrigatórios no pacote, gerados de docs/AGENTS-INSTALADOR.md. MCP grava um JSON por chamada com RequestJournal antes/depois da execução, sem argumentos, respostas ou credenciais; audit.requestId retornado. Se registro falhar, consulta/resultados bloqueados. Três ferramentas públicas preservadas. record-request grava autorrelato para pedidos fora do MCP; guia orienta JSON pré-instalação e proíbe ampliar permissões para escrever. MCP não intercepta todas as mensagens da IA.

292 testes passaram em 13.99s; Ruff/bash -n passaram. Pacote instalado em HOME sintético WSL2: 3 chamadas stdio criaram 3 JSONs e CLI criou um autorrelato, nenhum argumento privado no log; sem OAuth/Drive/modelo. ZIP 0.2.6 SHA256 5715ffd7a60f17ecc5ea8292ae79a90f337bb1e6c4d9f76668aa8c2f5f355b02, 12 hashes internos. Relatório 2026-11-09-guia-agente-registros-json-0.2.6.md; evidências artefatos-mcp-0.2.6/. Windows/OAuth/sessões reais, retenção e assinatura corporativa pendentes.


## 0.2.7 — exclusão automática de registros após 30 dias

2026-11-09T13:43:47.598316-03:00. Usuário autorizou retenção de 30 dias. Implementado RequestJournal.prune antes de begin e prune-records no instalador/atualizador. Remove somente schema conhecido completed com finishedAt UTC estritamente anterior a agora-30d; preserva exatamente30d, started, inválidos/desconhecidos, symlinks/hardlinks e arquivos alterados. Sem cron: executa no uso; diretório oficial apenas, não registros-agente pré-instalação. Erros de limpeza não bloqueiam novo registro se pasta atual gravável; CLI informa contagens e instalador avisa.

305 testes passaram em 14.94s; Ruff/bash -n passaram. Atualização real em HOME sintético WSL2 removeu concluído31d e preservou recente, started, terceiro, contexto/inventário por hash. Sem dados pessoais reais removidos, sem OAuth/Drive/modelos. Evidência artefatos-mcp-0.2.7/; relatório 2026-11-09-retencao-json-30-dias-0.2.7.md. ZIP SHA256 dde09d55b1cdc76ceb5205a585227d7726d1d10dab329585e33690e194ca7929, 12 hashes internos. Guias do pacote atualizados; Windows nativo e OAuth reais pendentes.


## 0.2.8 — OAuth corporativo preparado uma vez

2026-11-09T16:00:49.296172-03:00. Preparador stdlib prepare_company_package.py cria ZIP novo com configuração Desktop validada e hashes atualizados; só arquivos do manifesto, sem tokens de usuário/arquivos avulsos. Bootstrap importa automaticamente, setup detecta config por usuário; caminho manual aceita aspas/variáveis; configuração diferente existente preservada. Seleção automática quando existe uma única CLI compatível; consentimento Google, email esperado, raiz e aprovação MCP continuam individuais.

324 testes passaram em 15.94s; Ruff/bash -n passaram. Teste real HOME novo WSL2 com pacote corporativo sintético: preparador0, venv/pip e cópia da configuração OK, nenhum valor impresso, setup cancelado130 antes de Google. OAuth e Windows nativo não homologados. Relatório 2026-11-09-provisionamento-oauth-corporativo-0.2.8.md; evidências artefatos-mcp-0.2.8/.

Instalador genérico SHA256 8c17aea3b6fbf86d98452827ad72d50aa858a3c3c1a0de6e34f25136356397d3; entrega com guia SHA256 0de02cfdb6fcc5c446c06dc7c92ac93bec86b9a92aa2045e8feebec7e6a269d8. Sem config OAuth real, 16 hashes internos verificados. TI fornece JSON aprovado uma vez e distribui ZIP personalizado; sem isso permanece entrada manual.
