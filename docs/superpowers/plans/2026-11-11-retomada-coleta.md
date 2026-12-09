# Retomada persistente de coleta

Pedido autorizado: salvar progresso quando um arquivo falha e continuar do ponto pendente.

Decisão: checkpoint SQLite local (biblioteca padrão) por conta/escopo, com arquivos coletados e fila de pastas. Pastas concluídas não são relidas na mesma coleta; a pasta interrompida pode ter sua listagem reaberta, com arquivos deduplicados. Falhas de metadados individuais não impedem os demais itens; a pasta afetada fica pendente para nova tentativa. Revalidar identidade/raiz antes de retomar e cadeia atual dos pais ao visitar pastas. Não publicar candidato parcial. Após coleta completa, próxima atualização começa uma coleta nova.

- [x] Reproduzir perda de progresso e criar testes de falha transitória, item inválido, interrupção, mudança de conta/escopo e inventário anterior preservado.
- [x] Implementar checkpoint e retomada em sync.py com operações duráveis e bloqueio existente.
- [x] Persistir somente contexto sem segredos de coleta pendente e permitir retomada após reabrir a tela; não substituir configuração válida anterior antes da conclusão.
- [x] Testar servidor/tela, suíte completa, Ruff, revisão e wheel/MCP; gerar versão 0.3.3 sem sobrescrever releases.

Limites: sem download de conteúdo; sem armazenar tokens ou resource keys no checkpoint. Retomada usa metadados capturados em momentos diferentes; resultados continuam exigindo verificação online atual. Limites de volume/tempo continuam vigentes; a retomada não amplia automaticamente esses limites nem ignora permissão negada.

Concluído: 453 testes, Ruff, navegador normal/retomada e wheel/MCP passaram. Revisão independente: corrigidas retomada após falha do MCP e liberação de lock após morte do processo, com RED→GREEN. Sem Git neste diretório. Evidências em docs/implementation/2026-11-11-retomada-coleta-033.md.
