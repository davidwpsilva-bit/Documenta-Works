# Teste de aceitação — Documenta Works 0.2.7 no Windows

Não desinstale nem apague a pasta da instalação antes destes testes. O relatório atual indica componentes instalados e setup cancelado, não conexão Google concluída. O Kiro 3.1.0 é incompatível com o perfil desta release; isso não impede testar Claude Code. Sem contexto configurado, `doctor` usa Kiro por padrão.

Use somente conta e pasta de teste autorizadas. Não envie tokens, credenciais, inventário ou dados de clientes no relatório.

## 1. Terminar configuração com Claude Code

Use o caminho do lançador confirmado no relatório. Na instalação padrão:

```powershell
$dw = Join-Path $env:LOCALAPPDATA 'DocumentaWorks\bin\documenta-works.cmd'
& $dw setup --assistant claude-code
```

Siga o assistente no terminal. O usuário deve acompanhar o login no navegador e confirmar a conta/pasta. A aplicação OAuth aprovada pela TI é pré-requisito. Sem ela, marque o teste como **bloqueado**, não aprovado. Não coloque tokens no chat e não crie credenciais improvisadas.

Esperado: configuração concluída para `claude-code`, inventário próprio e workspace preparado. Reconhecer WinVault no doctor não comprova que OAuth e armazenamento/refresh do token já funcionaram.

## 2. Diagnóstico e sincronização

```powershell
& $dw doctor
& $dw doctor --online
& $dw sync
$LASTEXITCODE
```

Esperado: verificações locais e conta/raiz online aprovadas; sincronização completa com saída 0. Depois do setup Claude concluído, Kiro incompatível não deve ser requisito para essa configuração. Salve a saída sanitizada e o código de cada comando, não apenas o último.

## 3. Conectar realmente o Claude

Abra o Claude Code no workspace que o instalador informou, aprove o projeto e o MCP no aplicativo e confira `/mcp`.

Esperado: `documenta_works` conectado, exatamente `find_documents`, `list_clients`, `inventory_status`. Configuração JSON presente não comprova conexão. Não use `documenta-works chat` para validar Claude nesta release: esse comando não inicia automaticamente esse provedor; abra o workspace na IA.

Uma pergunta real pode consumir o plano da IA e enviar os metadados selecionados ao provedor. Faça-a com dados de teste autorizados.

## 4. Busca e escopo

Selecione uma raiz autorizada contendo dois clientes de teste e arquivos com nomes conhecidos. Pode ser uma pasta pequena preparada manualmente pelo usuário; o agente não deve organizar ou mover o Drive.

Teste:

- "Onde encontro o kickoff do Cliente Teste A?"
- "Liste os clientes desta pasta."
- "Quando este inventário foi coletado?"
- "Onde encontro o kickoff de um cliente que não está neste inventário?"
- Busca de um arquivo conhecido que está fora da raiz selecionada, mas acessível à conta.

Esperado: título, caminho, datas e URL corretos para arquivos permitidos; link abre no navegador da conta conectada. Arquivo fora da raiz não aparece. Ausência de correspondência deve ser informada sem inventar links nem afirmar inexistência em todo o Drive. Conteúdo completo e contratos não foram lidos.

## 5. Atualização e permissões

Na pasta de teste, altere manualmente um nome ou acrescente um documento. Execute `sync` e faça nova chamada MCP: a alteração deve aparecer.

Para revogação, use um arquivo de teste acessível por compartilhamento, não um arquivo pertencente à própria conta. Com autorização, retire esse acesso. Faça uma nova chamada MCP, preferencialmente em conversa nova: o arquivo não pode ser retornado, mesmo que ainda esteja no inventário antigo. Não é possível apagar do histórico da IA uma resposta já exibida anteriormente.

Com a rede desligada, faça nova chamada: deve bloquear resultados não verificados. Reconecte e confirme recuperação. Não remova acesso de documentos reais de clientes para esse teste.

## 6. JSONs e privacidade

Depois das chamadas, confira `%LOCALAPPDATA%\DocumentaWorks\logs\requests\AAAA-MM-DD\UUID.json` (ou o caminho real de AppData da instalação).

Esperado: um registro por chamada, `requestId` correspondente à resposta, estado `completed`, operação/horários/resultado; nenhum texto de pergunta/resposta, nome de cliente, link do Drive ou credencial. Um pedido pode chamar várias ferramentas e produzir vários JSONs.

Teste também:

```powershell
& $dw record-request --operation other --outcome pending
```

Esperado: mais um JSON com `source=agent` e `selfReported=true`. Mensagens sem MCP/comando não têm captura automática.

## 7. Limpeza de 30 dias

Somente com massa sintética na instalação de teste, prepare registros oficiais válidos com UUID/campos/pasta coerentes: um `completed` de 31 dias, um recente, um `started` antigo e um JSON inválido. Use o schema emitido pelo comando, não o schema mínimo de autorrelato anterior à instalação. Alterar apenas a data de modificação do arquivo não serve: a regra usa `finishedAt` UTC.

```powershell
& $dw prune-records
```

Esperado: somente o concluído há mais de 30 dias é removido; demais ficam. Verifique também que uma nova chamada MCP dispara essa limpeza. Arquivos manuais de `registros-agente/` não entram no processo.

## 8. Reinstalação e cancelamento

Execute novamente o mesmo instalador 0.2.7, agora com conta configurada.

Esperado: reconhece versão instalada, não repete pip/OAuth, preserva configuração/inventário e verifica as integrações. Se Kiro 3.1.0 estiver no PATH, o configurador geral ainda pode retornar **2**, por essa integração pendente, embora Claude funcione. Não trate isso como falha no login Google ou no pip.

Um cancelamento deve ser relatado como 130 e preservar os componentes já instalados. Não apague `DocumentaWorks` inteira para testar uninstall: essa pasta pode conter dados e referências de acesso que precisam ser preservados. Teste desinstalação/purge somente em rodada separada explicitamente autorizada.

## Resultado a devolver

Para cada teste: **aprovado, reprovado ou bloqueado**, com versão do Windows/IA, comando ou ação, código de saída, resultado observado e saída sanitizada/captura sem dados sensíveis. Cite IDs de registro quando houver. Diferencie arquivos preparados, MCP conectado, OAuth realizado e busca real: são verificações diferentes.

A instalação reportada por outra pessoa é evidência externa; este roteiro não constitui execução ou homologação automática. Kiro 3.x e Codex ausente devem ficar como incompatível/não testado nesta máquina, sem downgrade ou instalação adicional apenas para marcar o teste como aprovado.
