# Revisão das alterações no instalador0.3.0 — Python, lock e mensagens

Data: 2026-11-10T14:49:16.927803-03:00
Projeto: /home/davidwp/smart-folder-local-only

## Parecer

A direção das melhorias é útil, mas os ZIPs reconstruídos ainda não devem ser aprovados para distribuição. Revisão somente: nenhum arquivo de produto, configuração pessoal ou pacote foi modificado. Gerados apenas este relatório e log da suite. Não executado os.kill em Windows nem contra processo real; demonstrações de lock usam mock isolado.

## Achados por prioridade

### P1 — os.kill(pid,0) não é consulta segura no Windows

scripts/bootstrap_install.py:49-79, especialmente61. O novo tratamento de lock existente chama os.kill(int(pid_text),0) sem distinguir plataforma. Segundo a documentação oficial Python3.12, Windows usa TerminateProcess para sinais diferentes de CTRL_C_EVENT/CTRL_BREAK_EVENT. Portanto um PID ainda vivo e acessível pode ser encerrado na tentativa de verificar existência. Isso pode interromper a outra instalação; não é só uma questão de limpar lock órfão.

Fonte: https://docs.python.org/3.12/library/os.html#os.kill . Comportamento confirmado pela documentação, não por execução nativa/destrutiva. Substituir por consulta Windows de leitura ou lock de sistema liberado ao encerrar processo. Acesso negado/resultado desconhecido não deve ser tratado como processo morto.

### P1 — dependências fixadas impedem Python3.10

packaging/agent/pyproject.toml:9 anuncia >=3.10; bootstrap/preflight aceitam3.10 e tomli está declarado corretamente. Porém requirements.lock fixa pacotes que exigem >=3.11. METADATA local dos pacotes exatos conferida:

| Pacote fixado | Requires-Python |
|---|---|
| more-itertools11.2.1 | >=3.11 |
| pycparser3.12 | >=3.11 |
| pydantic-settings2.16.2 | >=3.11 |
| python-multipart0.0.33 | >=3.11 |
| rpds-py2026.9.1 | >=3.11 |
| sse-starlette3.6.0 | >=3.11 |
| starlette1.10.0 | >=3.11 |

mcp1.30.0 aceita >=3.10, mas declara dependências diretas pydantic-settings>=2.5.2, sse-starlette>=1.6.1 e starlette>=0.27 para Python<3.14. O bootstrap usa requirements.lock como constraint, logo essas dependências necessárias ficam presas às versões incompatíveis. Alterar só o requisito do projeto move a falha da pré-verificação para o pip. Não foi feita instalação real em3.10.

Troca datetime.UTC→timezone.utc e fallback tomllib→tomli são adequados como mudanças de código, mas não fecham compatibilidade. A análise de sintaxe de todos os módulos e scripts do produto com ast.feature_version3.10 não encontrou erro. Isso não substitui resolver dependências e executar MCP/OAuth/cofre nos interpretadores reais. Apenas Python3.12 está disponível neste ambiente; Python3.11 também não foi homologado nesta revisão. Mensagens em install.sh, PowerShell, fallback GUI e erro geral ainda citam3.12.

### P2 — recuperação de lock tem corrida entre concorrentes

scripts/bootstrap_install.py:59-64. Depois de ler PID antigo, outro instalador pode substituir o arquivo antes de unlink. Não há confirmação de identidade do arquivo/owner antes da remoção. Reproduzido em diretório temporário com mock: a consulta do PID antigo escreve um novo lock de outro proprietário e retorna ProcessLookupError; o instalador apaga esse lock novo, entra na região crítica e o remove ao terminar. Nenhum processo real sinalizado.

Usar exclusão mútua oferecida pelo SO ou recuperação com identidade consistente; não corrigir somente o caso Windows e deixar essa corrida.

### P2 — reconstruir0.3.0 não atualiza wheel de quem já tem0.3.0

scripts/bootstrap_install.py:430. A condição mesma versão + lançador existente reutiliza o runtime sem pip. Assim preflight/catalog/sync/tomli no wheel novo não chegam a instalações0.3.0 existentes. Bootstrap e GUI do ZIP novo podem rodar, mas o runtime continua antigo. O comportamento de idempotência é intencional; o erro é reutilizar o número da release para conteúdo diferente. Publicar correções como0.3.1 (ou outra versão nova) e testar upgrade0.3.0→nova, preservando configuração/cofre/inventário. Não sobrescrever release já entregue.

### P2 — diagnóstico de ZIP não cobre falha anterior à janela

scripts/Instalar-Com-Tela.cmd:8 lança installer_gui.pyw sem verificar arquivos adjacentes. installer_gui.pyw:8 importa bootstrap_install antes do try principal/worker. Se só o arquivo selecionado for extraído, o Python pode nem iniciar a janela; verify_bundle não será alcançado.

Reprodução em Linux com cópia somente de installer_gui.pyw e Python -I: exit1, ModuleNotFoundError de bootstrap_install, antes de qualquer handler de GUI. Não é teste real do Explorer Windows, mas comprova o caminho de falha em extração parcial. A melhoria atual exibe InstallerError depois que a janela abriu; não garante causa exata para qualquer bloqueio (pip/OSError seguem genéricos, corretamente sem despejar exceções potencialmente sensíveis). Validar presença dos arquivos no lançador ou ter tratamento de import anterior à janela. Testar fluxo real de duplo clique no ZIP e pasta extraída em Windows.

## Evidências positivas

- Os hashes informados conferem: entrega9ca2117b29783d5b269bcca59174c5a0a2af4626590bb4342d3e37302debc198; installer5bf33d74c3ea69e6df90b802fceb2a5b1b7499677ebb3c6bcec74ba0eb29d3e4.
- CRC dos dois ZIPs válido; manifesto23arquivos com todos os hashes internos corretos. Wheel declara0.3.0, Requires-Python>=3.10 e tomli2.2.1 condicionado a Python<3.11.
- Suite atual: **415 passed in19.44s**, Python3.12/Linux-WSL, log docs/implementation/pytest-review-alteracoes-030.txt. Ruff passou.
- Simulações de lock/extração parcial foram isoladas, sem Google, modelo pago, configuração pessoal ou processo Windows.

## Recomendação

Manter melhorias de datetime/tomli e mensagens seguras; corrigir lock Windows e concorrência antes de reenviar. Definir mínimo de Python conforme dependências e testar interpretadores reais (3.10 exige novos pins compatíveis). Lançar nova versão com upgrade real, sem reutilizar0.3.0. Os testes existentes passarem não anulam os problemas específicos encontrados.
