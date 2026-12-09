# Codex no WSL — reprodução da falha de detecção

10/11/2026, America/Sao_Paulo. Investigação local, sem alterar produto, perfis pessoais, navegador ou pacotes. Sem login Google, sincronização ou chamada de modelo.

O executável encontrado neste ambiente é /home/davidwp/.local/bin/codex. Sua consulta --version retornou codex-cli 0.167.0, código 0, tanto no ambiente normal quanto com HOME e CODEX_HOME temporários.

Executado o preflight real usado pela interface, com quiet_run e três ambientes. Evidências sanitizadas em 2026-11-10-codex-path-reproduction.json:

1. HOME temporário + PATH original: versão 0.167.0, sem bloqueios.
2. HOME temporário + PATH mínimo de diretórios do sistema: native.status=not_found, reproduz exatamente “Codex não validado neste Linux/WSL”.
3. Mesmo HOME temporário + /home/davidwp/.local/bin explicitamente no PATH: versão 0.167.0, sem bloqueios.

Confirmado: a ausência do diretório do executável no PATH causa essa mensagem. HOME temporário sozinho não reproduz a falha neste ambiente. A mensagem atual não distingue binário ausente de falha na execução/versão. O erro ocorre no preflight antes do OAuth; falta de configuração OAuth é outro bloqueio independente.

Hipótese forte, não causa raiz confirmada da sessão relatada: o lançamento não interativo via wsl.exe recebeu PATH diferente. Nenhum processo setup-web ainda estava disponível em /proc para confirmar o ambiente original; o comando relatado e a captura visual não fornecem essa evidência. Falha/timeout do executável também pode resultar na mensagem genérica.

Próximo passo: relançar o ensaio no mesmo WSL, mantendo o HOME e diretórios de IA isolados, mas preservando explicitamente o PATH aprovado que contém o Codex. Não trocar HOME de volta ao real para contornar o teste e não instalar MCP no Windows a partir do WSL implicitamente. Rodar Verificar instalação e conferir native.status/exitCode antes de autenticar. Se persistir, coletar esses campos no processo do servidor, sem copiar variáveis sensíveis ou mensagens brutas.
