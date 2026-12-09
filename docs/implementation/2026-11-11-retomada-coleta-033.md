# Documenta Works 0.3.3 — checkpoint e retomada

Data: 2026-11-11, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.

## Problema confirmado

A versão 0.3.2 escrevia candidato incompleto, mas não persistia fila nem estado de conclusão das pastas. Uma nova execução reconstruía a coleta desde a raiz. Um registro inválido interrompia também os itens seguintes daquela pasta. Reprodução: novos testes falharam antes da implementação por perda de progresso e ausência de retomada.

## Implementação

- `sync_checkpoint.py`: SQLite da biblioteca padrão, metadados e fila separados por conta/escopo, arquivo com permissões locais restritas; commits periódicos (até 100 registros) e ao finalizar cada pasta. Contexto arbitrário de credenciais não é copiado para esse banco.
- `sync.py`: pastas concluídas são reutilizadas; falhas de registro permitem continuar os próximos itens, deixando a pasta pendente para nova tentativa. A pasta interrompida pode ter sua listagem reaberta; IDs são deduplicados. Itens removidos durante a interrupção saem do candidato quando a pasta é relida com sucesso. Somente snapshots completos são promovidos. Uma atualização após coleta completa inicia uma coleção nova.
- A identidade e a raiz são revalidadas antes da retomada; a cadeia atual dos pais é verificada nas pastas visitadas. A busca MCP mantém validação online individual de resultados.
- `browser_setup.py`: contexto não secreto em `pending-sync.json`, com referências de cofre, preservando `config.json` válido até a conclusão. Retomada também funciona na primeira instalação incompleta. Estado de integração pendente permite repetir o MCP sem reler uma coleta completa.
- `setup_page.py`: botão **Retomar coleta pendente**, disponível após reabrir a tela. Limites e comportamento registrados em AJUDA-PARA-IA.md.
- `preflight.py`: importação de sqlite3 incluída na verificação do Python efetivo.

## Revisão e correções

Revisão independente identificou dois casos: falha na integração refazia a coleta completa; encerramento forçado deixava o lock antigo bloqueando a leitura do checkpoint. Ambos foram reproduzidos com testes que falharam antes da correção e passaram depois. O teste de encerramento mata apenas o subprocesso sintético criado pelo próprio teste, confirma exclusão enquanto ele está vivo e retomada depois da morte.

A sincronização agora usa lock do SO, com marcador persistente e liberação ao fechar o descritor, sem consultar/sinalizar PIDs. O marcador não é apagado para evitar corrida de inodes. Locks de formato legado continuam bloqueados para revisão humana. Não foi alterado o lock do instalador nem o mecanismo genérico de outras operações. No Windows, usa msvcrt.locking não bloqueante; referência oficial: https://docs.python.org/3/library/msvcrt.html#msvcrt.locking . A execução nativa Windows permanece pendente.

## Validação executada

- Suíte final: **453 passed in 20.01s** (`PYTHONPATH=src .venv-agent/bin/python -m pytest -q`). Ruff: **All checks passed**.
- Testes de rede transitória, registro inválido seguido de arquivo válido, listagem interrompida, SystemExit, processo morto, bloqueio contra concorrente vivo, deduplicação, mudança de conta/escopo, nova coleta após completar e preservação de inventário/configuração anterior.
- Reabertura de controller com coleta inicial incompleta, retomada sem novo OAuth e retry de integração sem recolher arquivos.
- Chromium com servidor HTTP/CSP real e dados Google sintéticos: fluxo normal passou; modo `DOCUMENTA_TEST_RESUME=1` falhou uma pasta, exibiu botão de retomada, recarregou a página e concluiu pela retomada. Sem erros JavaScript ou overflow mobile. Ferramentas: `tools/check_setup_ui.cjs`, `tests/setup_ui_fixture.py`.
- Wheel da 0.3.3 comparado byte a byte à fonte. MCP stdio inicializou as três ferramentas de leitura no pacote extraído, sem consultar Google ou modelo.
- CRC dos dois ZIPs e 24 hashes do manifesto interno conferidos. Seis ZIPs de 0.3.0/0.3.1/0.3.2 com hashes preservados.

## Artefatos

- `dist/documenta-works-entrega-0.3.3.zip`: SHA-256 `794454169daef7c3e9eb64b577e3b07271560e2e96355a16d4bc3ddb21eb2b7c`.
- `dist/documenta-works-installer-0.3.3.zip`: SHA-256 `ab08416d033a397bdb906cecf3b51eb6d74f762795c216ec2f6d2f3c719b0e9e`.
- Checksums nas sidecars SHA256SUMS da 0.3.3. Pacotes genéricos sem OAuth corporativo, dados pessoais ou credenciais. Não publicados externamente.

## Limitações

Retomada se aplica a coletas iniciadas com checkpoint na 0.3.3; candidatos antigos não possuem fila recuperável. Uma queda abrupta pode repetir o último lote ou reabrir a pasta interrompida. Limites de tempo/volume continuam ativos; acesso negado exige resolver permissão, sem ignorar pendências para declarar completude. Os dados coletados ao longo de uma retomada podem ter momentos diferentes, por isso o acesso atual continua obrigatório nas consultas.

Verificação de integridade do instalador permanece estrita; esse recurso não permite prosseguir com pacote corrompido. A instalação pessoal não foi alterada. Windows nativo, Google/OAuth reais e MCP em uma sessão real de IA seguem sem homologação nesta tarefa.
