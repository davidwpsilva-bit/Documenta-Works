# Documenta Works 0.3.0 — preparar uma vez e distribuir

## O que a TI faz uma vez

1. Crie/aprove o cliente Google OAuth **Desktop** e baixe o JSON, conforme `GUIA-TI-CONFIGURAR-OAUTH-GOOGLE.md`. Não use tokens, chave de service account ou JSON de cliente Web.
2. Extraia o instalador 0.3.0 em uma pasta local. Ele contém `prepare_company_package.py` e `desktop_oauth.py`, sem dependências extras para preparar o pacote.
3. Dentro dessa pasta, execute com Python 3.12+:

```powershell
python .\prepare_company_package.py --oauth-client "C:\CAMINHO\google-oauth-client.json" --output ".\documenta-works-empresa-0.3.0.zip"
```

No Linux/WSL:

```bash
python3 ./prepare_company_package.py --oauth-client "/caminho/google-oauth-client.json" --output "./documenta-works-empresa-0.3.0.zip"
```

Use o caminho real de um arquivo local; não cole o conteúdo no chat. O preparador verifica os hashes do pacote de origem, aceita só configuração Desktop com endpoints Google, rejeita arquivos de tokens e inclui `oauth/google-oauth-client.json` no novo ZIP com hash atualizado. Não modifica o JSON original ou pacote anterior; recusa sobrescrever ZIP existente. Inclui apenas os arquivos do manifesto, não inventários, registros ou arquivos avulsos ao lado do instalador.

4. Distribua o ZIP corporativo por canal aprovado e mantenha o controle da audiência/permissões do aplicativo Google. O JSON pode conter `client_secret` de cliente Desktop; ele identifica o aplicativo público, não é autorização/token de usuário. Nunca inclua tokens, cofre ou credenciais de outra pessoa.

O ZIP genérico **não contém configuração Google real**. Sem preparar esse ZIP corporativo, o setup ainda precisará receber o arquivo manualmente.

## O que a próxima pessoa faz

1. Extrai o ZIP corporativo e executa `install.sh` ou `Install-DocumentaWorks.ps1`.
2. Autoriza a preparação dos componentes, cujos caminhos e efeitos são apresentados pelo instalador.
3. O script importa a configuração Desktop para o diretório próprio do usuário. O setup a encontra sem pedir caminho nem gravação manual do JSON.
4. Se houver exatamente uma CLI compatível, ela é selecionada automaticamente. Com várias, o assistente pergunta a preferência. Kiro incompatível não é escolhido como padrão se houver alternativa compatível.
5. A pessoa informa a conta Google esperada, faz login/consentimento no navegador e informa a raiz autorizada. Esses dados não são predefinidos para todos os usuários.
6. Aprova o projeto/MCP na interface da IA quando solicitado. O instalador não edita aprovações pessoais para contornar o prompt.

O assistente permanece guiado, com etapas e possibilidade de cancelar. Não é instalação silenciosa, SSO sem consentimento nem garantia de login automático. A permissão para executar arquivos e o login do sistema operacional são do usuário; a IA não deve solicitar uma nova autorização para cada leitura reversível já autorizada, mas deve respeitar bloqueios da ferramenta e informar o motivo sem contornar.

## Instalação existente e alternativas

A configuração local válida já existente é preservada, inclusive se for diferente da incluída no pacote. Não há troca silenciosa de aplicativo Google/conta. Reveja explicitamente a configuração quando a TI quiser migrar clientes OAuth. Atualizar componentes não repete setup de uma conta já configurada.

Também é possível provisionar só essa configuração em uma instalação 0.3.0:

```text
documenta-works import-oauth --file "CAMINHO_COMPLETO_DO_JSON"
documenta-works setup --assistant claude-code
```

O comando é independente do OAuth do usuário: prepara o aplicativo, não autentica. Em Windows sem PATH, use o lançador `.cmd` pelo caminho completo. Caminhos manuais no setup agora aceitam aspas externas e expansão de variáveis nativas do sistema. Não procuram arquivos em Documents/Downloads nem escaneiam diretórios pessoais.

## Registros e limites

`AGENTS.md`/`CLAUDE.md` continuam no pacote. O MCP continua com três ferramentas, JSON operacional e retenção de 30 dias. Não registre conteúdo de configuração, perguntas, nomes de clientes, caminhos de documentos ou tokens. Sem leitura de conteúdo ou alteração do Drive.

Preparação, importação e seleção de IA são testáveis com configuração sintética. Autenticação Google real, aprovação do aplicativo Workspace e consentimento da conta dependem do ambiente. Este pacote não inclui um aplicativo Google criado ou aprovado automaticamente; Windows nativo desta alteração e sessões dos provedores exigem homologação.
