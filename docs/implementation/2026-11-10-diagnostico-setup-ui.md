# Diagnóstico sanitizado das ações da interface

Em 10/11/2026, o relato recebido do teste Windows 0.3.0 demonstrou que o registro configure/setup-ui não distinguia as ações nem preservava a categoria da falha. Configuração ausente no doctor não determina a causa do erro do OAuth. Não foi acessada a sessão Windows nem realizada autenticação real nesta alteração.

Implementado no código-fonte: diagnostic opcional nos registros existentes, contendo somente action e errorCode de listas fechadas. A rota HTTP fornece a ação real (configure, connect, restore, sync, diagnose, repair ou shared). Categorias: timeout, permission, network, configuration, unexpected ou none. Não são copiadas mensagens de exceção, nomes de classes arbitrárias, URLs, conta, tokens ou conteúdo. São categorias técnicas, não diagnósticos de causa raiz; erros de bibliotecas não reconhecidos permanecem unexpected.

Falhas inesperadas exibem ação, categoria e requestId na interface. Os registros antigos continuam válidos. Registros com diagnóstico seguem a mesma retenção de 30 dias; campos desconhecidos são recusados. Fechar a janela continua fora do worker e não ganhou registro nesta alteração.

Arquivos: src/documenta_works/browser_setup.py, src/documenta_works/request_audit.py, tests/test_setup_diagnostics.py.

Validação: 27 testes passaram em 4,10 s no Python 3.12/Linux-WSL, cobrindo interface loopback, auditoria, retenção e privacidade. Ruff passou nos três arquivos. Dois testes novos falharam antes da implementação por ausência das interfaces esperadas. Nenhum acesso ao Google ou configuração pessoal foi usado.

Nenhum ZIP foi reconstruído e nenhuma instalação foi alterada. Antes de distribuir uma nova versão, corrigir os bloqueios de lock/compatibilidade documentados em 2026-11-10-revisao-alteracoes-python-lock-030.md e publicar versão nova. A investigação da falha Windows depende de reprodução observada com esta instrumentação; os registros antigos não permitem recuperar a exceção perdida.
