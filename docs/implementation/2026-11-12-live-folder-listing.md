# Listagem direta de pastas

Aprovado pelo usuário em 12/11/2026: recuperar cobertura do portal e testar erros possíveis.

list_clients consulta a raiz autorizada diretamente no Drive, independente do inventário de documentos. Inclui pastas vazias, filtra por nome normalizado e mantém IDs para distinguir nomes repetidos. Retorna total e nextOffset; o parâmetro offset permite continuar a listagem, com até 1000 resultados por chamada. A API subjacente percorre suas páginas. Erros de consulta bloqueiam a resposta em vez de declarar uma lista parcial completa.

Não há cache de autorização entre chamadas. Cada página solicitada reconsulta o Drive, portanto alterações concorrentes podem deslocar posições. O escopo continua sendo as pastas diretas da raiz (ou raízes selecionadas), como no portal; não é listagem plana de todas as subpastas. Busca documental e retomada de coleta conservam seu funcionamento.

Validação cobre listagem sem inventário, pastas vazias, mais de vinte pastas, paginação, filtro, falha no final da coleta e conta divergente. O teste de coleta parcial passa a verificar visibilidade das duas pastas, independente da leitura dos documentos. Executar testes com PYTHONPATH=src para evitar importar pacote antigo instalado no venv.
