# Documenta Works — descoberta automática de chave de recurso aplicada

Data: 2026-11-17T15:37:55.333010-03:00
Projeto: /home/davidwp/smart-folder-local-only
Ambiente: /home/davidwp/documenta-works-teste/ambiente
Evolui [[2026-11-17-153334-codex-documenta-14-documentos-resource-key]].

## Implementação
No método AuthorizedSearch._authorized, consulta de ancestral que retorna not_found aciona descoberta por listagem ao vivo somente a partir das raízes autorizadas da configuração. Percorre apenas pastas não excluídas, com limites totais de 100 pastas, 10.000 entradas, 15 segundos e orçamento da operação; aprende chaves pela implementação existente DriveClient.children e repete get do alvo encontrado. Chaves ficam em memória. Retorno positivo ainda passa por validação normal de ancestralidade e confirmação do documento na listagem; não basta encontrar nome, nem confiar no inventário. Access_denied não aciona descoberta. Acesso global não é ampliado.
Alteração aplicada ao código-fonte e somente ao método correspondente no runtime ativo 0.6.15-qswj7fvn; outras diferenças preservadas. Backup: /home/davidwp/documenta-works-teste/backup-resource-key-20261117-153722/search.py. Hash search.py instalado: 8640d3853eebb4954fa6b9927d824ea1a0f363f578c100c35b5cc99e075ce363. Sem mudança OAuth, configuração, inventário ou índice; ZIP não atualizado.

## Validação
Testes de recuperação reproduziram falhas antes da implementação; agora passaram. Casos novos verificam raiz física/seleção explícita, impossibilidade de varrer fora da seleção, negação explícita, cabeçalho HTTP de chave sem vazamento no resultado/arquivo e limite da listagem. Teste HTTP usou exclusivamente chave sintética. Ajustada asserção de escrita para ignorar diretório de isolamento criado pelo fixture global.
Suíte completa: 841 passed in 45.65s. Ruff aprovado. Contra runtime instalado: 37 passed in 3.56s. Nova sessão com chave inicialmente desconhecida confirmou automaticamente localização dos 14 documentos reais, sem listagem manual preparatória. Outra sessão nova, já no runtime instalado, leu um deles: status ok, 7576 caracteres, liveDriveAccessChecked=true. Texto não registrado. Não houve preparo de embeddings ou geração de resposta nesta etapa.

## Próximos passos e limites
Reiniciar processo antigo e continuar preparo para indexar arquivos recuperados. Aplicação permanece 0.6.15 com patches locais e difere do ZIP original. Descoberta limitada pode bloquear corpora maiores/mais profundos até redução de escopo ou revisão; não remover limites. Se um ancestral intermediário não puder ser listado, falha de maneira conservadora. Nenhuma chave real persistida ou impressa.

Referência oficial consultada na investigação anterior: https://developers.google.com/workspace/drive/api/guides/resource-keys
