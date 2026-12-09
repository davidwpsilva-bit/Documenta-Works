# Documenta Works — contrato do instalador 0.3.1

## Ajuda e diagnóstico

Se houver erro ou dúvida, consulte [AJUDA-PARA-IA.md](AJUDA-PARA-IA.md) antes de repetir setup, reinstalar ou alterar configurações. Identifique versão, ambiente, IA e ação; preserve segredos e diferencie evidência de hipótese. O guia acompanha a raiz da entrega.

Leia LEIA-ME.md/instalacao-automatica-mcp.md e INSTRUCOES-PARA-IA.md da entrega. Instale agente e MCP no escopo GLOBAL do usuário das IAs existentes. Não exigir projeto dedicado. Essa instalação global foi autorizada pelo usuário; preservar outras entradas por merge/backup. Não substituir entrada pessoal ou editada com o mesmo nome para forçar conclusão.

Use a janela Instalar-Com-Tela.cmd no Windows e bash install.sh --web no Linux/WSL. Confira Python3.12+, origem do pacote e hashes. Não pedir admin, alterar políticas, instalar outra IA ou tocar configs de outro usuário. Windows/WSL têm runtimes/cofres separados; diagnóstico de uma versão no WSL não autoriza misturar caminhos/credenciais.

Pode fornecer contexto temporário documenta-works-setup.json adjacente: schemaVersion1, assistant, expectedEmail, driveRoot, somente valores confirmados; omitir desconhecidos. Segredos/comandos desconhecidos são recusados. Arquivo é consumido após validação; se cancelar antes, limpar só o que você criou. Nunca distribuir contexto de uma pessoa para outra.

Pessoa faz login/consentimento Google e aprovação MCP. Não usar navegador automatizado/perfil descartável em login real; usar link da própria tela. Não procurar credenciais do piloto, cookies/senhas ou registrar URL OAuth. JSON Desktop corporativo vem da TI, não é token do usuário.

Após reiniciar, usar o atalho Abrir Documenta Works/documenta-works open. Não reinstalar ou repetir varredura/login sem necessidade. Configuração/inventário persistem; tokens ficam no cofre. Atualizar inventário é explícito. Verificar instalação é leitura, não modelo. Sessão real da IA precisa ser confirmada no aplicativo. Kiro3.x/Claude Desktop chat não são homologados por arquivos de configuração.

MCP exporta apenas find_documents, list_clients, inventory_status; acesso deve ser validado antes de metadados irem ao modelo. Não alterar Drive, ler conteúdo ou implantar RAG/AWS. Codex herda ferramentas/limites do pai, sem promessa de isolamento exclusivo. Não iniciar conversa paga automaticamente.

## Um JSON para cada solicitação

Chamadas MCP e ações da tela têm JSON sanitizado, retenção30dias para concluídos reconhecidos. Fora do MCP, use record-request como autorrelato quando permitido; se não for possível, declare a limitação e não invente registro de execução. Não logar perguntas/resultados/email/links/credenciais. Não anexar backups globais (podem conter segredos de outros MCPs).

Atualização repetida preserva dados e arquivos pessoais; desinstalação só remove itens próprios não editados, sem apagar cofre/inventário/runtime em uso. Relate bloqueio exato sem contornar política/ownership. Diferencie implementado, mockado, testado em máquina real e pendente.
