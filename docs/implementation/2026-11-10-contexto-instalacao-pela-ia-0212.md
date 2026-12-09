# Documenta Works 0.2.12 — contexto temporário preparado pela IA

Data: 10/11/2026, America/Sao_Paulo. Projeto /home/davidwp/smart-folder-local-only.

## Objetivo e implementação

Ao receber o pacote, a IA pode informar campos já confirmados para reduzir perguntas à pessoa: assistant (codex/kiro/claude-code), expectedEmail, driveRoot. Criar documenta-works-setup.json com schemaVersion inteiro1 ao lado do instalador. Campos desconhecidos são omitidos, não inferidos de credenciais/Git/nome Windows. Configuração OAuth corporativa permanece no mecanismo aprovado anterior; não integra o contexto.

Novo módulo setup_context.py valida allowlist, tipos, email, raiz Drive, limite8KiB e arquivo regular. Recusa campos desconhecidos/segredos, symlink, arquivo grande e esquema inválido. Consumo só permite basename reconhecido e arquivo sem hardlinks; não remove arquivo pessoal com outro nome nem arquivo inválido. --context permite arquivo explícito; --consume-context remove o reconhecido após validação. Sem consume, preserva fonte. Erros sanitizados sem conteúdo fornecido.

Bootstrap e janela nativa detectam o arquivo adjacente, ou aceitam --context, e o encaminham para setup-web em instalação/reexecução/atualização. Contexto exige modo visual --web. CLI e servidor recebem apenas caminho, sem email/raiz nos argumentos. A tela recebe defaults no estado da sessão protegida, avisa sua origem e preenche apenas no carregamento inicial; polls não sobrescrevem correções da pessoa. Não altera conta, inventário ou arquivos persistentes, não autentica nem sincroniza automaticamente. Login Google, raiz válida, consentimento e aprovação MCP mantidos.

O contexto contém dados pessoais/metadados e é diferente dos JSONs operacionais de30dias: fonte normalmente consumida logo; defaults ficam na memória da sessão de até30min. Se cancelado antes da leitura ou inválido, a IA limpa somente o arquivo que criou. Sem tokens, cookies, senhas ou client_secret. Guia INSTRUCOES-PARA-IA.md ampliado e incorporado à entrega, além de AGENTS-INSTALADOR/LEIA-ME.

## Validação

Testes red confirmaram ausência do mecanismo/argumentos antes da implementação. Testes direcionados passaram após correção; uma inserção inicialmente atingiu native_options em vez de launch_web, foi detectada e corrigida antes da regressão final.

`pytest-0.2.12.txt`: **369 passed in18.11s**, dados sintéticos. Cobertura: prefill sem Google/configuração, campos secretos/desconhecidos/invalidos, consumo regular, preservação de arquivo pessoal, arquivo grande/symlink, CLI e transporte do caminho pelo bootstrap. Ruff passou.

`artefatos-mcp-0.2.12/results.json`: Chromium real headless WSL, config/contexto fictícios. Campos vieram preenchidos, editáveis e não foram sobrescritos após edição; arquivo consumido; sem erroJS/overflow em desktop/mobile. OAuthGoogle inteiramente simulado/interceptado, sem login real. Script de QA e capturas anexos. Janela Windows/contexto real ainda não homologados. Não alterar configurações pessoais nem documentos reais durante a validação.

## Entrega e limites

Wheel construído offline; bundle0.2.12 e entregaZIP+Markdown com hashes de integridade e CRC verificados. Não assinado/publicado. Genérico sem configuração OAuth real nem contexto de outra pessoa. Não incluir arquivo temporário de usuário em pacote corporativo compartilhado.

Próximo passo: no Windows do usuário, IA cria contexto apenas com valores confirmados, executa novo instalador, pessoa confere campos e faz login próprio. Se instalação falhar antes do setup, contexto pode permanecer; limpar apenas esse arquivo. Conhecer email/raiz não prova permissão ou identidade. Guia precisa ser seguido pela IA receptora; o instalador não consegue descobrir com certeza qual aplicativo forneceu uma conversa sem esse contexto explícito.
