# Documenta Works 0.4.0 — embeddings locais

Usuário corrigiu o requisito: usar embeddings para busca por significado. Escolheu explicitamente modelo multilíngue local no computador de cada pessoa. A busca lexical da 0.3.8 não satisfaz esse requisito e não será apresentada como recuperação semântica.

## Arquitetura escolhida
Google Docs autorizado → extração com offsets → chunks até112 tokens/900caracteres, sobreposição16tokens → modelo ONNX multilíngue local → índice de vetores cifrado por conta/escopo → pergunta natural vetorizada → similaridade cosseno → releitura e validação atual → resposta com links.

Modelo: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2,384dimensões, fastembed0.7.4 mean pooling. Pesos ONNX públicos do repo qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q, revisão faf4aa4225822f3bc6376869cb1164e8e3feedd0. Download explícito no preparo do modelo/instalador; consulta/indexação não acessam Hugging Face. Inferência CPU local, sem API de embeddings e sem enviar documentos a provedor novo. A resposta com trechos ainda segue para a IA escolhida.

Alternativa descartada após escolha do usuário: serviço corporativo de embeddings, que exigiria endpoint/credenciais e análise de envio de dados/custo. Nenhuma AWS alterada.

## Índice e autorização
Persistir somente vetores e referência de origem (ID/versão/offset/tamanho/hash), cifrados AES-GCM, chave32bytes exclusivamente no cofre nativo. Nenhum texto integral, chunk, query, título ou link no índice ou auditoria. Contexto conta/raiz e fingerprint do modelo autenticados; nunca substituir chave perdida ou misturar vetores de modelos diferentes. Gravação atômica0600, recusa de symlinks/corrupção/NaN/shape inválido. Até2000docs/10000chunks/128MiB por índice nesta entrega.

Indexação incremental explícita via prepare_context_index, CLI index-context e botão Preparar/continuar índice semântico. Lotes limitados com checkpoint, sem apagar inventário/credenciais; retoma por cursor e preserva documentos anteriores. Purga referências ausentes do inventário atual e retém conteúdo cuja validação falhe. Registra versão do modelo/pooling/chunker e versão Google. Modelo ausente ou índice não preparado gera orientação, sem fallback lexical silencioso.

Na consulta search_context recebe pergunta natural. Filtra IDs do inventário/contexto e cliente exato/alias confirmado antes da seleção final. Ranqueia vetores locais, releitura com versão esperada e hash do trecho, checagem de identidade, ancestralidade, inventário e alias atuais antes da entrega. Mudanças/revogação/índice incompleto tornam cobertura parcial; ausência não prova inexistência. Similaridade é pista de relevância, não certeza factual. Índice não concede acesso.

## Integração e limites
Seis ferramentas MCP (mais prepare_context_index); ferramenta de preparo altera somente estado local e exige pedido explícito de preparo/atualização pelo usuário. Google continua somente leitura. Sem novo escopo OAuth. Interface adiciona preparo separado para não ler todos os documentos ao apenas reabrir tela. Instalação prepara modelo público e dependências; indexação Google real não automática na atualização.

Inicialmente Google Docs, mantendo limites de extração existentes. Indexação até100docs/180s entre operações por lote e consulta até10 releituras/45s entre operações. Não garante prazo rígido durante uma operação HTTP/modelo. Resultados de índices parciais têm aviso. Validar qualidade semântica com pares em português sem vocabulário idêntico; usar documentos sintéticos e pesos reais, além de testes de autorização e corrupção.

Fonte de evidência inicial: modelo local existente do RAG usa o mesmo MiniLM/FastEmbed; teste offline sintético obteve similaridade0.4931 para restauração de backup vs pergunta recuperar tabela apagada,0.1537 para férias/reembolso. Não é avaliação de produção.
