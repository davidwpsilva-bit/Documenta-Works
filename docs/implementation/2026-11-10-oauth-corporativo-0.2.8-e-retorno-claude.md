# Documenta Works — OAuth corporativo 0.2.8 e retorno Claude

Data: 2026-11-10T09:18:06.669298-03:00
Projeto: /home/davidwp/smart-folder-local-only

Implementado na etapa anterior: desktop_oauth.py valida cliente Desktop Google sem tokens/conta de serviço/Web; oauth_provision.py importa configuração local sem sobrescrever existente. Setup detecta configuração gerenciada e omite caminho manual, mantém email esperado/login/raiz individuais. Seleciona automaticamente única CLI compatível. Bootstrap importa configuração opcional do manifesto em instalação/reexecução. Prepare_company_package.py permite à TI gerar um ZIP corporativo independente com JSON aprovado, hashes atualizados e arquivos somente do manifesto; não sobrescreve ZIP existente. Pacote genérico não inclui JSON OAuth real.

Evidências da implementação: pytest-0.2.8.txt informa 324 passed in 15.94s; Ruff e bash -n passaram. artefatos-mcp-0.2.8/results.json comprova preparador e instalação reais em HOME temporário WSL2 com cliente fictício, copiado automaticamente, sem imprimir valores; setup cancelado antes do OAuth, exit130 esperado. Não houve credencial real, Google API ou sessão paga. Duas fixtures antigas com JSON vazio foram adequadas ao schema válido; testes interrompidos quando entradas sintéticas levavam a repetição e depois corrigidos.

Entrega: dist/documenta-works-entrega-0.2.8.zip, SHA256 0de02cfdb6fcc5c446c06dc7c92ac93bec86b9a92aa2045e8feebec7e6a269d8; dist/documenta-works-installer-0.2.8.zip, SHA256 8c17aea3b6fbf86d98452827ad72d50aa858a3c3c1a0de6e34f25136356397d3. Guia docs/AUTOMATIZAR-INSTALACAO-OAUTH.md. Usuário TI ainda precisa fornecer cliente real aprovado ao preparador para gerar o ZIP corporativo. OAuth real e Windows nativo da alteração ainda pendentes.

Retorno externo recebido em10/11: colega exibiu tela Claude Tools for documenta_works com find_documents/list_clients/inventory_status (read-only/open-world). Isso comprova exibição/descoberta das ferramentas no host conforme relato, sem comprovar login Google, inventário ou consulta autorizada. Nenhuma chamada remota executada nesta sessão. Próximo passo: concluir setup --assistant claude-code com arquivo Desktop aprovado, conta própria e raiz de teste; doctor --online/sync e busca.

Evolução de [[2026-11-09-144125-codex-documenta-works-guia-ti-oauth-google]] e [[2026-11-09-143208-codex-documenta-works-validacao-externa-windows]]. [[Agentes]] [[Skills]] [[Documenta Works]].
