Data: 2026-11-17T09:17:07.140117-03:00

# Documenta Works — correção de recuperação após mudança de versão

Projeto: /home/davidwp/smart-folder-local-only
Ambiente: /home/davidwp/documenta-works-teste/ambiente
Evolui [[2026-11-17-090839-codex-documenta-intelbras-recuperacao]].

## Evidências e causa
Rastreamento da consulta sobre prazos de alterações de segurança da Intelbras mostrou Intelbras Segurança na quarta posição dos candidatos. A leitura com expected_version do índice retornava document_changed e o candidato era descartado. Leitura atual autorizada retornou ok, 918 caracteres; os três hashes de conteúdo coincidiam com o índice, apesar da diferença de versão ao vivo. A hipótese anterior de ranking como causa exclusiva foi revisada: a rejeição por versão explica diretamente a omissão neste caso.

## Alterações
semantic_context.py: quando a versão mudou, relê o documento atual com acesso validado, sem usar offsets/digests/trechos secundários antigos. Mantém revalidação final de acesso e versão; sinaliza indexStale e cobertura parcial. Corrigido também limite de 60 trechos antes da deduplicação para 60 documentos distintos. chat_controller.py: prompt pede resposta direta, síntese e associação entre ações, prazos e fontes.
Aplicado aos fontes e aos dois módulos no runtime 0.6.13-san8ydx3. Backup de código anterior: /home/davidwp/documenta-works-teste/backup-rag-20261117. Instalador ZIP 0.6.13 não foi reconstruído. Processos já abertos precisam carregar novamente o código.

## Validação
Duas regressões falharam antes das respectivas correções e passaram depois: exclusão de documento por excesso de chunks e documento com versão atualizada. 100 testes passaram em busca semântica, incremental, chat e busca de contexto. Depois da alteração do prompt, 28 testes de chat passaram. Ruff 0.16.4 isolado com regras E4,E7,E9,F passou; versão exigida pelo projeto 0.15.0 não estava disponível. Suites MCP/ACP adicionais não coletaram devido a dependências do ambiente de testes; não alegar execução dessas suites.
Consulta real com código corrigido confirmou Intelbras Segurança entre as dez fontes. Teste completo pelo ChatController confirmou targetSource verdadeiro, mas geração Kiro terminou kiro_failed. Probe mínimo independente de documentos identificou ConnectionError no ACP; stderr foi classificado sem divulgação e continha referências a login/error. Não confirmado mecanismo interno da falha do Kiro. Não foram salvos conteúdo interno dos documentos nem credenciais.

## Pendências
Validar autenticação/conexão ACP do Kiro e resposta final factual. Não houve implementação nova de persistência de cliente: o fluxo existente já usa pergunta anterior/prioridade das fontes; persistência longa exige trabalho específico. Não alegar conclusão de todo o escopo conversacional proposto. Rollback local: restaurar os dois módulos do backup e reiniciar processo de teste.
