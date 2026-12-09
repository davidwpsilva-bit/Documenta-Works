# Documenta Works 0.6.16 — cliente, esclarecimento e PDFs

Data: 2026-11-17T13:35:22.728407-03:00
Projeto: /home/davidwp/smart-folder-local-only
Evolui [[2026-11-17-132937-codex-documenta-saga-arquitetura-diagnostico]].

## Alterações
Aliases de pastas internas não entram como clientes sem corresponder ao nível de cliente ou associação confirmada; mantém IDs/aliases existentes de cliente. Esclarecimento com nome canônico retoma pergunta pendente, incluindo assunto, enquanto nova pergunta, troca de conta e limpeza não reutilizam o pedido. PDF/Office com falta de escopo retorna content_authorization_required e metadados orientam reconexão; aviso genérico não afirma mais que PDF é formato sem leitura direta. Nova autorização solicita drive.readonly além dos escopos anteriores; credenciais antigas continuam aceitas sem inventar consentimento.

## Validação
Quatro regressões falharam antes da implementação e passaram depois. Testes adicionais de isolamento do esclarecimento e compatibilidade OAuth. Suíte completa: 819 passed in 53.81s; Ruff aprovado. Um teste de integração antigo exigia conjunto exato de escopos anterior e foi atualizado para a nova autorização; restauração de credenciais antigas mantida.
Execução read-only no Drive/inventário real: pergunta de arquitetura Analytics resolve apenas Grupo SAGA; PDF esperado retorna content_authorization_required. Não houve leitura do conteúdo do PDF nem chamada ao modelo.

## Pacote e instalação
ZIP: /home/davidwp/smart-folder-local-only/dist/documenta-works-installer-0.6.16.zip
Tamanho: 259242; SHA256: 210f9ffb7f0904320c40bdaff96e8b39a6bfd7b049b10110a05775c15beca9e1
Bundle checksums, CRC ZIP, fontes versus wheel e wheel versus runtime conferidos. Runtime ativo: /home/davidwp/documenta-works-teste/ambiente/.local/share/documenta-works/runtimes/0.6.16-1tt2nyez. Launcher --help aprovado; referências MCP Kiro/Codex atualizadas. Runtime anterior: /home/davidwp/documenta-works-teste/ambiente/.local/share/documenta-works/runtimes/0.6.15-qswj7fvn. Backup dos arquivos de ativação em /home/davidwp/documenta-works-teste/backup-0616-20261117-133457. config.json idêntico antes/depois; inventário e índice não alterados por esta implantação.

## Pendência
Processos abertos precisam ser reiniciados. Usuário deve reconectar Google e aprovar leitura de arquivos, depois atualizar/preparar índice e repetir pergunta. Não foi executada autenticação interativa, conversa real com Kiro ou rollback. A abrangência da busca no PDF depende ainda da extração, da autorização e da indexação; não afirmar arquitetura atual apenas pelo nome/data do arquivo. Reconexão pode depender da política OAuth corporativa para drive.readonly.
