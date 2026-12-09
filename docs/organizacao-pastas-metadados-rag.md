# Organização de pastas e recuperação por IA — continuidade proposta

Data: 04/11/2026, America/Sao_Paulo. Síntese do conteúdo fornecido pelo solicitante, complementada com referências primárias verificáveis. Este documento acompanha a seção de continuidade da apresentação; não descreve infraestrutura ou indexação implantadas.

## Ideia central

Cliente/ano/mês é uma estrutura previsível para navegar quando cliente e período são conhecidos. Perguntas por assunto, sobretudo entre vários clientes, precisam de outra representação: catálogo, campos estruturados e, após autorização, texto pesquisável. A proposta mantém os arquivos de origem e adiciona índices. Assim, classificação temática pode mudar sem mover ou duplicar fisicamente o arquivo.

Hoje o projeto tem inventário por fileId, nome, caminho, tipo, criação, modificação, URL e versão quando retornada. Há associação pela pasta, temas inferidos dos títulos e agente que filtra metadados. Não foram extraídos conteúdos, criados chunks/embeddings nem implantadas ACLs por usuário para recuperação semântica.

## Comparação analítica fornecida

Escala1–5: baixo–alto. Em complexidade, valores altos indicam maior esforço. As notas expressam julgamento do material fornecido, não resultado de benchmark ou garantia de desempenho/governança.

| Modelo | Assunto | Navegação humana | Multiassunto | Escala | Governança | Complexidade |
|---|---:|---:|---:|---:|---:|---:|
| cliente/ano/mês puro | 2 | 5 | 1 | 3 | 4 | 1 |
| cliente/assunto/ano | 4 | 4 | 2 | 3 | 3 | 2 |
| assunto/cliente/ano | 5 | 3 | 2 | 3 | 3 | 2 |
| Metadados sem pastas úteis | 5 | 2–3 | 5 | 5 | 4 | 4 |
| Pastas + metadados + busca híbrida | 5 | 5 | 5 | 5 | 5 | 4 |

## Estrutura física e nomenclatura

Exemplo fictício, sujeito à validação do padrão de negócio:

```text
/Clientes/CLI-00431-empresa-alfa/2026/09/contratos/
  2026-09-14_CLI-00431_ADITIVO_CTR-9876_DOC-001.pdf
```

Usar IDs controlados, tipo documental consistente e descrição humana curta. Definir explicitamente qual data organiza ano/mês: data de produção, referência ou outra regra aprovada. Não presumir que a data do documento ou vigência sejam iguais a createdTime do Drive. O fileId existente já fornece identidade estável ao objeto de origem; não é necessário gerar outra identidade física antes de aproveitar o inventário.

## Schema proposto

Os nomes abaixo são campos de projeto. Não representam uma reprodução integral do e-ARQ nem obrigação de todos os campos em todo arquivo.

| Campo | Papel |
|---|---|
| document_id | Identificador imutável da entrada no catálogo. |
| source_file_id | ID nativo do objeto de origem, como fileId. |
| logical_record_id | Agrupar versões/representações do mesmo documento lógico, quando confirmado. |
| client_id / client_name | Entidade canônica e nome de exibição; preservar vínculos originais. |
| document_type | Tipo de vocabulário controlado. |
| subjects[] | Assuntos multivalorados de vocabulário controlado. |
| keywords_generated[] | Expansões sugeridas; registrar confiança e método. |
| title | Texto para exibição e busca lexical. |
| document_date / effective_date | Data documental e vigência, com evidência. |
| created_at / modified_at / ingested_at | Datas técnicas e de ingestão separadas. |
| author / language | Proveniência e idioma. |
| confidentiality | Classificação de acesso; não substitui autorização. |
| allowed_principals / ACL_version | Usuários/grupos permitidos e versão/estado da permissão de origem. |
| retention_class / retention_until | Política e prazo definidos no contexto aplicável; não inferidos da pasta. |
| legal_hold | Bloqueio de destinação quando aplicável. |
| version / supersedes / status / is_current | Relação entre versões e estado aprovado, quando verificado. |
| source_path / URL | Navegação e localização originais. |
| content_hash | Integridade e detecção de igualdade de conteúdo; não autoriza exclusão automática. |
| embedding_model_version | Modelo/versão usados para indexar trechos. |
| extraction_version / schema_version | Rastreabilidade do processamento e do schema. |

client_id pode restringir uma consulta, mas não concede acesso. Autorização exige identidade e ACLs. Nome/CNPJ semelhante também não confirma identidade de empresa nem contrato ativo.

Exemplo ilustrativo de assuntos:

```yaml
subjects:
  - contratos.reajuste
  - contratos.renovacao
  - financeiro.indice_ipca
keywords_generated:
  - correção monetária
  - reajuste anual
  - IPCA
```

Um documento pode ter diversos temas. Em documentos extensos, cada chunk também pode ter assuntos próprios: definições, reajuste, proteção de dados e rescisão. Todo trecho precisa manter document_id, chunk_id, versão, localização no texto, hash e permissões. Tamanho e sobreposição precisam ser avaliados; não foi adotado tamanho universal ou comprovado ganho no acervo.

## Ingestão e consulta híbrida

Fluxo proposto de preparação: arquivos originais → leitura autorizada e extração/OCR → identificação, hash, versão e ACL → catálogo/trechos/assuntos → índice lexical e índice vetorial. Preservar fila de falhas e formatos não suportados.

Fluxo proposto de consulta: autenticar usuário → selecionar documentos permitidos e filtros de cliente/tipo/data → busca lexical e semântica → combinar rankings (RRF é uma opção) → reranking opcional → verificar elegibilidade/versão → entregar trechos e fontes, com geração RAG opcional.

Exemplo fictício: “Aditivos do Cliente Alfa entre2024e2026 que mudaram o índice de reajuste”.

```text
FILTROS: client_id=CLI-00431; tipo=aditivo; datas entre2024e2026;
         identidade com acesso ao documento.
LEXICAL: reajuste OR índice OR IPCA OR IGP-M.
SEMÂNTICA: mudança do critério usado para atualização anual do preço.
```

IDs, números de contrato, datas e status permanecem campos exatos. Similaridade vetorial não substitui filtros nem determina sozinha a versão oficial. Documentações de [Elastic](https://www.elastic.co/docs/solutions/search/hybrid-search), [OpenSearch](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/index/) e [Weaviate](https://docs.weaviate.io/weaviate/search/hybrid) descrevem combinações textuais/vetoriais; disponibilidade/configuração/licenciamento precisam ser avaliados para o piloto, sem fornecedor escolhido aqui.

## Custos, versões e governança

Medir extração por página/documento, tokens de embeddings, quantidade/dimensão de vetores, armazenamento lexical/vetorial, candidatos por busca, reranking e contexto enviado ao LLM. Usar processamento incremental: conteúdo inalterado pode reutilizar derivados quando as versões de processamento permitirem; mudança só de caminho exige atualizar localização e conferir permissões. Alteração de schema/modelo pode exigir reprocessamento mesmo com conteúdo inalterado.

Exemplo de escala puramente aritmético:1milhão de documentos ×8trechos =8milhões de unidades de recuperação. Não corresponde ao acervo atual nem a uma previsão financeira.

Hash identifica conteúdo igual; não decide equivalência intelectual, descarte ou versão aprovada. Mudança de data/nome também não confirma aprovação. Retenção depende de finalidade e requisitos aplicáveis: a [ANPD, item5.5](https://www.gov.br/anpd/pt-br/acesso-a-informacao/perguntas-frequentes) explica que não há prazo universal para tratamento e descreve hipóteses de conservação. Quando a eliminação for devida, o desenho deve tratar também texto, trechos, vetores e caches derivados; regras de legal hold e exceções precisam ser respeitadas. Revogação de acesso exige invalidar recuperação/cache, mesmo com conteúdo intacto.

O [e-ARQ Brasil](https://www.gov.br/conarq/pt-br/centrais-de-conteudo/publicacoes/EARQV203MAI2022.pdf) é referência de gestão documental. A [ResoluçãoCONARQ24/2006](https://www.gov.br/conarq/pt-br/legislacao-arquivistica/resolucoes-do-conarq/resolucao-no-24-de-3-de-agosto-de-2006) contempla assunto, datas, classificação e restrição de acesso no contexto de transferência/recolhimento para instituições arquivísticas públicas. Essas fontes orientam a discussão; não foi declarada aplicação normativa indistinta a esta empresa ou certificação de conformidade.

## Plano e checklist para piloto

- Confirmar amostra autorizada, responsáveis, perguntas e critérios de sucesso.
- Aproveitar o inventário e IDs de origem existentes; acrescentar campos ausentes sem mover o acervo inteiro.
- Conciliar clientes e aliases com evidência; preservar CNPJs/vínculos originais.
- Definir tipos documentais e uma taxonomia inicial manejável; medir cobertura e ambiguidades.
- Mapear ACLs, identidade, retenção e exclusões desde o desenho.
- Extrair texto/OCR e propriedades; registrar formatos/falhas sem presumir conteúdo.
- Calcular hashes quando leitura for autorizada; apenas sinalizar duplicatas para revisão.
- Separar datas documentais/técnicas e identificar versões oficiais quando houver evidência.
- Produzir trechos e assuntos por documento/trecho com procedência e confiança.
- Indexar campos exatos e texto lexical; medir uma linha de base.
- Acrescentar embeddings, comparar fusão/reranking e registrar versão do modelo.
- Sincronizar alterações, revogações e exclusões, incluindo derivados e cache.
- Avaliar precisão, recall e ranking (por exemplo,NDCG), além de falsos positivos/negativos.
- Medir latência p50/p95, ingestão, uso e custo em condições comparáveis.
- Testar restauração do índice, retries limitados, logs mínimos e desligamento.
- Só reorganizar fisicamente quando houver benefício operacional claro e aprovação.

## Fontes e limites da síntese

Conteúdo conceitual fornecido pelo solicitante; links primários acima verificados em04/11/2026. As notas numéricas e o schema são propostas do material, não medições locais. Os códigos de citação de outra sessão não permitem recuperar os estudos PIM/RAG mencionados; alegações específicas de pesquisa recente sem identificação bibliográfica foram omitidas como evidência. Não foi criado orçamento, benchmark, índice, extração de conteúdo ou infraestrutura.
