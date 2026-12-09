# Retenção automática dos registros JSON — 0.2.7

Data: 09/11/2026, America/Sao_Paulo. Projeto: `/home/davidwp/smart-folder-local-only`.

Implementada a autorização para excluir registros operacionais antigos. `RequestJournal.begin` executa limpeza antes de um novo registro; o instalador/atualizador também chama `prune-records` ao preparar integrações. O comando local pode ser executado diretamente, sem configuração Google, OAuth ou modelo.

## Regra e limites

Somente arquivos JSON do schema 1 reconhecido, com UUID consistente, versão, origem e campos controlados, estado `completed` e conclusão **anterior a agora menos 30 dias**, são candidatos. Exatamente 30 dias é preservado. Usa UTC e `finishedAt`, não `mtime`. Datas devem ser válidas, com timezone e ordenação consistente; a pasta deve corresponder à data UTC de início.

A varredura se limita às pastas de datas diretamente no diretório oficial de registros. Não segue links; arquivos com hardlink, tamanho inesperado, campos desconhecidos, JSON inválido, registros em andamento ou alterados durante a verificação são preservados. Não limpa inventário, credenciais, outros diretórios nem arquivos manuais pré-instalação em `registros-agente/`. Pastas de datas vazias não são removidas.

Falhas de exclusão são contabilizadas; não impedem novo registro se sua pasta atual for gravável. O comando retorna 1 quando houver falha de filesystem. O instalador mostra aviso de limpeza pendente sem converter uma atualização bem-sucedida em falha. Não existe cron/serviço: fechado o programa, os arquivos permanecem até o próximo uso. Não há garantia de tamanho máximo para arquivos preservados por segurança.

## Evidências

- **305 passed in 14.94s**, `pytest-0.2.7.txt`.
- Ruff 0.15.0 e `bash -n scripts/install.sh`: exit 0.
- Testes: limiar de 30 dias, início de registro disparando limpeza, schema/datas inválidos, arquivos de terceiros e simbólicos, falha de permissão, comando sem Google e chamadas concorrentes preservando novos registros.
- Atualização real 0.2.6 → 0.2.7 em HOME sintético WSL2: exit 0; arquivo concluído há 31 dias removido; recente, em andamento e arquivo de outra aplicação preservados por hash. Configuração e inventário sintéticos inalterados. Evidência em `artefatos-mcp-0.2.7/results.json`, `update.log` e `verify_retention_local.py`.

## Entrega

`dist/documenta-works-installer-0.2.7.zip` — SHA256 `dde09d55b1cdc76ceb5205a585227d7726d1d10dab329585e33690e194ca7929`. Doze hashes internos conferidos, `AGENTS.md`/`CLAUDE.md` atualizados com a política de retenção, sem caches Python no ZIP.

Nenhum registro pessoal real foi removido nesta validação: todos os arquivos eram sintéticos no ambiente temporário. Sem Drive, OAuth, sessão paga ou alteração AWS. Windows nativo/OAuth/sessões reais continuam pendentes; pacote não publicado nem assinado corporativamente.
