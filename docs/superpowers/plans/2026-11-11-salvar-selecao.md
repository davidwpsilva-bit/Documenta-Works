# Salvar seleção local — plano de implementação

Objetivo aprovado: salvar imediatamente pastas adicionadas por links antes da coleta, restaurando a lista ao reabrir. Remoção e limpeza também persistem.

Arquitetura: JSON por hash da conta em config/folder-selections, gravação atômica, deduplicação por ID e limite de 100. Ponteiro local para última seleção permite restaurar antes de reconectar. Credenciais e resource keys ficam no cofre. A seleção é rascunho e não modifica config.json, pending-sync.json ou inventários.

- [x] Escrever testes: salvar antes da coleta, restaurar após reabrir, limpar, trocar conta, deduplicar e não expor chave.
- [x] Implementar folder_selection.py e integração no controller; endpoint local protegido com gravação síncrona e confirmação de sucesso.
- [x] Conectar adição, remoção e limpeza da UI; serializar gravações, impedir preparo antes da confirmação, informar falha de salvamento.
- [x] Testar fluxo real HTTP e UI sintética, suíte completa, Ruff e pacote wheel.
- [x] Gerar instalador 0.3.6 sem sobrescrever anteriores, registrar evidências e limites.

Riscos cobertos: gravação em conta errada durante troca, restauração de lista vazia, credenciais em URL, concorrência com coleta e perda de seleção antes do primeiro inventário. Sem acesso real ao Drive nesta implementação.
