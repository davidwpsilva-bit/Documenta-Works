# Documenta Works0.3.0 — agente/MCP globais e retomada persistente

Data:10/11/2026, America/Sao_Paulo. Projeto:/home/davidwp/smart-folder-local-only.

## Resultado implementado

O instalador registra agente documenta-works e servidor MCP de metadados no escopo GLOBAL DO USUÁRIO das IAs detectadas, com adaptador por produto. Não exige workspace dedicado. Runtime e contexto de Drive são únicos por usuário/ambiente; contas/raízes têm inventários isolados. O comportamento anterior de export por workspace continua disponível explicitamente como API de compatibilidade e para orientação de Claude Desktop chat.

| Cliente | MCP global | Agente global |
|---|---|---|
| Codex | ~/.codex/config.toml | ~/.codex/agents/documenta-works.toml |
| Claude Code | ~/.claude.json | ~/.claude/agents/documenta-works.md |
| Kiro CLI | ~/.kiro/settings/mcp.json | ~/.kiro/agents/documenta-works.json |

Respeita homes customizados via CODEX_HOME/CLAUDE_CONFIG_DIR/KIRO_HOME. Preserva outros MCPs e dados pessoais; configuração TOML mantém comentários fora do bloco gerenciado; JSON mantém campos não pertencentes à instalação. Backup privado antes de alterar arquivo compartilhado; backups não integram logs/pacote e podem conter ajustes/segredos de outros MCPs. Registro separado contém nossas entradas e hashes, sem tokens.

Transações verificam propriedades e entradas antes da gravação, com rollback em falha de registro. Desinstalação valida agente/marker/MCP antes de remover e restaura alterações se falhar o registro. Arquivo/entrada pessoal ou editada é preservado. Migração remove exports locais antigos somente quando hash/owner comprovam que não foram editados; Kiro local só é removido após validar descoberta global. Projetos pessoais não são vasculhados. Comparação antes da gravação reduz conflitos, mas não substitui cooperação de escritores externos simultâneos.

## Retomada

Atalho per-user Abrir Documenta Works: Windows menu Iniciar, VBS UTF16 que chama Pythonw se disponível; Linux/WSL entrada .desktop sem terminal. Atualizações redirecionam somente atalhos próprios; falhas de receipt fazem rollback e remoção recusa outro home/plataforma.

Novo comando open abre a tela local com --resume, sem pip, login, modelo ou varredura. Tela mostra última coleta salva e mantém formulário inicial recolhido. Continuar com minha configuração reutiliza cofre e verifica identidade/raiz e o MCP do runtime efetivamente registrado. Atualizar inventário é separado. Verificar instalação diagnostica versão/globalfiles/stdio sem chamar modelo. Usar na minha IA apresenta comando/instrução; não inicia sessão paga. Alterar conta ou pasta expande formulário.

Desligar encerra processos, não apaga config.json, inventory_latest.json ou cofre. MCP stdio é iniciado pelo cliente de IA; não exige tela/servidor permanente. URLs da tela são efêmeras, atalho executa novo processo. Reconexão só se autorização não reutilizável/renovável ou cofre indisponível. Contexto temporário da IA permanece mecanismo independente de prefill; não é backup necessário para retomar.

```mermaid
flowchart LR
 C[Codex: agente e MCP globais] --> M[MCP Documenta Works por stdio]
 A[Claude Code: agente e MCP globais] --> M
 K[Kiro: agente e MCP globais] --> M
 M --> F[config.json e inventário JSON por usuário/raiz]
 M --> V[Cofre nativo do usuário]
 M --> D[Google Drive API: metadados e acesso atual]
 S[Atalho Abrir Documenta Works] --> U[Tela temporária127.0.0.1]
 U --> F
 U --> V
 U --> D
```

## Evidências de validação

- pytest-0.3.0.txt: **409 passed in17.15s**. Toda a suite roda sob HOME/APPDATA sintéticos, evitando tocar configurações pessoais. Novos testes cobrem merge, comentários, conflitos, globals, backup/rollback, remoção, falsos recibos, runtime ausente, customhome/symlink, shadow de agente Kiro por workspace e reabertura sem Google.
- Ruff e bash -n passaram nos arquivos do produto/instaladores.
- artefatos-mcp-0.3.0/installed-results.json: bootstrap e pip reais instalaram wheel0.3.0 em HOME temporário com espaço/acento, sem dependência do piloto. Primeiro exit130 é cancelamento por EOF antes do assistente Google, após instalar componentes. Codex MCP/agente globais criados, servidor pessoal de teste preservado, atalho persistente criado. Cliente MCP Python usou a configuração global real em dois diretórios de projeto diferentes, descobriu exatamente três ferramentas e find_documents retornou access_unverified sem Google. Reexecução da mesma versão: exit0, runtime/receipt preservados, sem novo pip/setup.
- persistence-results.json: processo novo do runtime instalado carregou config/inventário fictícios, não autenticou ou varreu automaticamente. Desinstalação real removeu só agente/MCP/atalho próprios, preservando outro MCP/configuração pessoal e bytes exatos de contexto/inventário; runtime retido. Não houve reboot físico.
- ui-results.json e capturas retomada-desktop/mobile.png: Chromium real headless em WSL,1440x1000 e390x844; data salva visível, setup recolhido, formulário expansível, atualização bloqueada antes da validação, sem overflow ou erroJS. Inventário privado fictício não foi renderizado. Nenhum Google real.
- Scripts de reprodução incluídos na pasta de artefatos; install-smoke.log contém somente saída de instalação no perfil fictício. Test-home-reference aponta só para o perfil de QA, não para uma conta real.

Na primeira prova do runtime instalado, o fechamento HTTP podia encerrar o processo antes de terminar o corpo da resposta. Corrigido para sinalizar saída após envio/flush, com teste de subprocesso e prova instalada posteriores aprovados. A revisão independente encontrou quatro pontos de ownership/removal/readiness: recibo sem agente não deve autorizar apagar entrada pessoal; agente editado impede remoção parcial; falha de receipt exige rollback; prova deve usar runtime registrado. Corrigidos e cobertos por testes. Um teste do guia exigia o título de auditoria por solicitação; contrato mantido, com limites de autorrelato explícitos. Falhas intermediárias não são apresentadas como aprovação.

## Compatibilidade realmente validada

| Item | Estado |
|---|---|
| Linux/WSL2 Python3.12, instalação pip/wheel/stdio/reabertura/desinstalação | testado de verdade em perfil temporário |
| UI navegador desktop/mobile | real Chromium headless com dados fictícios |
| Google OAuth/cofre válido, sync/revogação/contas | mocks; não autenticado nesta rodada |
| Windows nativo, Tk/VBS/menu Iniciar e WinVault desta versão | geração/rotas com mocks; homologação real pendente |
| Codex/Claude/Kiro carregando agentes e aprovando MCP no aplicativo | sintaxe/configurações testadas; sessão real não homologada |
| Kiro2.20.1/v2 global | render/discovery com mocks; versões3.x não convertidas automaticamente |
| Claude Desktop chat | somente export orientativo histórico; não extensão global instalada |
| Reboot físico | não realizado; persistência validada entre processos independentes |

## Arquivos principais

Novos: global_integration.py, shortcuts.py, testes de globals/retomada/atalhos e conftest.py para isolamento do home. Alterados: paths.py, assistants.py, profiles.py, wizard.py, cli.py, bootstrap.py, doctor.py, browser_setup.py/setup_page.py; bootstrap_install.py/installer_gui.pyw; builder de bundle e guias de instalação/IA. Código de busca/segurança de metadados do MCP preservado; não introduz conteúdo/RAG/AWS.

## Limitações e próximo passo

Instalação global respeita políticas/overrides de projeto. Definição nativa de agente não é idêntica entre IAs: Codex herda ferramentas/permissões do pai, portanto não é sandbox exclusivo; Claude/Kiro usam allowlist das ferramentas MCP. Aprovação e confiança continuam no aplicativo. Arquivos globais são preparados, não prova de sessão carregada. Reabra a IA após a primeira instalação para carregar novos agentes/configurações.

Cada ambiente mantém cofre próprio; nenhuma ponte Windows/WSL automática. Kiro3.x e Claude Desktop chat exigem trabalho/homologação separados. Políticas Windows que bloqueiam VBS podem exigir usar documenta-works open ou o lançador aprovado da TI. A persistência não promete OAuth eterno nem acesso offline a metadados revogados. Conteúdo do documento não é lido pelo MVP.

Backups/receipts não são proteção criptográfica contra processo malicioso executando como o mesmo usuário. A origem do ZIP deve ser validada pelo canal TI; hashes não são assinatura. Nenhum pacote publicado, recurso AWS ou documento Drive modificado; nenhum login Google real nem sessão paga do produto iniciada. Configurações globais reais do desenvolvedor não foram alteradas, apenas perfis de teste.

Próximo passo: homologar o ZIP0.3.0 no Windows do usuário com aplicativo selecionado, JSON Desktop aprovado, pasta de teste e aprovação MCP. Verificar primeira instalação, fechar/reabrir, troca de projeto, retomada, atualização e desinstalação; comprovar sessão no aplicativo e acesso/revogação reais antes de distribuição ampliada.

Referências: [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp), [Codex agentes](https://learn.chatgpt.com/docs/agent-configuration/subagents), [Claude MCP](https://code.claude.com/docs/en/mcp#user-scope), [Claude agentes](https://code.claude.com/docs/en/sub-agents), [Kiro MCP](https://kiro.dev/docs/mcp/configuration/), [Kiro agentes](https://kiro.dev/docs/custom-agents/).
