# Documenta Works 0.2.11 — Codex Windows e login no mesmo navegador

Data: 10/11/2026, America/Sao_Paulo. Projeto /home/davidwp/smart-folder-local-only.

## Evidência e diagnóstico

Usuário confirmou Codex/Windows, recebeu aviso genérico exigindo Kiro e relatou outro perfil Chrome. Confirmado no código: check_assistant ocultava qualquer blocker com mensagem fixa sobre Kiro; detect_assistants/preflight consideravam apenas o binário do PATH, executando o nome curto em vez do caminho resolvido. Aplicativo Codex sem CLI não era reconhecido. Isso comprova defeitos no diagnóstico e cobertura; a causa específica da detecção no Windows do usuário não foi confirmada. A interface enviada não estava acessível deste WSL; sua URL de sessão não foi guardada neste relatório.

## Implementado

- Erros da tela mostram IA selecionada e blockers específicos; Codex não exige Kiro.
- Resolve caminho do executável (incluindo locais usuais standalone/npm no Windows) e usa-o no teste de versão. Não modifica PATH nem instala IA.
- Sem CLI Codex, consulta somente pacote atual OpenAI.Codex com Get-AppxPackage, sem admin/-AllUsers. Cache evita repetir a consulta a cada polling. Presença do pacote permite preparar export de projeto; não prova sessão MCP. Em modo aplicativo, a tela mostra pasta para adicionar como projeto em vez de comando CLI.
- Seleção da IA não é desabilitada por uma detecção incompleta; a validação ocorre ao continuar. Kiro mantém seu requisito de versão próprio.
- No setup visual, OAuth publica URL HTTPS accounts.google.com validada na sessão efêmera local e a página exibe Continuar login no Google. Clique abre aba do mesmo contexto do navegador; não usa abridor do sistema novamente. Link é apagado do estado ao terminar/falhar a tentativa. CLI mantém o abridor anterior.
- Copiar link desta tela permite à pessoa continuar no Chrome onde a conta Dati já está conectada caso abertura inicial tenha escolhido outro perfil. Não se promete identificar universalmente qual janela já está aberta.
- Versão do runtime fica visível. Atualizar arquivos/refresh não altera servidor antigo: é necessário encerrar a página/processo anterior e executar o instalador novo.

A URL de autorização exposta ao navegador contém parâmetros de OAuth e dica de e-mail, não access/refresh tokens. Não entra no registro operacional, não é impressa, e existe somente na sessão local protegida. Mantidos PKCE, state, cofre, conta esperada e consentimento Google. Nenhuma operação em Drive real realizada.

## Validação

Testes red antes da mudança: cinco falhas reproduziram ausência de mensagem específica, link OAuth, caminho resolvido e suporte ao app. Após implementação: 24 testes direcionados passaram; depois adicionados testes da consulta Appx. Suite completa: **357 passed in 20.64s**, `pytest-0.2.11.txt`. Ruff passou. Descoberta Appx/rotas Windows apenas mocks.

`artefatos-mcp-0.2.11/results.json`: navegador real Chromium headless WSL2 com config fictícia; desktop1440x1000/mobile390x844 sem overflow ou erroJS. Link Google totalmente interceptado, sem rede, abriu popup com o mesmo BrowserContext. Capturas e script verify_ui.py disponíveis. Não é login Google real nem teste nativo Windows.

Entregas: dist/documenta-works-entrega-0.2.11.zip e instalador0.2.11, wheel e manifestos de integridade. Sem publicação, assinatura de publicador ou OAuth corporativo real embutido no genérico.

## Pendências

Homologar no Windows do usuário: detecção da instalação real Codex, clique login com Google real, adicionar pasta preparada ao aplicativo/confiar projeto e conexão MCP. Appx bloqueado por política, instalação em diretório customizado ou CLI não executável ainda podem precisar da TI; o novo erro deve mostrar a categoria exata. Sem declarar plataforma/sessão homologada. Preservados perfis pessoais e documentos.

Fontes oficiais consultadas pela skill OpenAI Docs: [Windows deployment](https://learn.chatgpt.com/docs/enterprise/windows-deployment) (pacote OpenAI.Codex e diretório padrão CLI), [MCP](https://learn.chatgpt.com/docs/extend/mcp) (config de projeto confiável compartilhada por app/CLI), [Windows app](https://learn.chatgpt.com/docs/windows/windows-app). Referências suportam o desenho; não comprovam instalação no PC do usuário.
