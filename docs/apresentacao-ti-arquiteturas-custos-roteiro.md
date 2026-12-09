# Documenta Works — IA para buscar informações / reunião com TI

Data: 06/11/2026. Arquiteturas propostas, nenhuma implantação.

## 1. Uma IA para encontrar informações.
Documenta Works · proposta de busca inteligente · conversa com a TI

   Perguntar em linguagem natural.  Encontrar dados com fontes.   Uma IA que localiza documentos, recupera informações autorizadas e aponta de onde veio cada resposta.    Exemplos de uso propostos  “Onde está o kickoff deste cliente?” “Qual foi o escopo do projeto?” “Existe contrato de suporte vigente?”  Exemplos de perguntas, não respostas já comprovadas. Arquitetura e custos em blocos separados.   

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 2. O ponto de partida é um acervo pequeno.
Dimensionamento observado, sem confundir GB com tokens ou páginas.

   1.500  arquivos inventariados    2,774 GB  volume nativo estimado    1,503 GB  cenário de exportação      Como chegamos ao tamanho  1.499 sizes retornados pelo Drive. Um Sheets estimado em 10.180 bytes pela mediana dos outros 121. GB decimal.    Como interpretar a exportação  Comuns originais + Docs/Slides/Sheets em PDF por amostra + dois Forms no tamanho Drive. Não equivale ao tamanho do texto extraído.    O levantamento é a base da futura busca por IA. Hoje o agente encontra documentos por metadados; responder sobre conteúdo exige extração e RAG autorizados. 

Fonte: Fonte: levantamento local de 04/11 · inventário de 03/11 · memória de volumetria preservada

## 3. Três formas de entregar a mesma busca por IA.
O objetivo é consultar dados. Ingestão e organização são camadas de apoio.

    Forma de acesso  Como a IA busca  Quando considerar      Agente local  Pergunta → ferramentas de busca → catálogo; conteúdo/RAG como evolução autorizada  Operadores internos e piloto supervisionado    Site com IA na AWS  Pergunta → índice autorizado → trechos → modelo → resposta com fontes  Equipe precisa consultar conteúdo de forma compartilhada    Amazon Quick  Pergunta no workspace → conector/índice Drive → resposta com fontes  Preferência por uma solução gerenciada     O processamento sob demanda na AWS prepara e atualiza os dados dessas opções. Sozinho, ele não é a IA de consulta. 

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 4. A · Conversar com um agente de busca
Uma interface de IA operada pelo usuário, com acesso restrito às fontes.

   Usuário  Pergunta em linguagem natural   →   Agente + MCP  Escolhe ferramenta de busca   →   Catálogo autorizado  Localiza cliente, tema e URL   →   Resposta  Documentos e fontes      O que já demonstramos  Buscar kickoff por cliente e devolver nomes, caminhos, datas e links do inventário local. Não significa ler ou resumir o conteúdo dos documentos.    Evolução para buscar informações  Autorizar extração de conteúdo e RAG, recuperar trechos relevantes e responder com citações. Validar identidade, acesso, fonte e atualização antes de responder.    O modelo recebe apenas o contexto autorizado necessário. O agente não ganha permissão de contratos TiFlux por estar no Kiro. 

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 5. B · Preparar os dados para a IA buscar
Pipeline de apoio: atualizar o catálogo ou preparar conteúdo, não substituir o atendimento à pergunta.

   APIs autorizadas  Drive, Triskelion e TiFlux   →   ECS Fargate  Coleta e tratamento   →   S3 privado  Catálogo, texto autorizado e origem   →   Índice de consulta  Alimenta agente ou site      Papel no produto  Identificar documentos e clientes, preservar IDs e links, detectar alterações e preparar o material que a IA poderá recuperar. A resposta ao usuário acontece no agente ou no site.    Processamento sob demanda  Executar por agenda ou solicitação; encerrar a task ao terminar. Retenção, credenciais e permissões continuam sendo geridas. Conteúdo diário pode exigir atualização incremental.    Rede inicial proposta: saída HTTPS autorizada, sem entrada pública na task e IAM mínimo. Custos de conteúdo/embeddings entram no cenário RAG; o batch isolado cobre o levantamento. 

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 6. C · Um site com IA para buscar informações
Pergunta → busca autorizada → trechos relevantes → resposta com fontes. RAG proposto, não implantado.

   Drive autorizado  Extração incremental   →   Fargate → S3  Texto e metadados   →   Titan + S3 Vectors  Trechos e embeddings      Site + SSO  Usuário autenticado   →   API + Lambda  ACL + busca lexical/vetorial   →   Bedrock Nova Lite  Resposta com citações      Fronteira de segurança  Filtrar por identidade e ACL antes de recuperar trechos; conferir acesso vigente no Drive antes da resposta. CNPJ/cliente não concede acesso.    Atualização e desempenho  Indexar em segundo plano; não percorrer o Drive a cada pergunta. Propagar exclusões/revogações. Medir p50/p95; sem promessa de latência.    S3 Vectors atende busca vetorial; busca exata pode começar com catálogo lexical pequeno. Reavaliar mecanismo híbrido se a qualidade/escala exigir. Nenhum índice foi implantado. 

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 7. D · Amazon Quick com conector Google Drive
Uma opção gerenciada para discutir, com validação de plano e identidade.

   Google Drive  Raiz e contas autorizadas   →   Conector Quick  Indexação + ACL   →   Workspace Quick  Perguntas e fontes      Potencial  Evitar construir toda a interface e parte da ingestão. A documentação informa suporte a ACL do Drive e checagem de permissão na consulta.    Validações indispensáveis  Plano organizacional, região, SSO/Google identity, escopo do conector, formatos, exclusões, revogações e limites de uso. Testar com dois usuários de permissões distintas.    Não confundir Amazon Quick com um painel Quick Sight. O conector Drive não libera a API de contratos do TiFlux; essa integração exige autorização própria. 

Fonte: Fontes:  Quick ACL Drive  ·  Quick preços  · configuração ainda não comprovada

## 8. O que a IA pode consultar e responder?
Acesso aos dados é parte do comportamento da busca, não só da infraestrutura.

   Quem pergunta  Quais usuários e grupos usarão a IA? O acesso varia por cliente e documento? Como ligar a identidade do site/agente às permissões do Drive?    Que dados entram  Só nomes e links, ou também conteúdo? Contratos e dados pessoais podem ser processados? Quais modelos, serviços, região e retenção são autorizados?    Como a resposta é confiável  Exigir fontes, informar data da coleta e distinguir evidência de hipótese. Se faltar documento ou permissão, dizer que não foi possível confirmar.    A IA deve buscar antes de responder. Nome de cliente e CNPJ ajudam a localizar; não concedem acesso. Uma pergunta sobre contrato não pode receber resposta baseada apenas em cadastro ativo. 

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 9. TiFlux: contratos seguem bloqueados por permissão
Precisamos de uma fonte contratual para responder sobre suporte.

   HTTP 403  GET /api/v2/contracts  Última verificação: 04/11/2026. Cadastro de clientes acessível; contratos negados. Não foi feita nova consulta para este slide.  Monitoramento/FinOps no Triskelion e cadastro ativo no TiFlux não comprovam a vigência de um contrato de suporte.    Perguntas para a TI / administrador   Qual perfil ou escopo de leitura libera esse endpoint para a integração?  O bloqueio é da credencial, do tenant ou da disponibilidade do módulo?  Quais campos ligam contrato ao cliente: ID, CNPJ, tipo, vigência, status e cancelamento?  Podemos validar um caso de suporte conhecido? Se não, qual exportação oficial pode substituir a API?    

Fonte: Fonte: evidência local tiflux-contratos-permissao.json · acesso de leitura solicitado, sem ampliar privilégios automaticamente

## 10. Perguntas para fechar a arquitetura
Registrar responsável e decisão; pendência não vira suposição.

    Tema  Pergunta para a TI  Decisão esperada      Hospedagem  Há conta AWS e ambiente aprovados? Região? Preferem ambiente próprio?  Conta/região, owner e fronteira do piloto    Rede e SSO  Saída para Google/TiFlux é permitida? Site público autenticado ou interno?  Conectividade, IdP e política de autenticação    Uso real  Quem consulta e com que frequência? Só duas campanhas ou busca diária?  Usuários, consultas/mês e atualização    Conteúdo e IA  Quais documentos e modelos podem ser usados? OCR é necessário?  Amostra autorizada, formatos e restrições    Suporte  Quem pode liberar os contratos TiFlux ou fornecer extrato oficial?  Owner, escopo de leitura e critério de vigência    

Fonte: Proposta para discussão · nenhuma infraestrutura implantada

## 11. Validar uma IA útil, com perguntas reais.
O piloto precisa provar que encontra a informação certa e respeita as permissões.

   Começar pela busca demonstrável  Selecionar clientes e documentos autorizados. Testar “onde está o kickoff?” e conferir se os links, nomes e datas correspondem à pergunta.    Evoluir para respostas de conteúdo  Com RAG autorizado, testar escopo, decisões e informações de documentos. Pedir trechos e fontes; perguntas de contrato aguardam a fonte contratual.    Comparar agente, site AWS e Quick pelas mesmas perguntas: encontrou? citou? respeitou acesso? informou limites? Quanto demorou e custou?  Resultado esperado da call: fonte autorizada, usuários, arquitetura do piloto, responsável e critérios de aceite. A organização de pastas é preparação; a entrega desejada é a busca por IA. 

Fonte: Fim do bloco da IA de busca · os próximos slides são um apêndice de custos

## 12. Custos: premissas antes dos números
USD · us-east-1 de referência · preços públicos consultados em 06/11/2026.

    Variável  Hipótese usada — não medida      Campanhas de ingestão  2 por ano; 4h de Fargate por campanha, 1 vCPU e 2 GiB    Armazenamento  3 GiB reservados no batch; 6 GiB no portal; 3 segredos por 12 meses    RAG  10 milhões de tokens por carga, 10 mil vetores/0,1 GiB lógico    Perguntas  500/mês = 6.000/ano; 5.000 tokens de entrada + 500 de saída por pergunta    Quick  5 usuários organizacionais; conta nova; sem uso adicional ou excesso de índice     GB de arquivo não determina tokens, páginas ou número de trechos. Sem créditos gratuitos, descontos, impostos, câmbio ou mão de obra. OCR e rede privada exigida não incluídos. 

Fonte: Apêndice opcional · hipóteses para ordem de grandeza, não fatura

## 13. Comparação anual: cargas e compromissos distintos
Agente, site e Quick entregam a busca. O batch é apoio de preparação e tem custo separado.

    Alternativa  Estimativa / compromisso  O que continua entre execuções      A · Agente local  AWS US$0; licença Kiro separada  Pro individual: referência US$240/ano por operador; novo pool mínimo 2 assentos: US$480/ano    B · Preparação de dados AWS  Modelo ~US$21/ano; envelope US$20–60/ano  S3 e segredos por 12 meses; 8h/ano de compute. Não é custo de uma IA completa    C · Portal RAG AWS  Modelo ~US$30/ano; envelope US$30–100/ano  Conteúdo, vetores e segredos persistem; 6.000 perguntas/ano neste cenário    D · Quick Professional  US$350/mês; US$4.200/ano  US$250/mês por conta + 5 × US$20/mês; extras à parte     Envelopes são provisões de planejamento, não intervalos estatísticos. SSO usa IdP existente; novas licenças externas, implantação e manutenção não incluídas. Confirmar contrato Kiro Pro legado versus pooling da empresa. 

Fonte: Fontes: memória de cálculo CSV/JSON ·  Quick preços  ·  Kiro 

## 14. De onde saem os ~US$21 e ~US$30 por ano?
Baixo volume pode ter pouca despesa de nuvem e ainda exigir trabalho de engenharia.

   B · Batch / duas campanhas     Componente  USD/ano      Fargate + IPv4 (8h)  0.43    S3 (3 GiB / 12 meses)  0.83    Três segredos / 12 meses  14.40    Provisão operacional  5.00    Total modelado  20.66       C · RAG / 6.000 perguntas     Componente  USD/ano      Ingestão + S3 + segredos  16.49    Embeddings + vetores storage/PUT  0.51    Nova Lite: entrada + saída  2.52    Lambda duração + provisão portal  10.30    Total modelado  29.82       Titan V2: US$0,02/M tokens. Nova Lite: US$0,06/M entrada e US$0,24/M saída. Modelos baratos são hipótese técnica: qualidade em português e fidelidade precisam passar no piloto. 

Fonte: Catálogo público Bedrock de 02/11 consultado em 06/11 ·  Fargate  ·  S3  ·  Secrets Manager 

## 15. Duas vezes por ano não significa custo zero no intervalo.
O que realmente pode ser desligado e o que precisa de retenção.

    Alternativa  Cenário de uso esporádico  Limite      Agente local  Pro individual por dois meses: US$40 de referência; novo pool de dois assentos: US$80  Somente se contratação/cancelamento forem permitidos; confirmar plano corporativo, extras e continuidade    Batch AWS  Task encerra após cada campanha; base anual modelada já considera 12 meses de S3/segredos  Armazenamento, logs, credenciais e retenção não desaparecem ao parar compute    Portal RAG  Sem chamadas, Lambda/modelo não inferem; índice e segredos permanecem  Desligar acesso/limpar dados exige plano; manter permissões atualizadas é contínuo    Quick Professional  5 usuários, dois meses completos: US$700 condicionais; doze meses: US$4.200  Não é plano “por execução”. Confirmar cancelamento, reindexação, retenção e período faturável     Se a empresa já usa Quick e a taxa de conta já está coberta, avaliar custo incremental e rateio. Não presumimos essa condição. 

Fonte: Fontes:  Quick preços  ·  Kiro  · premissas explícitas de calendário

## 16. O que pode aumentar a previsão?
Custos não dimensionados ainda: preencher após a call com a TI.

   Conteúdo e qualidade  OCR por página, vídeos/áudio, planilhas complexas, parsing gerenciado, reranking e modelos maiores. Tokens reais ainda não foram medidos.    Segurança e rede  NAT, endpoints privados, WAF, chaves dedicadas, trilhas de auditoria e licenças de identidade. Reorçar se forem requisitos.    Escala e operação  Mais usuários, perguntas, versões e índices; implantação, suporte, backup/restore, testes e manutenção humana não entram na conta de infraestrutura.    Fórmula de fechamento: custo fixo de retenção/licença + ingestões × custo por carga + perguntas × custo por resposta + operação humana.  Usar budgets e limites de uso no piloto. Medir uma carga e um conjunto de perguntas antes de contratar a arquitetura definitiva. 

Fonte: Estimativa preliminar; nenhum recurso AWS consultado ou criado

## 17. Fontes e decisões que faltam
Material preparado por David · referências e premissas rastreáveis.

   Bedrock    Catálogo Bedrock    Fargate    S3    Secrets Manager    Lambda    API Gateway    IPv4 / VPC    Quick preços    Quick ACL Drive    Kiro    Evidências locais: volumetria e contratos de 04/11; catálogo de preços público Bedrock versão 20261102165015. Fontes de preços verificadas em 06/11. Não foram consultados faturamento ou recursos da conta do cliente.  Confirmar com a TI: região e residência · amostra e ACL · contratos TiFlux · frequência · usuários · owner · orçamento e critério de aceite. 

Fonte: Fontes públicas primárias e relatórios locais; propostas não implantadas

## Links de referência
- Bedrock: https://aws.amazon.com/bedrock/pricing/
- Catálogo Bedrock: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json
- Fargate: https://aws.amazon.com/fargate/pricing/
- S3: https://aws.amazon.com/s3/pricing/
- Secrets Manager: https://aws.amazon.com/secrets-manager/pricing/
- Lambda: https://aws.amazon.com/lambda/pricing/
- API Gateway: https://aws.amazon.com/api-gateway/pricing/
- IPv4 / VPC: https://aws.amazon.com/vpc/pricing/
- Quick preços: https://aws.amazon.com/quick/pricing/
- Quick ACL Drive: https://docs.aws.amazon.com/quick/latest/userguide/google-drive-kb-acl.html
- Kiro: https://kiro.dev/pricing/
