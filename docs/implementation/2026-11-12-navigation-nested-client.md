# Navegação e busca por cliente em subpastas — 0.3.6

Implementação autorizada para listar pastas e subpastas dentro do escopo selecionado e encontrar documentos em Grupo SAGA. list_clients aceita folder_id para navegar e recursive=true para enumerar a árvore (limite de 10000 pastas e profundidade 64, resultado partial quando houver falha). Paginação por offset e nextOffset. Seleção de uma única pasta começa pelos filhos da pasta concreta em vez de mostrar apenas a raiz sintética. Navegação fora do escopo é bloqueada pela cadeia atual de pais.

Busca considera nomes exatos normalizados dos componentes do caminho validado, inclusive em inventários antigos com clientFolder agregado. Saga parcial sugere Grupo SAGA para confirmação, evitando inferir identidade. Nomes repetidos podem corresponder a mais de uma pasta, com caminhos disponíveis nos resultados; isso não confirma identidade comercial.

Teste real com API do aplicativo e SelectedFolders: 161 pastas, duas contendo Saga; navegação em Grupo SAGA lista 8 subpastas; find_documents(client="Grupo SAGA", limit=5) retornou 5 documentos autorizados. Sem leitura de conteúdo ou mutação no Drive. Testes novos cobrem seleção concreta, navegação, enumeração recursiva, rejeição fora do escopo, busca e sugestões por subpasta. Pacote 0.3.6 reconstruído e anterior preservado. CRC/checksums e paridade de todos módulos do wheel conferidos.

SHA256 instalador: 48172907a9b6ce99134bec1fb7303800cb6abb3867dd6256d5a1e07b9e67c16f.
