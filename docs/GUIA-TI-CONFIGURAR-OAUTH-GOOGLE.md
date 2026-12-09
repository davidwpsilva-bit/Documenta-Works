# Documenta Works — configurar OAuth Google como TI

Data da consulta às fontes: 09/11/2026. Procedimento para o cliente Desktop usado pelo instalador 0.2.7. Nenhum recurso foi criado automaticamente por este documento.

Atualização local 0.2.8: a TI pode incluir a configuração aprovada no ZIP com `prepare_company_package.py`, conforme `AUTOMATIZAR-INSTALACAO-OAUTH.md`. Isso elimina a solicitação manual de caminho. No modo manual, aspas externas e variáveis nativas agora são tratadas; as limitações citadas abaixo referem-se à 0.2.7.

## 1. Projeto, Drive API e Docs API

Entre no [Google Cloud Console](https://console.cloud.google.com/) com a conta que pode administrar o projeto. No seletor de projetos, crie ou escolha o projeto `Documenta Works`. Para aplicativo interno, o projeto precisa pertencer à Cloud Organization correspondente aos usuários. Permissão no Google Cloud e administração do Workspace são controles distintos.

Com o projeto selecionado, abra **APIs e serviços > Biblioteca**, procure **Google Drive API** e clique **Ativar**, caso ainda não esteja ativa. [Guia oficial Drive](https://developers.google.com/workspace/drive/api/quickstart/python)

Para a leitura de conteúdo da versão 0.3.7, habilite também **Google Docs API** no mesmo projeto. O fluxo do agente é buscar → ler Google Docs → responder com o link da fonte. [Leitura oficial de Docs](https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/get).

## 2. Tela de consentimento

Abra **Google Auth platform > Branding**. Clique **Get started** se aparecer. Informe nome `Documenta Works`, e-mail de suporte, contato técnico e conclua a configuração. Use contatos reais de suporte da sua organização. [Configuração oficial](https://developers.google.com/workspace/guides/configure-oauth-consent)

Em **Audience / Público-alvo**, escolha:

| Situação | Tipo |
|---|---|
| Usuários pertencentes à mesma organização Workspace do projeto | Internal / Interno, se disponível. |
| Conta pessoal ou usuários externos à organização do projeto | External / Externo; para o piloto, Testing com cada e-mail em Test users. |

Interno não aceita qualquer conta apenas porque você compartilhou uma pasta com ela. Em External/Testing, as autorizações e refresh tokens para este caso expiram em sete dias; isso serve para piloto, não para implantação definitiva. Aplicação externa em produção pode depender de verificação Google; publicar não garante aprovação. [Audiência e status](https://support.google.com/cloud/answer/15549945)

## 3. Escopo do MVP

Em **Data Access / Acesso a dados > Add or remove scopes**, quando disponível, declare somente:

```text
https://www.googleapis.com/auth/drive.metadata.readonly
https://www.googleapis.com/auth/documents.readonly
```

Se não aparecer na lista, use a opção de adicionar escopo manualmente. Salve. Em aplicações estritamente internas, o Google não exige listar os escopos como na configuração externa; o código do Documenta Works solicita somente esses dois escopos de leitura na versão 0.3.7. Não amplie para permissões de alteração do Drive.

O Google classifica esse escopo como **restrito**. O escopo de Drive permite leitura de metadados; documents.readonly permite ler Google Docs. As permissões do consentimento abrangem os documentos acessíveis à conta; a restrição à raiz selecionada é aplicada pelo nosso código, não pelo consentimento OAuth. [Escopos Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth), [consentimento interno](https://developers.google.com/workspace/guides/configure-oauth-consent).

## 4. Credencial Desktop

Em **Google Auth platform > Clients > Create client**, selecione **Desktop app / Aplicativo para computador**. Nome sugerido: `Documenta Works Desktop - Piloto Windows`. Crie e baixe o JSON na criação ou nos detalhes do cliente.

O JSON deve conter o objeto `installed`. Não use credencial `web`, API key, chave de service account ou arquivo de tokens. O fluxo Desktop usa navegador, PKCE e retorno em loopback; o instalador já implementa isso. Não configure um cliente Web para preencher URLs de redirecionamento. [Credenciais Desktop](https://developers.google.com/workspace/guides/create-credentials), [OAuth nativo](https://developers.google.com/identity/protocols/oauth2/native-app).

Guarde o arquivo como `google-oauth-client.json` e distribua a configuração aprovada pelo canal corporativo. Isso identifica o aplicativo; não substitui o login individual nem contém autorização prévia de cada pessoa. Não distribua tokens de usuário, dumps do cofre ou chaves de service account no pacote.

## 5. Se houver bloqueio do Workspace

No [Google Admin Console](https://admin.google.com/), use **Segurança > Controle de acesso e dados > Controles de API > Gerenciar acesso de apps > Configurar novo app**. Pesquise pelo **Client ID criado por você**, selecione o aplicativo e delimite a unidade organizacional do piloto.

Quando a política disponibilizar **Specific Google data / Dados específicos do Google**, autorize os escopos de metadados e leitura de Google Docs necessários e conclua. Não altere a política global de todos os aplicativos para resolver este piloto. A interface informa o privilégio administrativo necessário. [Procedimento oficial de controle de apps](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data).

A autorização administrativa do aplicativo e o acesso da pessoa à pasta são diferentes. A conta escolhida no navegador precisa conseguir abrir a pasta de teste por suas próprias permissões.

## 6. Conectar no computador do usuário

Coloque a configuração em uma pasta local acessível somente às pessoas apropriadas. Exemplo de instalação padrão:

```text
C:\Users\SEU_USUARIO\AppData\Local\DocumentaWorks\config\google-oauth-client.json
```

Abra o PowerShell desse usuário:

```powershell
$dw = Join-Path $env:LOCALAPPDATA 'DocumentaWorks\bin\documenta-works.cmd'
& $dw setup --assistant claude-code
```

No assistente:

1. Continue até a etapa Google.
2. Cole o caminho completo real do JSON, **sem aspas externas**. Não cole `%LOCALAPPDATA%`, `$env:LOCALAPPDATA` ou uma variável literalmente: esta versão não expande variáveis nesse campo.
3. Informe o e-mail da conta Google que a própria pessoa usará.
4. A pessoa faz login no navegador e concede o acesso ao aplicativo.
5. Informe o link da raiz de teste que essa conta consegue acessar.
6. Aguarde a sincronização e conclua o assistente.

O usuário faz o próprio login; não precisa enviar senha ou token à TI. Os tokens ficam no cofre individual. A versão 0.2.7 ainda pede o caminho do arquivo manualmente; autodetecção de configuração corporativa foi proposta, não implementada.

## 7. Validar

```powershell
& $dw doctor
& $dw doctor --online
& $dw sync
```

Confirme o código de cada comando. Abra o Claude Code no workspace preparado, aprove o MCP e confira `/mcp`. Faça busca de um arquivo de teste conhecido e confira o link. Não confunda arquivos de integração preparados com uma sessão conectada ou OAuth homologado.

## Diagnóstico rápido

| Sintoma | Conferir |
|---|---|
| `org_internal` | A conta não pertence à organização do projeto Internal. |
| Conta não autorizada para teste | Adicionar o e-mail real em Audience > Test users no app External/Testing. |
| `admin_policy_enforced` ou app bloqueado | Política Workspace e aprovação do Client ID correto. |
| Configuração desktop recusada | JSON baixado do cliente Desktop, com `installed`, arquivo completo e caminho correto sem aspas externas. |
| Retorno para `127.0.0.1` não conclui | O processo local deve continuar aberto; conferir navegador e controles locais de segurança. Não abrir porta para a rede. |
| Conta diferente da esperada | Selecionar no navegador a conta informada no assistente. |
| Pasta não acessível | Abrir o link na mesma conta; verificar compartilhamento. |

Estes itens são verificações, não causas diagnosticadas no ambiente. Não cole o conteúdo do JSON, tokens ou códigos temporários no chat. Para diagnosticar, informe somente etapa e mensagem sanitizada.
