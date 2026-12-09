# Documenta Works 0.2.9 — instalação e conexão com interface visual

Data: 10/11/2026. Projeto: `/home/davidwp/smart-folder-local-only`.

## Resultado implementado

Instalador nativo Tk (`scripts/installer_gui.pyw`) e atalho Windows `Instalar-Com-Tela.cmd`; preparação em segundo plano com barra indeterminada, etapas em linguagem simples e dicas. Configuração visual no navegador local (`browser_setup.py`, `setup_page.py`), aberta pelo bootstrap com `--web` ou pelo comando `setup-web`. Atalhos para reabrir a configuração. O terminal continua como alternativa da TI.

O usuário fornece configuração Desktop aprovada somente se ainda ausente, escolhe IA, conecta sua própria conta, informa raiz e prepara o inventário. Configuração corporativa do pacote é reaproveitada. Tela de espera no topo, spinner e dicas rotativas; nenhuma contagem ou nome de arquivo na mensagem normal. Não há percentual fictício ou previsão de duração. Não inicia aplicativo/modelo pago automaticamente; fornece instrução de abertura e preserva aprovação MCP nativa.

OAuth, cofre e sincronização reutilizam os módulos existentes. Busca somente metadados; não lê conteúdo, move, renomeia nem exclui documentos. O servidor da tela escuta apenas IPv4 loopback, tem sessão aleatória, Host/Origin obrigatórios para POST, CSP, limite de corpo e expiração de 30 minutos. Não recebe OAuth tokens na página. Ações geram JSON operacional `source=setup-ui`; polling não gera registros; retenção existente de 30 dias.

## Evidências

- `pytest-0.2.9.txt`: **336 passed in 16.81s**, suite completa sintética. Inclui servidor HTTP real local, bloqueio de Host/Origin, estado sem credenciais, falha sanitizada, concorrência, fluxo OAuth/sync com mocks, lançador e validação de URL local.
- Ruff: todos os checks passaram para src, tests, bootstrap, janela nativa, preparador e builders.
- `bash -n scripts/install.sh scripts/abrir-configuracao.sh`: passou.
- `artefatos-mcp-0.2.9/results.json`: navegador Chromium headless em Linux/WSL2, desktop 1440x1000 e mobile 390x844 sem overflow horizontal nem erros JavaScript. Upload Desktop sintético, registro sem valores e encerramento cancelado130. Loading validado com resposta de estado simulada; não representa inventário real.
- `setup-loading.png`, `setup-desktop.png`, `setup-mobile.png`: capturas sintéticas. `verify_ui.py` reproduz a validação com Playwright somente na infraestrutura de QA; não é dependência do produto.
- Wheel construído offline e arquivos de manifesto/CRC dos dois ZIPs verificados. Hashes publicados em `dist/SHA256SUMS-0.2.9` e `dist/SHA256SUMS-entrega-0.2.9`; integridade não autentica o publicador.

Um teste visual identificou dicas ainda ocultas; a ligação de estado foi corrigida e o navegador revalidado. A posição abaixo dos formulários também foi corrigida para exibir o loading no início. Uma alteração na importação de fixtures falhou na suite conjunta; as fixtures foram restauradas e a suite inteira passou novamente. Não houve alteração de credenciais, perfis pessoais ou documentos reais.

## Compatibilidade e pendências

| Ambiente/integração | Evidência nesta versão |
|---|---|
| Linux/WSL2, Python3.12 | testes reais locais e navegador headless |
| Windows launcher/rotas | mocks; janela Tk e atalhos não homologados em Windows nativo |
| OAuth Google / cofre / sync | mocks; nenhum consentimento ou Drive real nesta execução |
| Kiro/Codex/Claude | preparação existente preservada; nenhuma sessão real nova iniciada |

Kiro continua com restrição previamente documentada de versão homologada; esta alteração não homologa Kiro3.1.0. Python3.12+ e Tk são pré-requisitos da janela nativa; Linux visual exige navegador/sessão gráfica. No Windows, a saída0 do atalho indica abertura, não conclusão da instalação. Sem Tk, há mensagem e alternativa de bootstrap `--web`.

Próximo passo: TI prepara ZIP com Desktop OAuth aprovado, testa duplo clique em Windows, login próprio, sincronização numa raiz de teste e aprovação MCP. Testar também cancelamento/erro na janela e revogação de acesso no ambiente autorizado. Não distribuir como homologado antes disso. A UI é local, não constitui isolamento contra programas maliciosos executados no mesmo usuário.
