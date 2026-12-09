# Documenta Works 0.4.0 — embeddings multilíngues locais

Data: 2026-11-13, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.

Usuário corrigiu a entrega lexical da0.3.8 e escolheu explicitamente embeddings gerados no computador de cada pessoa. A implementação semântica substitui o mecanismo público de search_context; não usa fullText nem palavras obrigatórias para descobrir candidatos semânticos.

## Implementação

- Modelo CPU ONNX: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2,384dim, FastEmbed0.7.4 mean pooling. HFrepo qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q, revisão faf4aa4225822f3bc6376869cb1164e8e3feedd0. HashesSHA256 fixos dos cinco arquivos conferidos antes do carregamento e em inferência/chunking. Download explícito, staging validado e ativação por diretório versionado e ponteiro atômico. Consulta não baixa pesos nem envia documentos a fornecedor de embeddings.
- Chunking por offsets de tokenizer, até112tokens/900caracteres e sobreposição16tokens, sem truncamento silencioso. Marcadores de nomes de abas não entram no conteúdo elegível dos chunks. Indexação recebe a extração integral privada limitada a2MiB; read_document público continua paginado.
- SemanticStore: AES-GCM por conta/escopo/fingerprint, chave32bytes somente no cofre nativo. Grava vetores e ID/versão/offset/tamanho/hash; nenhum texto, título, link ou pergunta no índice. Escrita atômica0600POSIX; Windows mantém ACLherdada e payload cifrado, sem depender de fchmod. Recusa corrupção, contexto/modelo trocado, vetores inválidos, symlinks e chave indisponível. get_optional do cofre retorna None somente após ausência confirmada, sem interpretar erro como ausência.
- SemanticContext: preparo explícito incremental/checkpoint por documento; preserva vetores anteriores em falhas transitórias e só purga IDs ausentes do inventário. Reconcilia versões atuais antes de declarar conclusão; reconciliação retomada de chamada anterior fica parcial até novo passe integral. Modelo/cofre/índice ausente bloqueia com orientação, sem fallback lexical silencioso.
- Busca: pergunta natural → vetor local normalizado → cosseno dos chunks → releituraGoogle com versão/hash → validação final de conta, raiz, pais, inventário, cliente/alias, título/link/path e versão. Fonte atual prevalece; vetores não autorizam acesso. Score mede relevância, não probabilidade de verdade. Limiar inicial0.25 não é calibrado para o corpus real.
- MCP tem seis ferramentas; prepare_context_index declara escrita LOCAL, sem modificarDrive, e prompt exige pedido explícito do usuário. UI ganhou botão Preparar/continuar índice semântico. CLI prepare-model e index-context. Instalador0.4.0 inclui dependências CPU e prepara modelo público, preservando credenciais/inventário; não indexa corpus real automaticamente na atualização.

## Validação

619 testes passaram em25.74s; ruff passou. Testes novos executados em RED→GREEN. Revisão independente corrigiu compatibilidadeWindows, frescor de documentos não ranqueados, cursor com versões antigas, fingerprint sem integridade e perda de checkpoint em erro transitório. Regressão adicional tratou prefixo alterado entre retomadas; revisão final confirmou58 testes e encerrou os achados no escopo.

Prova com modelo ONNX real e fonteGoogle simulada: pergunta sobre recuperar tabela apagada recuperou procedimento de restauração de backup, cosseno0.493134; índice cifrado verificado sem texto. Execução não usou corpus privado ou Google real. Registro compacto em semantic-model-0.4.0.json; log da suíte em pytest-0.4.0.txt. Outro teste offline inicial comparou fonte sem relação, cosseno0.1537; isso não equivale a avaliação de qualidade em produção.

Build:39 módulos da wheel idênticos à fonte,24 hashes do bundle e ZIP íntegro. Artefato dist/documenta-works-installer-0.4.0.zip; SHA256 0f1e5d035e65815eaaabde6326063602bc711cee9185518103bb5045c6ef1cc0. Sem OAuth, tokens, índice real ou pesos dentro do ZIP; o modelo público é preparado separadamente pelo instalador.

## Limites e operação

Inicialmente Google Docs. Índice até2000docs/10000chunks/128MiB. Preparo até100docs/180s entre operações por lote; consulta45s entre operações e até10 releituras. HTTP/inferência têm execução própria, sem promessa de prazo total rígido. Checkpoint de reconciliação pode ser retomado, mas não comprova frescor do prefixo conferido numa chamada anterior. Lotes grandes/mudanças concorrentes podem continuar parciais; o índice parcial continua consultável com aviso.

Consulta confere frescor também de até10 documentos fora do ranking. Contextos com mais de10Docs sempre têm cobertura parcial nesta versão, pois todas as versões do corpus não são verificadas em cada pergunta. Fontes entregues sempre passam por validação individual. Atualizar inventário e índice para incorporar mudanças/arquivos novos; zero resultados não comprova inexistência.

Google real, consentimento corporativo, Windows nativo e qualidade no corpus permanecem não homologados por estes testes. Trechos selecionados seguem para a IA escolhida e sua política de retenção; a inferência de embeddings é local. Campos de inventário legados não substituem inventory_status.semanticIndex para conferir o índice semântico.

## Fontes

- https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
- https://qdrant.github.io/fastembed/examples/Supported_Models/
- Código: local_embeddings.py, semantic_store.py, semantic_context.py, config.py, vault.py e integração MCP/UI/CLI.
- Spec/plano: docs/superpowers/specs/2026-11-13-embeddings-locais-design.md e docs/superpowers/plans/2026-11-13-embeddings-locais.md.

## Atualização no perfil isolado

Instalador0.4.0 executado em /home/davidwp/documenta-works-teste/ambiente, retorno0, atualização de0.3.8. Runtime anterior e configuração/inventário preservados pelo instalador. Confirmação pelo Python do runtime registrado em install.json: versão0.4.0, MCPstdio ok com seis ferramentas e inferência sintética CPU local com384dimensões. Modelo público preparado e seus cinco hashes validados. Não foram gerados embeddings de documentos Google reais ou criadas chaves de índice no cofre real; provas de índice usaram fonteGoogle simulada e cofre sintético.

Próximo passo da pessoa: abrir o atalho, continuar configuração, reconectar Google se leituraDocs ainda não concedida, clicar Preparar/continuar índice semântico e reabrir a sessão da IA. Se parcial, retomar explicitamente; consulta pode usar índice parcial com aviso.

Rollback: runtime0.3.8 anterior permanece preservado, com os mesmos escoposGoogle; índice cifrado/modelo0.4.0 não devem ser interpretados por versões antigas. Revisar recibos/backups antes de restaurar integrações, sem apagar credenciais/inventário ou sobrescrever runtimes ativos.
