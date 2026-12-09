# Documenta Works Guided Installer Implementation Plan

> Registro original de desenho. Implementação autorizada posteriormente: veja [estado executado, testes e bloqueios](../../instalacao-documenta-works.md). Checklists abaixo preservam o planejamento histórico, não substituem a matriz de validação real.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar instalação guiada, por usuário, do agente de busca Documenta Works para Windows e Linux, com conexão ao próprio Drive e atualização do próprio inventário.

**Architecture:** Launchers PowerShell/Bash chamam um assistente Python comum, com runtime isolado e configuração por SO. O assistente integra OAuth no navegador, cofre, sincronização, MCP restrito e adaptador de perfil Kiro; só ativa uma release depois de validar seu funcionamento. O catálogo não é distribuído e resultados precisam de validação de acesso antes de chegar ao modelo.

**Tech Stack:** Python 3.12 como alvo inicial proposto; PowerShell/Bash; SDK MCP; bibliotecas Google OAuth suportadas; adaptadores de cofre por SO; pytest e runners reais Windows/Linux/WSL. Versões exatas dependem da homologação da Tarefa 1 e serão fixadas na release.

**Spec:** [Arquitetura e experiência guiada](../specs/2026-11-06-instalacao-guiada-documenta-works.md).

**Estado:** plano para revisão; nenhuma tarefa de implementação executada. A aprovação do caminho “agente” e a escolha de inventário por usuário estão registradas; a matriz de release e a configuração OAuth ainda precisam de decisão/homologação.

## Global Constraints

- Cada usuário conecta seu próprio Google Drive e atualiza seu inventário.
- MVP: busca de metadados, sem movimentação, exclusão, conteúdo/RAG ou contrato presumido.
- Windows e Linux são alvos; anunciar apenas SO/CPU/Kiro/engine efetivamente homologados.
- Login Google no navegador, PKCE/state e callback loopback efêmero; leitura sem escopos de escrita.
- Sem credenciais/inventários/aliases de clientes do piloto no pacote.
- Sem caminhos `/home/davidwp`, runtime Obsidian ou dependência do dashboard na distribuição.
- Sem fallback para `kiro_default`, herança irrestrita de ferramentas ou migração silenciosa de perfil pessoal.
- Sem token em argumento, log, shell history, perfil Kiro ou JSON aberto como fallback.
- Validar acesso atual antes de devolver metadados ao modelo; falha de validação bloqueia o resultado.
- Último snapshot/release válidos sobrevivem a falha; desinstalação remove só arquivos próprios.
- Teste de instalação não chama modelo; abrir chat real é escolha explícita e pode consumir créditos.

## Review Focus

1. Caminho com espaços/acentos, symlinks e usuário sem admin: instalação não pode escapar do diretório ou exigir elevação inesperada — Tarefas 1 e 8.
2. Credencial de outra conta, callback inválido ou cofre indisponível: interromper autenticação e não persistir token exposto — Tarefa 3.
3. Arquivo revogado após coleta, atalho externo ou falha de rede na busca: omitir metadados antes do modelo — Tarefas 4 e 5.
4. Perfil pessoal homônimo, Kiro v3 com perfil v2 ou MCP quebrado: preservar a configuração e bloquear abertura incorreta — Tarefas 2 e 6.
5. Update/cancelamento/coleta interrompidos: preservar estado válido e permitir diagnóstico/retomada — Tarefas 4, 7 e 8.

## 1. Estrutura a criar ou adaptar

```text
scripts/install.sh
scripts/Install-DocumentaWorks.ps1
packaging/agent/pyproject.toml
packaging/agent/release-schema.json
packaging/agent/requirements.lock
src/documenta_works/
  models.py, paths.py, preflight.py
  vault.py, oauth.py, drive.py
  catalog.py, sync.py, search.py
  profiles.py, doctor.py, cli.py, wizard.py
  release.py, uninstall.py
  adapters/windows_vault.ps1
config/kiro/templates/documenta-works-v2.json
config/kiro/templates/documenta-works-v3.json
config/kiro/templates/documenta-works.md
src/smart_folder/document_search.py  # adaptador compatível com piloto
 tools/build_agent_release.py
 tools/documenta_works_mcp.py        # delegar ao entry point do pacote
 tests/test_agent_*.py
 docs/instalacao-documenta-works.md
```

O build deve gerar um diretório de staging contendo só `documenta_works` e assets públicos autorizados, e construir o pacote a partir dele. Não empacotar `src/smart_folder/panel_data`, relatórios ou configurações de usuário. A extração do núcleo de busca terá uma única implementação mantida; o módulo legado será um adaptador.

## 2. Contratos comuns propostos

Definir em `models.py` e manter os mesmos tipos nas tarefas:

- `InstallPaths(config: Path, data: Path, releases: Path, logs: Path, launcher: Path)`.
- `EnvironmentReport(platform: str, architecture: str, python_version: str, kiro_version: str | None, engine: str | None, blockers: list[str])`.
- `DriveContext(account_id: str, root_id: str, resource_key_ref: str | None, credential_ref: str)`; segredos não entram nesse objeto.
- `SyncResult(status: Literal['complete', 'partial', 'failed', 'cancelled'], files: int, folders: int, candidate_path: Path | None, active_path: Path | None)`.
- `DoctorReport(ok: bool, checks: list[dict[str, str]], blockers: list[str])`; sem segredos.
- `ReleaseManifest(version: str, supported_targets: list[str], files: dict[str, str])`.

A conta e a raiz identificam o contexto. Usar identificador opaco/hash nos nomes de diretório, não e-mail/CNPJ como chave de armazenamento.

## Tarefa 1: homologar os alvos e criar pré-verificação portátil

**Arquivos:** criar `models.py`, `paths.py`, `preflight.py`, launchers; criar `tests/test_agent_preflight.py` e `tests/test_agent_paths.py`.

**Interfaces:** `resolve_paths(home: Path, platform: str) -> InstallPaths`; `inspect_environment() -> EnvironmentReport`. Launchers só detectam o ambiente e invocam o assistente; não contêm OAuth ou lógica de busca.

- [ ] Criar testes de usuário sem admin, caminho `Usuário Teste`, Linux/Windows/WSL e arquitetura incompatível.
- [ ] Executar os testes e verificar falha pela ausência da implementação.
- [ ] Implementar resolução de caminhos e descoberta de Python/Kiro sem ler tokens; não instalar binários como efeito de inspeção.
- [ ] Homologar Kiro/engine nos runners reais; preencher matriz de release com versões exatas aprovadas. Não adotar “qualquer versão”.
- [ ] Validar `pytest tests/test_agent_preflight.py tests/test_agent_paths.py`; registrar saídas e instruções de recuperação para dependência ausente.

**Aceite:** pré-verificação informa a rota suportada ou o bloqueio sem alterar o sistema; nenhuma configuração pessoal sobrescrita.

## Tarefa 2: runtime, núcleo de busca e perfis Kiro por versão

**Arquivos:** criar `catalog.py`, `profiles.py`, templates e empacotamento; adaptar `src/smart_folder/document_search.py`; testar `tests/test_agent_profiles.py` e regressões existentes.

**Interfaces:** `DocumentIndex(data_dir: Path)` preserva `search`, `clients` e `status`; `render_profile(report: EnvironmentReport, paths: InstallPaths) -> dict`; `validate_profile(profile_path: Path, report: EnvironmentReport) -> DoctorReport`.

- [ ] Escrever teste que reprova perfil v2 em engine v3, herança de MCPs e caminhos absolutos do piloto.
- [ ] Escrever teste de colisão com perfil pessoal homônimo: sem marca de propriedade, não substituir.
- [ ] Extrair o núcleo atual sem manter duas implementações; adaptador legado preserva `DocumentIndex` e helpers usados pelo piloto.
- [ ] Construir pacote enxuto em staging, runtime dedicado e dependências fixadas; código distribuído não importa Textual/Obsidian para executar a busca.
- [ ] Implementar templates v2/v3 distintos e validação pela CLI correspondente, sem converter perfil pessoal automaticamente.
- [ ] Rodar testes novos e `tests/test_document_search.py`; conferir perfis com Kiro real da matriz e falha fechada se a versão não estiver suportada.

**Aceite:** instalar em home temporária, sem dados reais, e descobrir o agente fora da pasta de instalação. Essa validação não abre modelo.

## Tarefa 3: OAuth Google individual e cofre

**Arquivos:** criar `vault.py`, `oauth.py`, `drive.py` e adaptador Windows; testes `test_agent_oauth.py`, `test_agent_vault.py`.

**Interfaces:** `authenticate_drive(paths: InstallPaths, expected_account: str | None) -> DriveContext`; `load_drive_client(context: DriveContext) -> DriveClient`; cofre oferece `put(ref: str, secret: bytes)`, `get(ref: str) -> bytes`, `delete(ref: str) -> None`.

- [ ] Testar `state` incorreto, conta inesperada, login cancelado, timeout e cofre indisponível: nenhum token persistido indevidamente.
- [ ] Implementar login desktop via biblioteca oficial com navegador, PKCE/state, callback loopback e escopos somente leitura aprovados.
- [ ] Implementar provedores nativos; bridge WSL/Windows com entrada privada, sem interpolar token em comandos e sem exibi-lo ao usuário.
- [ ] Não incluir plaintext backend; falha no cofre retorna instrução ao usuário.
- [ ] Testar captura de logs/argumentos/erros com segredo sentinela; sentinela não pode aparecer.
- [ ] Homologar callback/navegador e persistência do cofre em Windows, WSL e Linux. Registrar quais rotas foram efetivamente testadas.

**Aceite:** cada usuário entra com a própria conta; reiniciar recupera autorização pelo cofre sem distribuir token ou pedir senha Google no terminal.

## Tarefa 4: raiz escolhida e sincronização segura

**Arquivos:** criar `sync.py`; expandir `drive.py`; testes `test_agent_sync.py`.

**Interfaces:** `validate_root(client: DriveClient, root_input: str) -> tuple[str, str | None]`; `sync_inventory(context: DriveContext, paths: InstallPaths, progress: Callable[[dict], None]) -> SyncResult`.

- [ ] Testar link/ID/resource key, pasta negada e arquivo usado como raiz; retornar erro útil, não ampliar a busca para todo o Drive.
- [ ] Testar paginação, duplicação de IDs, atalho externo, rate limit, interrupção e erro após uma coleta válida.
- [ ] Implementar travessia somente leitura e serialização de metadados/size com proveniência; não baixar conteúdo.
- [ ] Separar coleta candidata parcial e snapshot ativo; validar antes de promover por substituição atômica.
- [ ] Testar mudança de conta/raiz e garantir que os contextos não se misturem.
- [ ] Rodar `pytest tests/test_agent_sync.py`; verificar que a última base válida sobrevive a todos os cenários de falha.

**Aceite:** progresso real, estado completo/parcial explícito e catálogo somente do contexto autorizado.

## Tarefa 5: MCP de busca com validação de acesso atual

**Arquivos:** criar `search.py` e entry point MCP do pacote; adaptar `tools/documenta_works_mcp.py`; testar `test_agent_search_access.py`.

**Interfaces:** `find_authorized_documents(context: DriveContext, index: DocumentIndex, client: str, topic: str, query: str, limit: int = 5) -> dict`; manter três ferramentas públicas `find_documents`, `list_clients`, `inventory_status`.

- [ ] Testar arquivo revogado entre sync e consulta: título, caminho e URL sentinelas não entram na resposta MCP.
- [ ] Testar falha de rede/403/lixeira e contexto de conta errado; devolver status claro, sem resultado não validado.
- [ ] Definir `list_clients` para não expor nomes derivados exclusivamente de documentos sem validação atual; status do inventário mostra apenas indicadores permitidos.
- [ ] Implementar busca local seguida da consulta mínima ao Drive com credenciais do próprio contexto; limitar chamadas/resultados e tentativas.
- [ ] Atualizar anotações MCP para refletir acesso externo de leitura; sem ferramentas de shell, escrita ou API arbitrária.
- [ ] Validar por stdio com fixtures sintéticas e testar casos de cliente inexistente, URL inválida e nome ambíguo.

**Aceite:** nada sensível não validado chega ao modelo; o agente não altera o Drive e não depende do portal.

## Tarefa 6: assistente e comandos de uso

**Arquivos:** criar `wizard.py`, `cli.py`, `doctor.py`; testar `test_agent_wizard.py`, `test_agent_doctor.py`.

**Interfaces:** `run_setup(input_fn: Callable, output_fn: Callable) -> int`; `run_doctor(paths: InstallPaths, online: bool = False) -> DoctorReport`; `open_chat(paths: InstallPaths) -> int`.

- [ ] Criar testes de navegação Voltar/Cancelar/Repetir e não conclusão de etapa com falha; usar transcript sintético.
- [ ] Implementar as sete etapas do mock da especificação e comandos `setup`, `doctor`, `configure`, `sync`, `chat`.
- [ ] Garantir que `doctor` local não modifica perfis, autentica ou abre modelo; `--online` faz apenas leituras anunciadas.
- [ ] Bloquear chat se perfil, engine, cofre ou MCP falhar; não iniciar `kiro_default` nem ampliar ferramentas.
- [ ] Oferecer teste local sintético e botão/ação explícita para abrir modelo, com aviso de envio de contexto e consumo.
- [ ] Validar a instalação com uma pessoa que não editou o código; ela deve conseguir concluir sem editar JSON/caminhos.

**Aceite:** erro sempre informa etapa e ação de recuperação. O usuário sai com `chat`, `sync` e `doctor` funcionando no escopo validado.

## Tarefa 7: release assinada, atualização e desinstalação

**Arquivos:** criar `release.py`, `uninstall.py`, `tools/build_agent_release.py`, manifesto/schema e testes `test_agent_release.py`, `test_agent_uninstall.py`.

**Interfaces:** `verify_release(package_path: Path, manifest: ReleaseManifest, trusted_key: bytes) -> None`; `activate_release(staged: Path, paths: InstallPaths) -> DoctorReport`; `uninstall(paths: InstallPaths, remove_data: bool, disconnect: bool) -> dict`.

- [ ] Testar assinatura/hash inválidos, downgrade não autorizado, path traversal e symlink malicioso: pacote não ativado.
- [ ] Testar interrupção depois de staging e antes de ativação: release anterior e credenciais preservadas.
- [ ] Gerar pacote de código por allowlist; teste deve falhar se contiver inventário, relatório, token sentinela ou dados de cliente do piloto.
- [ ] Implementar backup/ativação e inventário de propriedade dos arquivos; pedir decisão diante de perfil pessoal alterado.
- [ ] Implementar desinstalação que preserva dados por padrão; remover dados/credenciais ou revogar autorização só por opção explícita e com estado real registrado.
- [ ] Validar reinstalação, update e rollback em máquina de teste; nunca remover arquivos de outra aplicação.

**Aceite:** mesmo pacote pode ser repetido sem duplicar perfil ou destruir estado; origem autenticada conforme canal definido pela TI.

## Tarefa 8: homologação final e manual do usuário/TI

**Arquivos:** criar `docs/instalacao-documenta-works.md`, matriz de release e guia de suporte; executar cenários E2E de cada alvo.

- [ ] Instalar em usuário novo Windows, Linux e WSL conforme matriz aprovada; registrar SO/CPU/Python/Kiro/engine reais.
- [ ] Executar caminho completo, cancelamento, dependência ausente, rede/proxy corporativo e login errado.
- [ ] Executar isolamento entre dois usuários, revogação de arquivo e ausência de cofre; nenhum segredo ou documento de outro contexto pode vazar.
- [ ] Validar comandos fora da pasta original e conferir ausência de caminhos do piloto no pacote/perfil.
- [ ] Revisar instruções de primeiro uso, atualização, desconexão, desinstalação e chamado TI sem segredo.
- [ ] Teste real de modelo somente com dados autorizados e decisão explícita; registrar consumo como observação, sem atribuir licença/extra sem extrato.
- [ ] Entregar pacote, hashes/assinatura, matriz, resultados e limitações. Anunciar suporte somente dos cenários que passaram.

**Aceite final:** usuário autorizado instala, conecta sua conta, atualiza e consulta sem assistência de desenvolvedor; falhas têm recuperação e a busca respeita o acesso do próprio usuário.

## 3. Ordem de execução e marcos

```text
1 Ambiente e matriz
→ 2 Pacote/perfis portáteis
→ 3 OAuth/cofre
→ 4 Sync por usuário
→ 5 Busca autorizada
→ 6 Assistente completo
→ 7 Distribuição/atualização
→ 8 Homologação e piloto
```

- Marco A: pacote portátil e testes sintéticos, sem Drive/modelo reais.
- Marco B: conexão e coleta do próprio usuário em máquina de teste.
- Marco C: agente guiado e checagem de acesso, sem fallback.
- Marco D: release assinada, suporte e piloto homologado.

Não executar instalação em máquinas de usuários, OAuth corporativo, migração Kiro ou distribuição apenas por este plano ter sido escrito.

## 4. Revisão do plano

Requisitos mapeados: plataformas/T1-T8; runtime/perfis/T2; login/cofre/T3; catálogo/T4; ACL/MCP/T5; orientação/T6; segurança de distribuição/T7; usabilidade/realidade operacional/T8.

Pontos ainda a fechar: matriz de versões, aplicação OAuth e consentimento, canal/chave de assinatura, backend de cofre WSL e política corporativa de dados/modelo. A escolha inicial de inventário por usuário será reavaliada com a TI, conforme pedido do solicitante.

O workspace atual não foi confirmado como repositório Git; commits/worktrees só entram no fluxo se houver repositório disponível, sem criar um por obrigação do roteiro. Até aqui foram produzidos apenas documentos de arquitetura e planejamento.
