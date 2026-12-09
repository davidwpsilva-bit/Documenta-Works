# Documenta Works 0.3.6 — seleção salva antes da coleta

Pedido aprovado: salvar automaticamente pastas adicionadas por links antes de iniciar a coleta e restaurar ao reabrir. Remoção e limpeza também persistem, inclusive seleção vazia.

Implementação: folder_selection.py grava JSON versionado por hash da conta em config/folder-selections e ponteiro last-folder-selection.json. Guarda IDs/nomes e referências de cofre; links são normalizados a IDs, resource keys ficam somente no cofre e são recuperadas na próxima preparação explícita do escopo. Gravação usa atomic_json existente. Limite de 100 e deduplicação reaproveitam parse_selection. JSON inválido não é sobrescrito automaticamente.

Endpoint local selection usa as proteções existentes de Host, Origin e token de sessão, exige conta conectada e rejeita proprietário divergente ou coleta ocupada. A resposta confirma gravação síncrona; não altera escopo ativo, config.json, pending-sync.json ou inventários. Frontend serializa salvamentos, restaura lista por proprietário, impede preparo/encerramento/troca de conta enquanto gravação está pendente ou falhou e alerta antes de descarregar página. Novo acesso à conta restaura apenas a seleção correspondente.

Revisão independente encontrou mistura de lista ao restaurar conta sem rascunho após reabrir lista de outra conta. Reproduzido em teste RED e corrigido comparando proprietário anterior antes de preservar a lista. Revisão confirmou correção.

Validação final: 487 testes passaram em 38.35s; Ruff sem erros; 44 testes contra wheel gerado passaram. Chromium/Playwright contra servidor HTTP e CSP reais com conta/Drive sintéticos passou para adição, deduplicação, recarga antes da coleta, remoção, limpeza, preparo e layout desktop/mobile. Uma recarga cancelou uma resposta de polling, gerando BrokenPipeError no servidor da fixture; o fluxo e asserções passaram, sem erro JavaScript. Não alterado tratamento HTTP preexistente.

Bundle e wheel: CRC, checksums e todos os módulos Python comparados à fonte. Instalador anterior 0.3.5 preservado pelo SHA256 conhecido.
Artefato: dist/documenta-works-installer-0.3.6.zip; SHA256 0855814cecb4633412a48fc90128a7ca3d3829cdb4142163fde9c0233e9a5bbe.

Limites: sem instalação pessoal ou no ambiente de teste do usuário, OAuth/Drive reais ou Windows nativo. Atualização precisa ser instalada e aplicativo reaberto no mesmo perfil. Arquivos locais de teste e credenciais existentes não foram alterados.
