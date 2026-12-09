# Documenta Works com a IA que o cliente já possui

Candidata 0.2.1 · 06/11/2026 · America/Sao_Paulo.

O cliente continua usando sua conta e assinatura de IA. O Documenta Works instala o conector de busca por MCP, autentica o próprio Google Drive e prepara a integração com a opção escolhida. Não compra assinatura, não pede chave de API do provedor e não abre conversa durante a instalação.

## Como o usuário é guiado

```text
Documenta Works
  → Qual IA você já usa?
       Kiro CLI
       Codex CLI / aplicativo com workspace
       Claude Code
       Claude Desktop — orientação para TI
  → Verificar o computador e a opção selecionada
  → Conferir o cofre e orientar o login existente da IA
  → Conectar sua conta Google pelo navegador
  → Escolher a pasta autorizada
  → Criar seu inventário de metadados
  → Gerar configuração e instruções específicas
  → Testar o MCP local, sem modelo
  → Mostrar como abrir a IA e verificar a primeira busca
```

Kiro não é requisito quando outra opção é selecionada. Detecção de CLI é local e não consulta contas. Para Codex/Claude Code, a candidata confere a CLI no PATH; se você usa somente aplicativo/IDE, peça à TI para conferir o runtime/rota correspondente ou gere o guia separado com `integrate`. Claude Desktop tem orientação separada e não depende de uma CLI Claude Code.

Depois de extrair `documenta-works-installer-0.2.1.zip`, execute `bash install.sh` no Linux/WSL ou `.\Install-DocumentaWorks.ps1` no PowerShell. O assistente pergunta qual IA será usada. As versões 0.2.0 anteriores continuam como histórico de validação, não como o instalador atualizado.

Também pode selecionar diretamente:

```bash
documenta-works setup --assistant codex
documenta-works setup --assistant claude-code
documenta-works setup --assistant kiro
documenta-works setup --assistant claude-desktop
```

Para quem já conectou o Drive, não é necessário fazer OAuth novamente apenas para gerar as instruções de outra IA:

```bash
documenta-works assistants
documenta-works integrate --assistant codex
documenta-works integrate --assistant claude-code
documenta-works integrate --assistant claude-desktop
```

`assistants` mostra quais CLIs foram encontradas. `integrate` gera arquivos e um `GUIA-INSTALACAO.md`, imprime as instruções no terminal e seleciona a IA no contexto próprio já existente. Sem contexto Google, gera somente o export; execute setup antes de buscar. Não altera configurações pessoais/globais. Se um arquivo gerado foi editado, preserva a edição e pede revisão. A desinstalação remove somente exports próprios com hash/propriedade correspondentes.

## O que cada opção prepara

| IA | Preparação | Como concluir | Estado validado |
|---|---|---|---|
| Kiro CLI | Perfil restrito no workspace próprio | `documenta-works chat` após setup/diagnósticos | CLI 2.20.1/v2: schema, descoberta e MCP locais; sem conversa real nesta implementação |
| Codex | `.codex/config.toml`, `AGENTS.md` e guia no workspace `workspace-codex` | Abrir a pasta no Codex, revisar confiança do projeto e conferir `/mcp` | Geração/ownership testados; parser Codex CLI 0.167.0 testado com overrides temporários; confiança e sessão reais pendentes |
| Claude Code | `.mcp.json`, `CLAUDE.md` e guia no workspace `workspace-claude-code` | Abrir a pasta com Claude Code e aprovar o MCP no diálogo do aplicativo; conferir `/mcp` | Geração e fluxo simulados; CLI e sessão reais não homologadas |
| Claude Desktop | Fragmento JSON técnico e guia para TI | TI preparar/aprovar instalação Desktop/extension no sistema correto | Apenas orientação; não foi criada/importada extensão `.mcpb` nem alterada a configuração do aplicativo |

O workspace fica na configuração do Documenta Works (`~/.config/documenta-works/` no Linux/WSL; `%USERPROFILE%\AppData\Local\DocumentaWorks\config\` no Windows). O guia gerado contém o caminho efetivo e as etapas do aplicativo escolhido. Não é necessário editar JSON/TOML para Codex e Claude Code: os arquivos são gerados.

Ao selecionar Codex/Claude, `documenta-works chat` informa como consultar o guia; **não abre o modelo automaticamente**, pois a sessão desses provedores ainda não foi homologada. A opção Kiro preserva o inicializador validado anteriormente. Todos compartilham o mesmo MCP com quatro ferramentas de leitura (incluindo read_document para Google Docs) e validação atual de acesso ao Drive.

## Limites de segurança e custo

O servidor Documenta Works expõe somente `find_documents`, `list_clients` e `inventory_status`. Tokens Google permanecem no cofre. A configuração exportada contém comando/runtime/contexto, nunca esses tokens.

Nos aplicativos Codex/Claude, outros MCPs e ferramentas já instalados continuam sujeitos às políticas do aplicativo e da empresa. O export não transforma o aplicativo inteiro em um sandbox exclusivo nem concede aprovações automáticas. O usuário/TI deve revisar as ferramentas disponíveis ao abrir a sessão. No Codex, `enabled_tools` limita as ferramentas deste servidor; a confiança da pasta é decisão humana.

Não copie o caminho de Python Linux/WSL para Claude Desktop Windows: são ambientes diferentes. A ponte WSL → Desktop e a extensão Desktop ainda não estão implementadas. Esta opção informa a pendência em vez de anunciar uma conexão pronta.

O consumo da resposta é contabilizado pelo provedor/plano já utilizado pelo cliente. O instalador não mede créditos nem promete gratuidade por usar uma assinatura existente. Não exige uma chave de API nova para usar uma sessão existente. A política de envio de metadados ao modelo continua dependendo de aprovação corporativa.

OAuth/cofre reais, login/consulta final nos provedores e plataformas nativas ainda dependem do piloto autorizado. Os testes novos usam dados sintéticos e não enviam documentos ao modelo.

## Evidências e fontes

- `tests/test_agent_assistants.py`: seleção sem Kiro, configurações TOML/JSON, permissões das ferramentas, repetição, preservação de edições e limpeza própria.
- `tests/test_agent_assistant_setup.py`: fluxo completo simulado para Codex/Claude Code/Desktop sem chamadas a Kiro ou modelo, e correção de uma escolha inválida.
- `docs/implementation/pytest-0.2.1.txt`: suíte completa.
- `docs/implementation/assistants-evidence.json`: parser real Codex e MCP local; não equivale a homologação da sessão.
- [Codex: MCP e configuração por projeto](https://developers.openai.com/codex/mcp/).
- [Claude Code: conexão MCP e aprovação de projeto](https://code.claude.com/docs/en/mcp).
- [Claude Desktop: instalação de extensões locais](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop).

Para os detalhes de OAuth, snapshots, limites de busca, distribuição e pendências corporativas, veja [o manual de instalação](instalacao-documenta-works.md).
