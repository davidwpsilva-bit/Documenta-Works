"""Future discussion section from user-supplied research; no infrastructure changes."""

EARQ = "https://www.gov.br/conarq/pt-br/centrais-de-conteudo/publicacoes/EARQV203MAI2022.pdf"
CONARQ = "https://www.gov.br/conarq/pt-br/legislacao-arquivistica/resolucoes-do-conarq/resolucao-no-24-de-3-de-agosto-de-2006"
ELASTIC = "https://www.elastic.co/docs/solutions/search/hybrid-search"
OPENSEARCH = "https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/index/"
WEAVIATE = "https://docs.weaviate.io/weaviate/search/hybrid"
ANPD = "https://www.gov.br/anpd/pt-br/acesso-a-informacao/perguntas-frequentes"


def source(url, title):
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>'


def add_future_slides(add):
    def future(body, evidence):
        add('<div class="future-label">Proposta de continuidade · não implantada</div>' + body,
            evidence + ' · fontes verificadas em 04/11/2026')

    future('''<div class="future-opening"><h2>Pastas dão contexto.<br>Metadados permitem outros caminhos.</h2><p class="lead">Cliente/ano/mês é uma navegação útil. A recuperação por assunto precisa de uma representação complementar.</p><div class="future-two"><div><h3>Quando a pasta ajuda</h3><p>“Quero o documento do Cliente Alfa criado em setembro de 2026.”</p><pre>/Clientes/CLI-00431-empresa-alfa/
  2026/09/contratos/arquivo.pdf</pre></div><div><h3>Quando o assunto atravessa pastas</h3><p>“Quais documentos discutem reajuste pelo IPCA, de qualquer cliente e período?”</p><p class="small">O sistema precisa pesquisar atributos e, futuramente, texto autorizado — não apenas percorrer a árvore.</p></div></div><div class="future-callout">Proposta: manter a navegação humana e acrescentar catálogo, texto extraído e índices. O arquivo original continua sendo a fonte de conteúdo.</div></div>''',
           'Síntese arquitetural do texto fornecido · ' + source(EARQ, 'e-ARQ Brasil'))

    scores = [
        ('cliente/ano/mês puro', '2', '5', '1', '3', '4', '1'),
        ('cliente/assunto/ano', '4', '4', '2', '3', '3', '2'),
        ('assunto/cliente/ano', '5', '3', '2', '3', '3', '2'),
        ('Metadados sem pastas úteis', '5', '2–3', '5', '5', '4', '4'),
        ('Pastas + metadados + híbrido', '5', '5', '5', '5', '5', '4'),
    ]
    rows = ''.join('<tr>' + ''.join(f'<td>{value}</td>' for value in row) + '</tr>' for row in scores)
    future('''<h2>Comparar modelos de organização.</h2><p class="lead">Avaliação analítica fornecida para discussão. As notas não são resultados de um benchmark.</p><table class="future-score"><thead><tr><th>Modelo</th><th>Busca por<br>assunto</th><th>Navegação<br>humana</th><th>Multiassunto</th><th>Escala</th><th>Governança</th><th>Complexidade</th></tr></thead><tbody>''' + rows + '''</tbody></table><div class="future-two score-notes"><div><h3>O que a comparação sugere</h3><p>Pastas e metadados podem se complementar. Um arquivo pode ter vários assuntos sem precisar de várias cópias.</p></div><div><h3>Como ler a escala</h3><p>1 = baixo; 5 = alto. Em complexidade, uma nota alta significa mais esforço. Os resultados reais dependem da implementação.</p></div></div>''',
           'Notas reproduzidas do material fornecido pelo solicitante · julgamento qualitativo, sem validação empírica local')

    future('''<h2>Uma localização estável. Vários assuntos.</h2><div class="future-two"><div><h3>Estrutura física proposta</h3><pre>/Clientes
  /CLI-00431-empresa-alfa
    /2026
      /09
        /contratos
          2026-09-14_CLI-00431_
          ADITIVO_CTR-9876_DOC-001.pdf</pre><p class="small">Exemplo fictício. A estrutura de pastas do acervo ainda exige validação; nenhum arquivo será movido por esta proposta.</p></div><div><h3>Classificação independente do caminho</h3><pre>subjects: [
  "contratos.reajuste",
  "contratos.renovacao",
  "financeiro.indice_ipca"
]
keywords_generated: [
  "correção monetária", "IPCA"
]</pre><p class="small">Assuntos controlados e palavras sugeridas por IA têm papéis diferentes. Sugestões precisam de origem, confiança e revisão.</p></div></div><div class="future-callout">Um documento pode tratar de reajuste, SLA e proteção de dados. A pasta registra localização; os metadados representam essas relações.</div>''',
           'Convenção proposta, não regra adotada · ' + source(CONARQ, 'CONARQ: assunto, identificadores e restrição de acesso'))

    fields = [
        ('Identidade e origem', 'document_id, source_file_id, client_id, source_path, URL', 'ID lógico e referência ao original. O fileId do Drive já existe no inventário.'),
        ('Descrição', 'title, client_name, document_type, subjects[], keywords_generated[]', 'Filtrar por cliente/tipo e permitir vários assuntos.'),
        ('Datas distintas', 'document_date, effective_date, created_at, modified_at, ingested_at', 'Data do documento e vigência não são automaticamente a criação no Drive.'),
        ('Proveniência e versão', 'author, language, version, supersedes, status, content_hash', 'Origem, integridade e relação entre versões; alteração não implica aprovação.'),
        ('Acesso e retenção', 'allowed_principals, ACL_version, confidentiality, retention_class, retention_until, legal_hold', 'Autorização e política própria; client_id sozinho não concede acesso.'),
        ('Reprodutibilidade', 'schema_version, extraction_version, embedding_model_version', 'Identificar qual processo produziu texto, campos e vetores.'),
    ]
    for title, subset, note in [
        ('Identidade, descrição e datas.', fields[:3], 'O inventário atual já contém fileId, nome, caminho, tipo, criação, modificação e URL. Datas de negócio e assuntos semânticos ainda precisam de extração e validação.'),
        ('Versão, acesso e reprodutibilidade.', fields[3:], 'Campos propostos para governança. Cliente/CNPJ não substituem permissões; um hash de conteúdo não decide qual versão é aprovada nem qual prazo de guarda se aplica.'),
    ]:
        rows = ''.join(f'<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>' for a,b,c in subset)
        future('<h2>'+title+'</h2><p class="lead">Schema proposto para o piloto. Cada campo precisa de origem e regra de preenchimento.</p><table class="future-fields"><thead><tr><th>Grupo</th><th>Campos</th><th>Motivo</th></tr></thead><tbody>'+rows+'</tbody></table><div class="future-callout">'+note+'</div>',
               'Schema de projeto baseado no material fornecido · ' + source(EARQ, 'e-ARQ: gestão, descrição e segurança'))

    future('''<h2>Documentos longos têm assuntos por trecho.</h2><p class="lead">Chunk é um trecho indexável. A divisão deve respeitar a estrutura e ser avaliada com perguntas reais.</p><div class="chunk-document"><strong>Documento fictício: aditivo contratual</strong><span>Assuntos gerais: contrato · renovação · proteção de dados</span></div><div class="chunk-row"><div><b>Trecho 1</b><p>Definições e partes</p><code>subjects: [definicoes]</code></div><div><b>Trecho 2</b><p>Reajuste pelo IPCA</p><code>subjects: [reajuste, ipca]</code></div><div><b>Trecho 3</b><p>Dados pessoais</p><code>subjects: [lgpd]</code></div><div><b>Trecho 4</b><p>Rescisão e multa</p><code>subjects: [rescisao, multa]</code></div></div><div class="future-two"><div><h3>Trechos muito pequenos</h3><p>Podem perder contexto e multiplicar unidades de busca. Exigem vínculo com o documento e citações precisas.</p></div><div><h3>Trechos muito grandes</h3><p>Podem misturar assuntos e aumentar o contexto enviado ao modelo. Tamanho e sobreposição devem ser testados.</p></div></div><p class="small future-bottom">Preservar document_id, chunk_id, versão, localização no texto, hash e permissões. Não há chunking executado no acervo atual.</p>''',
           'Modelo conceitual do texto fornecido · trade-offs a medir no piloto; nenhum ganho quantitativo afirmado')

    future('''<h2>Arquitetura proposta para uma busca híbrida.</h2><div class="pipeline-label">Preparação em segundo plano</div><div class="future-pipeline"><div>Arquivos originais<br><small>Drive / pastas</small></div><span>→</span><div>Leitura autorizada<br><small>texto, versão e ACL</small></div><span>→</span><div>Catálogo e trechos<br><small>hash, assunto, origem</small></div><span>→</span><div>Índice lexical<br>+ índice vetorial</div></div><div class="pipeline-label">Consulta com identidade e permissão</div><div class="future-pipeline"><div>Usuário autenticado<br><small>perguntas e identidade</small></div><span>→</span><div>Filtros autorizados<br><small>ACL, cliente, tipo, datas</small></div><span>→</span><div>Lexical + semântica<br><small>combinar rankings</small></div><span>→</span><div>Trecho e fonte<br><small>resposta RAG opcional</small></div></div><div class="future-two"><div><h3>Combinar relevância</h3><p>Uma opção é RRF para fundir rankings. Reranking pode refinar um conjunto pequeno de candidatos.</p></div><div><h3>Verificar elegibilidade</h3><p>Permissões filtram a recuperação; a aplicação valida acesso antes de entregar texto, citação ou resposta em cache.</p></div></div><p class="small future-bottom">Não exige escolher fornecedor nesta fase. Revogação, exclusão e falhas de sincronização precisam de tratamento explícito.</p>''',
           'Fluxo de projeto · capacidades documentadas em ' + source(ELASTIC, 'Elastic') + ' e ' + source(OPENSEARCH, 'OpenSearch'))

    future('''<h2>Uma pergunta pode usar três mecanismos.</h2><p class="lead">“Aditivos do Cliente Alfa entre 2024 e 2026 que mudaram o índice de reajuste.”</p><div class="query-three"><div><h3>Filtros exatos</h3><pre>client_id = CLI-00431
type = aditivo
date >= 2024-01-01
date <= 2026-12-31
ACL permite o usuário</pre><p>Restringem quais documentos são elegíveis.</p></div><div><h3>Busca lexical</h3><pre>"reajuste"
OR "índice"
OR "IPCA"
OR "IGP-M"
BM25 / termos exatos</pre><p>Ajuda com nomes, códigos, números e expressões precisas.</p></div><div><h3>Busca semântica</h3><pre>"mudança do critério
usado para atualizar
o preço anualmente"

embeddings dos trechos</pre><p>Ajuda com conceitos e outras formas de dizer a mesma ideia.</p></div></div><div class="future-callout">Combinar → ordenar → avaliar → devolver trechos e fonte. Vetores não substituem identidade, filtros ou autorização.</div>''',
           'Exemplo fictício, pseudocódigo · ' + source(ELASTIC, 'Elastic: busca híbrida') + ' · ' + source(WEAVIATE, 'Weaviate: BM25 + vetores'))

    future('''<h2>Custo e governança fazem parte do desenho.</h2><div class="future-two"><div><h3>Processamento incremental</h3><table class="future-compact"><tbody><tr><td>Conteúdo inalterado</td><td>Reutilizar texto/vetores quando versão do pipeline permitir.</td></tr><tr><td>Pasta mudou</td><td>Atualizar localização e verificar permissões; conteúdo pode ser o mesmo.</td></tr><tr><td>Embedding mudou</td><td>Planejar reindexação com modelo e versão registrados.</td></tr><tr><td>Consulta chegou</td><td>Filtrar candidatos, limitar reranking e enviar apenas trechos úteis ao LLM.</td></tr></tbody></table><p class="small">Medir extração, tokens, índices, armazenamento, consultas e geração. Sem orçamento ou meta de latência validados.</p></div><div><h3>Controle do ciclo de vida</h3><p>Separar identidade, versão e estado aprovado. Data de modificação não indica qual versão é oficial.</p><p>Definir retenção por finalidade e requisitos aplicáveis, incluindo exceções de conservação e legal hold.</p><p>Quando a eliminação for devida, tratar também texto, chunks, vetores e caches derivados; revogação deve retirar acesso.</p><p class="small">LGPD não fornece um prazo universal para todo tratamento. Regras jurídicas e documentais precisam ser definidas no contexto.</p></div></div><div class="future-callout">Exemplo de escala, não volume do projeto: 1 milhão de documentos × 8 trechos = 8 milhões de unidades de recuperação.</div>''',
           'Decisões arquiteturais propostas · ' + source(ANPD, 'ANPD: finalidade e conservação') + ' · ' + source(EARQ, 'e-ARQ: ciclo de vida'))

    future('''<h2>Evoluir por etapas, sem mover tudo primeiro.</h2><p class="lead">Criar o catálogo sobre os arquivos existentes. Organização física e índice podem evoluir separadamente.</p><table class="future-roadmap"><thead><tr><th>Etapa</th><th>Trabalho</th><th>Evidência de conclusão</th></tr></thead><tbody><tr><td>Base atual</td><td>Inventário, IDs nativos, metadados e revisão.</td><td>Já executado no escopo visível; limites documentados.</td></tr><tr><td>Identidade e acesso</td><td>Consolidar client_id, versões e ACLs por identidade.</td><td>Entidades reconciliadas e testes de permissão.</td></tr><tr><td>Extração autorizada</td><td>Texto/OCR, hash e rastreabilidade.</td><td>Formatos suportados e falhas de extração registradas.</td></tr><tr><td>Temas e trechos</td><td>Taxonomia inicial, tags sugeridas e revisão.</td><td>Precisão avaliada; não inferir conteúdo só pelo nome.</td></tr><tr><td>Recuperação</td><td>Busca lexical, vetorial e fusão.</td><td>Índice com sincronização, exclusões e fontes.</td></tr><tr><td>Piloto e operação</td><td>Perguntas de referência, métricas, retenção e recuperação de falhas.</td><td>Qualidade, segurança, custo e latência medidos.</td></tr></tbody></table><p class="small future-bottom">Extração e indexação dependem de autorização. Segurança e retenção são requisitos desde o desenho, não uma atividade apenas no final.</p>''',
           'Plano proposto a partir do material fornecido · não implica autorização para indexar ou reorganizar o Drive')

    future('''<h2>Escolher com evidências do piloto.</h2><div class="future-two"><div><h3>Qualidade da recuperação</h3><p>Usar perguntas reais com respostas de referência. Medir precisão, recall e qualidade do ranking; observar falsos positivos e falsos negativos.</p><h3>Latência e consumo</h3><p>Registrar p50/p95, tempo de ingestão, tokens de extração/embeddings/geração e custo por consulta. Comparar condições equivalentes.</p></div><div><h3>Segurança e atualização</h3><p>Testar usuários com acessos diferentes, revogação, exclusão, cache, versões antigas e documentos não extraídos.</p><h3>Operação humana</h3><p>Sugerir assuntos e destinos; revisar ambiguidades. Manter possibilidade de navegar em pastas e corrigir dados.</p></div></div><div class="future-callout future-conclusion"><strong>Pastas para contexto humano.<br>Metadados para estrutura lógica.<br>Índices para recuperar informação.</strong></div><p class="small future-bottom">Não há benchmark universal, fornecedor escolhido ou ganho de RAG comprovado no acervo atual. Primeiro medir uma amostra autorizada.</p>''',
           'Critérios propostos, sem metas acordadas · material fornecido e documentação primária de recuperação/gestão')

    refs = [(EARQ, 'CONARQ — e-ARQ Brasil, versão 2', 'Requisitos e metadados de gestão documental.'),
            (CONARQ, 'CONARQ — Resolução 24/2006', 'Metadados para transferência/recolhimento a instituições públicas; referência, sem presumir aplicação geral ao projeto.'),
            (ELASTIC, 'Elastic — Hybrid search', 'Busca textual + vetorial e combinação por RRF.'),
            (OPENSEARCH, 'OpenSearch — Hybrid search', 'Busca híbrida e pipelines de combinação.'),
            (WEAVIATE, 'Weaviate — Hybrid search', 'Combinação de BM25 e vetores.'),
            (ANPD, 'ANPD — Perguntas frequentes, item 5.5', 'Prazo de tratamento, término e hipóteses de conservação.')]
    items = ''.join(f'<li>{source(url, title)}<span>{description}</span></li>' for url,title,description in refs)
    future('<h2>Referências verificáveis e limites da proposta.</h2><ul class="future-references">'+items+'''</ul><p class="small">Referências primárias verificadas. Notas de 1 a 5 e exemplos são propostas, não medições locais. Estudos sem identificação completa no texto recebido não foram usados como evidência.</p>''',
           'Referências primárias consultadas · nenhuma infraestrutura implantada ou conteúdo extraído nesta atualização')


CSS = '''
/* === CONTINUIDADE: PASTAS, METADADOS E RECUPERAÇÃO === */
.future-label{position:relative;display:inline-block;font-size:20px;color:#b8d9ff;border-bottom:1px solid #42678e;padding-bottom:8px;margin-bottom:22px}
.future-label+h2{font-size:53px;margin-bottom:24px}.future-opening h2{font-size:66px;margin:10px 0 28px;line-height:1.15}.future-two{display:grid;grid-template-columns:1fr 1fr;gap:65px;margin-top:30px}.future-two p{font-size:27px;margin:0 0 20px}.future-two h3{font-size:30px;margin-bottom:16px}
pre{font:25px/1.48 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#102b4b;border-radius:12px;padding:25px;margin:22px 0;color:#d9eaff}code{font:21px/1.4 ui-monospace,Consolas,monospace;color:#b8d9ff}
.future-callout{font-size:27px;line-height:1.45;background:#102b4b;padding:25px 30px;border-radius:12px;margin-top:30px;color:#dbeaff}.future-bottom{margin-top:25px;font-size:23px}.future-score,.future-fields,.future-roadmap{width:100%;border-collapse:collapse}.future-score th{font-size:21px;padding:15px 12px}.future-score td{font-size:26px;padding:18px 12px;text-align:center}.future-score td:first-child{text-align:left;width:29%}.future-score tbody tr:last-child{background:#153958;color:#e6f2ff}.score-notes p{font-size:25px}.future-fields th{font-size:21px}.future-fields td{font-size:23px;line-height:1.4;padding:20px 15px}.future-fields td:first-child{width:18%;color:#8bc7ff}.future-fields td:nth-child(2){width:45%;font-family:ui-monospace,Consolas,monospace;font-size:21px}
.chunk-document{display:flex;justify-content:space-between;gap:30px;padding:27px;background:#102b4b;font-size:27px;margin:25px 0}.chunk-document span{font-size:24px;color:var(--muted)}.chunk-row{display:grid;grid-template-columns:repeat(4,1fr);gap:28px;margin:30px 0 45px}.chunk-row>div{border-top:2px solid #70b8ff;padding-top:20px}.chunk-row b{font-size:29px}.chunk-row p{font-size:26px;margin:16px 0 22px}.chunk-row code{font-size:20px;overflow-wrap:anywhere}
.pipeline-label{color:#91c8ff;font-size:25px;margin:25px 0 18px}.future-pipeline{display:flex;align-items:center;gap:20px;margin-bottom:35px}.future-pipeline div{flex:1;align-self:stretch;background:#102b4b;padding:25px 20px;border-radius:10px;font-size:27px;line-height:1.45}.future-pipeline small{font-size:22px;color:var(--muted)}.future-pipeline span{color:#70b8ff;font-size:34px}.future-pipeline+.future-two{margin-top:25px}.query-three{display:grid;grid-template-columns:repeat(3,1fr);gap:40px;margin-top:30px}.query-three pre{font-size:24px;min-height:245px}.query-three p{font-size:25px}.query-three h3{font-size:30px}
.future-compact{border-collapse:collapse;width:100%;margin-bottom:20px}.future-compact td{font-size:24px;padding:18px 10px}.future-compact td:first-child{color:#91c8ff;width:34%}.future-roadmap th{font-size:21px}.future-roadmap td{font-size:24px;padding:14px 14px;line-height:1.4}.future-roadmap td:first-child{color:#91c8ff;width:21%}.future-conclusion strong{font-size:36px;line-height:1.4}.future-references{padding:0;list-style:none;margin:30px 0}.future-references li{padding:15px 0;border-bottom:1px solid #294565;font-size:26px}.future-references span{display:block;font-size:22px;color:var(--muted);line-height:1.4;margin-top:5px}.section-nav{font-size:12px}.deck-controls button.section-nav{padding:8px}.future-opening .small{font-size:23px}
'''
