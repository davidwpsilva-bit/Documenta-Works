# Documenta Works 0.4.0 — busca semântica local e retomada

## O que o instalador entrega

**Na 0.4.0, a busca de contexto usa embeddings multilíngues gerados no computador de cada pessoa.** Perguntas naturais encontram trechos por significado, sem exigir as mesmas palavras. O modelo ONNX público é baixado uma vez pelo instalador; não há API paga de embeddings. Os vetores e referências ficam cifrados por conta/pastas, com chave no cofre nativo; texto, título e link não são salvos no índice. A IA continua recebendo os trechos selecionados da resposta.

Depois de conectar Google e preparar o inventário, clique em **Preparar/continuar índice semântico**. O preparo lê Google Docs das pastas escolhidas e salva progresso por documento, em lotes de até100. Se parcial, clique novamente para continuar. Apenas reabrir a tela ou perguntar não inicia uma varredura integral. Na IA, é possível pedir explicitamente preparar o índice usando `prepare_context_index`.

Reabra a sessão da IA e confira seis ferramentas: `find_documents`, `list_clients`, `inventory_status`, `read_document`, `search_context`, `prepare_context_index`. `search_context` recebe a pergunta natural. Sem índice/modelo disponível, pede preparo; não substitui por pesquisa lexical. Na resposta, relê Google Docs e valida acesso atual, versão e hash do trecho antes de citar a fonte.

A instalação requer rede para PyPI e download do modelo público (aproximadamente220MB). Consultas e geração de embeddings usam o modelo local já preparado, sem enviar documentos à Hugging Face. Google e a IA escolhida continuam precisando das conexões usuais. CLI de suporte: `documenta-works prepare-model` e `documenta-works index-context --max-documents 100`. Sem novo escopo Google além da0.3.7; quem ainda não concedeu leitura Docs deve reconectar.

## Histórico: busca lexical da 0.3.8

Na 0.3.8, perguntas por assunto usam **search_context**: pesquisa de texto no Drive, leitura atual de Google Docs e trechos com links. O assunto pode aparecer só no corpo, sem constar do título. Extraia palavras-chave da pergunta; sinônimos podem exigir outra consulta. É busca lexical, sem embeddings nem cópia local de conteúdo. Resultados dependem do índice Google, inventário autorizado e limites por consulta; cobertura parcial é informada. São cinco ferramentas: `find_documents`, `list_clients`, `inventory_status`, `read_document`, `search_context`.

Uma instalação local por usuário do conector Google Drive/MCP e um agente **documenta-works** no escopo global das IAs detectadas. Não exige projeto dedicado. Não instala assinatura, Codex/Claude/Kiro ou serviço de nuvem. O agente busca por metadados, lê Google Docs sob demanda e responde com o link da fonte. Não movimenta, renomeia ou exclui documentos.

Para atualizar uma instalação anterior, extraia todo o ZIP e execute **Instalar-Com-Tela.cmd** no Windows ou **install.sh** no Linux/WSL. A atualização prepara um runtime novo e mantém a configuração e o inventário. Reabra a IA e confirme `find_documents`, `list_clients`, `inventory_status`, `read_document` e `search_context` no MCP. Reconecte Google no passo 2 para autorizar a leitura de Docs; o token antigo continua válido apenas para metadados. A TI deve habilitar Google Docs API e aprovar o escopo quando necessário. A leitura inicial atende Google Docs; outros formatos ainda não são interpretados.

| IA | Registro global MCP padrão | Agente global |
|---|---|---|
| Codex | ~/.codex/config.toml | ~/.codex/agents/documenta-works.toml |
| Claude Code | ~/.claude.json, mcpServers | ~/.claude/agents/documenta-works.md |
| Kiro CLI | ~/.kiro/settings/mcp.json | ~/.kiro/agents/documenta-works.json |

Respeita CODEX_HOME, CLAUDE_CONFIG_DIR e KIRO_HOME quando definidos. São configurações do usuário, não de todos os usuários do computador. Políticas corporativas e definições locais de projeto podem sobrepor as globais. A descoberta/sessão real de cada aplicativo ainda precisa de homologação. Claude Desktop de chat não equivale a Claude Code: permanece com export orientativo, sem anunciar extensão nativa instalada.

## Instalar ou atualizar

Windows: extraia o pacote aprovado e abra **Instalar-Com-Tela.cmd**. Clique **Instalar e continuar**. Python3.12+ com Tk e uma IA já instalada são pré-requisitos. Não requer administrador, não altera PATH e não instala componentes de sistema silenciosamente. O retorno0 do atalho significa lançamento da janela, não conclusão.

Linux/WSL com navegador/sessão gráfica: `bash install.sh --web`. Alternativa da TI no Windows: `Install-DocumentaWorks.ps1 --web`. Fluxo de terminal permanece disponível sem --web.

A instalação verifica hashes, prepara runtime isolado/dependências fixadas e registra agentes/MCPs globais. Atualização preserva configuração, inventário, cofre e runtime anterior. Mesma versão não repete pip nem login; verifica integrações e atalho. Entrada com nome documenta_works/documenta-works já existente e sem propriedade comprovada é preservada e reportada, nunca substituída silenciosamente.

Antes de modificar configuração global compartilhada, cria backup privado em config/global-backups. Esses backups podem conter outros ajustes pessoais: não envie seus conteúdos ao chat ou suporte. TOML mantém comentários e campos fora do bloco gerenciado; JSON mantém os demais campos. Registro separado guarda apenas nossas entradas e hashes. Edições pessoais nas nossas entradas/agentes bloqueiam atualização automática desses itens. Erros no registro fazem rollback da alteração. Há comparação antes da gravação; programas externos que escrevem simultaneamente continuam exigindo cuidado operacional.

Exports locais antigos que pertencem comprovadamente ao instalador são removidos na migração Codex/Claude; versões editadas são preservadas. No Kiro, migração local só após validação do agente global. Projetos pessoais não são vasculhados nem modificados.

## Primeira conexão

A TI pode distribuir um pacote corporativo com o JSON Desktop OAuth aprovado (AUTOMATIZAR-INSTALACAO-OAUTH.md). Cada pessoa conecta sua própria conta, informa e-mail esperado e raiz autorizada. Sem o arquivo corporativo, seleciona o JSON fornecido pela TI na tela. Nunca cole tokens/senhas no chat.

Clique Conectar com Google e depois Continuar login no Google: link oficial aberto a partir desta página. Se a página abriu no perfil Chrome errado, Copiar link desta tela permite continuar no perfil já conectado. Perfil corporativo é preferência de navegação, não controle de autorização. PKCE, state e identidade esperada continuam sendo conferidos.

A pessoa escolhe a pasta e clica Preparar minha busca. Só metadados e subpastas da raiz; atalhos não são seguidos. Coleta incompleta não substitui a última válida. A IA verifica acesso atual antes de retornar resultados; inventário salvo não concede acesso revogado.

## Depois de desligar ou fechar

No Windows, procure **Documenta Works → Abrir Documenta Works** no menu Iniciar. O atalho VBS abre Python sem console; políticas que bloqueiam scripts podem exigir alternativa da TI. No Linux/WSL com launcher gráfico há uma entrada .desktop. WSL sem launcher gráfico usa `documenta-works open` ou o lançador instalado pelo caminho completo.

O atalho executa `open`, não o instalador. A página mostra última coleta salva e botão **Continuar com minha configuração**. Esse botão lê o cofre e valida conta/raiz, sem novo login ou nova varredura se a autorização continua utilizável. **Atualizar inventário** é ação separada. **Verificar instalação** testa versão, arquivos globais e descoberta MCP sem chamar modelo. **Usar na minha IA** mostra instrução/comando; não inicia conversa paga. **Alterar conta ou pasta** expande o formulário quando necessário.

O endereço127.0.0.1 muda a cada abertura e expira em até30min; não salve essa URL como atalho permanente. O MCP stdio é iniciado pelo aplicativo de IA, não depende da página permanecer aberta nem de um servidor24h. Desligar para os processos, não apaga instalação/configuração/inventário/cofre. Credencial inválida/revogada ou cofre inacessível pode exigir reconexão; não há garantia de login eterno.

| Dado | Armazenamento |
|---|---|
| Preferências, conta/raiz e referências | config.json persistente, sem tokens |
| Inventário completo | contexts/<hash>/inventory_latest.json persistente |
| Tokens/segredos | cofre nativo por usuário |
| Registros operacionais | JSON sanitizado por chamada/ação; concluídos reconhecidos limpos após30dias |
| Contexto de preenchimento da IA | JSON temporário consumido; não substitui os dados persistentes |

CSV seria apenas exportação; não é necessário para retomar. Não trocar de ambiente Windows/WSL copiando credenciais. Cada ambiente usa seu runtime, configuração e cofre.

## A IA pode preparar campos

Crie documenta-works-setup.json junto do instalador com schemaVersion1 e campos opcionais assistant, expectedEmail, driveRoot. Somente valores já confirmados; omitidos são preenchidos pela pessoa. Nada é consultado automaticamente por esse contexto. O arquivo é validado e consumido ao abrir a tela; se inválido ou cancelado antes da leitura, a IA limpa só o arquivo que criou. Nenhum token, cookie, senha ou client_secret é aceito.

Instalação pronta: `documenta-works setup-web --context CAMINHO --consume-context`. Consumo exige nome exato documenta-works-setup.json e arquivo regular sem links. Sem consume-context, preserva fonte. Campos permanecem editáveis. Veja INSTRUCOES-PARA-IA.md na entrega.

## Comandos da TI

```text
documenta-works open
documenta-works check-assistant --assistant codex
documenta-works auto-install
documenta-works integrate --assistant codex
documenta-works doctor
documenta-works doctor --online
documenta-works sync
documenta-works uninstall
```

No Windows, se o comando não estiver no PATH, use o lançador em %LOCALAPPDATA%/DocumentaWorks/bin/documenta-works.cmd. Instalador não altera PATH.

Falha de Codex nativo tenta aplicativo e até4distribuições WSL já instaladas, com timeout5s por comando. Pode iniciar distribuição parada; não instala WSL. Codex encontrado só no WSL não valida runtime Windows; execute o instalador dentro do ambiente escolhido. Kiro continua restrito ao perfil/engine2.20.1/v2 validado; 3.x não é homologado automaticamente.

## Segurança e validação

Tela loopback127.0.0.1 com sessão aleatória, Host/Origin e CSP, sem CDN ou acesso externo. URL OAuth temporária no estado da página não contém access/refresh tokens e não é auditada. JSONs de chamadas MCP/ações da tela não guardam perguntas, resultados, e-mail, raiz ou credenciais. Pedidos fora do MCP podem ser registrados como autorrelato pelo record-request, sem prometer interceptação de toda mensagem do aplicativo.

Claude/Kiro têm agente com ferramentas restritas às três de leitura. Agente Codex herda permissões/ferramentas do pai; instrução de usar somente este MCP não é sandbox exclusivo. O registro MCP limita suas ferramentas exportadas; não remove ferramentas pessoais do aplicativo.

Desinstalação remove somente integrações/atalhos próprios e não editados, preservando os demais campos, inventário, cofre e runtime em uso. Configuração desconhecida é preservada. Não revoga OAuth remotamente.

A matriz real, testes e pendências estão no relatório0.3.0. Windows nativo, Google real e sessões pagas das IAs não são comprovados pelos testes sintéticos. Hashes detectam corrupção, não autenticam o publicador; use canal aprovado da TI. Não há publicação/assinatura corporativa nesta entrega.

Referências: [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp), [agentes Codex](https://learn.chatgpt.com/docs/agent-configuration/subagents), [Claude MCP](https://code.claude.com/docs/en/mcp#user-scope), [agentes Claude](https://code.claude.com/docs/en/sub-agents), [Kiro MCP](https://kiro.dev/docs/mcp/configuration/).

Após a primeira instalação, feche e reabra sua IA para carregar o novo agente e o MCP globais. Depois, poderá usar qualquer projeto permitido pela política da IA. Isso não exige reinstalar ou repetir login Google.
