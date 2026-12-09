# Documenta Works — documentação completa do projeto

> **Evolução posterior nesta mesma data:** o agente portátil e o instalador foram implementados. Consulte [instalação, operação, testes e limitações da candidata 0.2.0](instalacao-documenta-works.md). As seções históricas abaixo descrevem o piloto anterior; OAuth/cofre reais e homologação completa nas plataformas continuam pendentes.

> **Objetivo do produto:** permitir que uma pessoa pergunte em linguagem natural, encontre dados e documentos autorizados e receba uma resposta com fontes verificáveis.
>
> **Estado documentado em:** 06/11/2026, America/Sao_Paulo. Os levantamentos mencionados são de 03 e 04/11; não houve nova varredura ou consulta contratual para escrever este documento.
>
> **Projeto local:** `/home/davidwp/smart-folder-local-only`. Este documento descreve a implementação existente, as evidências produzidas e as opções de continuidade. Não equivale a um aceite final da Etapa 1 ou a uma arquitetura já implantada na AWS.

## Índice

- [1. Visão geral](#1-visão-geral)
- [2. O que existe hoje e o que é proposta](#2-o-que-existe-hoje-e-o-que-é-proposta)
- [3. Histórico e contexto da Etapa 1](#3-histórico-e-contexto-da-etapa-1)
- [4. Escopo do levantamento](#4-escopo-do-levantamento)
- [5. Fontes de dados e suas responsabilidades](#5-fontes-de-dados-e-suas-responsabilidades)
- [6. Arquitetura implementada](#6-arquitetura-implementada)
- [7. Como a conexão com o Google Drive funciona](#7-como-a-conexão-com-o-google-drive-funciona)
- [8. Portal local de validação](#8-portal-local-de-validação)
- [9. Inventário e metadados](#9-inventário-e-metadados)
- [10. Identidade: cliente, CNPJ, filial e alias](#10-identidade-cliente-cnpj-filial-e-alias)
- [11. Resultados e denominadores corretos](#11-resultados-e-denominadores-corretos)
- [12. Temas e classificação documental](#12-temas-e-classificação-documental)
- [13. Volumetria: tamanho no Drive e cenário de exportação](#13-volumetria-tamanho-no-drive-e-cenário-de-exportação)
- [14. Organização de pastas: fluxo e testes reais](#14-organização-de-pastas-fluxo-e-testes-reais)
- [15. Agente Documenta Works no Kiro](#15-agente-documenta-works-no-kiro)
- [16. RAG futuro: buscar informação no conteúdo](#16-rag-futuro-buscar-informação-no-conteúdo)
- [17. Opções de arquitetura](#17-opções-de-arquitetura)
- [18. Custos: observado, referência e estimativa](#18-custos-observado-referência-e-estimativa)
- [19. Contratos de suporte e bloqueio TiFlux](#19-contratos-de-suporte-e-bloqueio-tiflux)
- [20. Estrutura do projeto e arquivos principais](#20-estrutura-do-projeto-e-arquivos-principais)
- [21. Como operar localmente](#21-como-operar-localmente)
- [22. Entregáveis para consulta](#22-entregáveis-para-consulta)
- [23. Validações realizadas e seus limites](#23-validações-realizadas-e-seus-limites)
- [24. Pendências e próximos passos](#24-pendências-e-próximos-passos)
- [25. Referências técnicas](#25-referências-técnicas)

## 1. Visão geral

O Documenta Works começou pelo levantamento da documentação de clientes no Google Drive e pela comparação das identidades existentes no Triskelion e no TiFlux. O problema inicial era descobrir quais arquivos existiam, de quais clientes eram, onde estavam e quais associações precisavam de revisão.

O trabalho resultou em uma aplicação local de validação, um inventário documental, relatórios e um agente de consulta no Kiro. Esses componentes formam a base para o produto desejado: **uma IA de busca de informações**.

A organização física das pastas é uma atividade de apoio. Ela pode facilitar a navegação humana, mas não substitui o catálogo, os metadados, as permissões e a recuperação de conteúdo necessários à IA.

Exemplos de perguntas:

- “Onde encontro o kickoff do cliente?”
- “Quais assessments existem para esse cliente?”
- “Quando esse documento foi modificado?”
- “Qual foi o escopo aprovado nesse projeto?”
- “Existe um contrato de suporte vigente?”

As três primeiras perguntas podem ser atendidas pelo inventário de metadados, dentro de seus limites. Responder sobre escopo exige acesso ao conteúdo. Confirmar contrato vigente exige uma fonte contratual autorizada e atualizada; não pode ser deduzido de um nome de pasta ou de um cadastro ativo.

## 2. O que existe hoje e o que é proposta

| Componente | Situação | Limite importante |
|---|---|---|
| Portal local de validação | Implementado | Aplicação de operador local; não é um serviço multiusuário corporativo publicado. |
| Integrações cadastrais Triskelion, Drive e TiFlux | Implementadas | Dependem de credenciais e permissões das respectivas APIs. |
| Inventário recursivo da raiz técnica | Implementado e executado | Completo somente no escopo alcançável na coleta; atalhos não foram seguidos. |
| Revisão de associações | Implementada, com decisões locais persistidas | Aceite humano é diferente de prova de contrato ou de grupo societário. |
| Organizador com plano e aprovação | Implementado e testado | Movimenta arquivos apenas no fluxo aprovado; não deve ser confundido com a busca. |
| Histórico das alterações no Drive | Implementado | Registra resultados locais; conferir o estado atual do Drive antes de reverter. |
| Agente Documenta Works no Kiro | Implementado e demonstrado pelo solicitante | Consulta metadados locais; não lê documentos nem verifica ACL atual. |
| Slides interativos no portal | Implementados | Demonstração da busca local não chama o modelo Kiro. |
| Planilhas de clientes, aliases, volumetria e auditoria | Geradas | São recortes datados, com regras e fontes explícitas. |
| RAG de conteúdo e site de busca corporativa | Propostos | Sem índice vetorial de conteúdo ou infraestrutura AWS implantados neste trabalho. |
| Acesso à API de contratos do TiFlux | Bloqueado na última verificação | HTTP 403 em 04/11/2026. |
| Cadastro de novos aliases nas APIs | Pendente de validação e acesso de escrita | As exportações não cadastraram apelidos no Triskelion. |

## 3. Histórico e contexto da Etapa 1

A primeira semana produziu o portal local para alinhar e validar as informações das fontes. O projeto e suas tarefas são acompanhados no ClickUp; o Trello foi usado para espelhar tarefas e registrar evidências de execução.

- [ClickUp — lista do projeto](https://app.clickup.com/90132741201/v/li/1400360000006765).
- [Trello — Projeto Documenta Works](https://trello.com/b/6tQirzXA/projeto-documenta-works).

Essas ferramentas organizam o trabalho, responsáveis e evidências. Elas não são o índice documental nem a fonte de contratos.

| Data | Evidência principal |
|---|---|
| 26/10/2026 | Referência histórica de 205 entradas de clientes, baseada em monitoramento e/ou FinOps no Triskelion. |
| 29/10/2026 | Duas execuções de organização: nove arquivos em Softplan e quatro em 3 Corações. |
| 03/11/2026 | Inventário de 1.500 arquivos e 641 pastas; agente e demonstrações de busca. |
| 04/11/2026 | Volumetria, auditoria dos movimentos, revisão de nomes e planilhas de fechamento. |
| 06/11/2026 | Apresentação para a TI, comparando agente, site AWS e Amazon Quick para a busca por IA. |

O prazo informado pelo solicitante para a Etapa 1 é **09/11/2026**, com reunião às 10h. Datas históricas diferentes em tarefas não alteram esse alinhamento. Este documento não marca tarefas como concluídas e não afirma um status remoto atualizado de Trello/ClickUp.

## 4. Escopo do levantamento

Raiz autorizada:

[Clientes - Documentação Técnica](https://drive.google.com/drive/folders/0B8P-Xu51RvM-Zmw5NGhxeEZGcUU)

O inventário percorre essa raiz e suas subpastas alcançáveis. A pasta direta abaixo da raiz é usada como contexto inicial de cliente; arquivos soltos na raiz podem não ter cliente identificado.

Regras de escopo:

- Arquivos são identificados por `fileId`, não somente por nome.
- A paginação deve terminar para a coleta ser considerada completa.
- Atalhos são contabilizados, mas seus destinos não são percorridos.
- Acesso negado, erro ou pasta pendente precisa ser registrado.
- “Completo” significa completo no alcance da credencial e naquela execução.
- Outras pastas e Drives existem, mas o solicitante os adiou para depois da Fase 2; não foram incorporados automaticamente.

Referência detalhada: [Escopo do inventário da Fase 1](escopo-inventario-fase-1.md).

## 5. Fontes de dados e suas responsabilidades

| Fonte | Dados utilizados | Para que serve | O que não comprova |
|---|---|---|---|
| Triskelion Core | ID público, nome, CNPJ, apelidos, IDs TiFlux e flags de contas disponíveis | Identidade e cruzamento cadastral; referência histórica monitoramento/FinOps | A existência de todo tipo de contrato de suporte. |
| Google Drive | IDs, nomes, MIME, pasta de origem, caminho, datas, versão e URL; size em coleta complementar | Localização, inventário, volumetria e evidência de origem | Que o cliente está ativo ou que o usuário atual pode abrir qualquer arquivo listado. |
| TiFlux — clientes | ID, nome, razão social, CNPJ e status cadastral | Conferir identidades e referências entre sistemas | Que o contrato está vigente. |
| TiFlux — contratos | Endpoint de contratos solicitado | Fonte desejada de serviço, vigência e status | Dados indisponíveis com a permissão atual; nenhuma vigência foi presumida. |
| Decisões humanas locais | Vínculos aceitos, revisáveis ou recusados, com histórico | Registrar avaliação operacional | Prova societária ou concessão de acesso a documentos. |
| ClickUp e Trello | Tarefas, descrições e evidências | Acompanhamento do projeto | Base documental ou contratual. |

### A referência histórica de “ativos”

A base contém **205 entradas de nomes** do snapshot de 26/10. O critério utilizado foi existir ao menos uma conta AWS com `monitoramento=true` ou `finops=true`.

Essa referência precisa aparecer com data e critério. Ela não deve ser apresentada como uma lista universal e atual de contratos ativos, especialmente de suporte.

## 6. Arquitetura implementada

```mermaid
flowchart LR
    T[Triskelion API] --> A[Adaptadores Python]
    D[Google Drive API via OAuth] --> A
    F[TiFlux API de clientes] --> A
    A --> P[Portal local de validação]
    P --> V[Decisões humanas locais]
    D --> S[Varredura recursiva de metadados]
    S --> I[inventory_latest.json]
    I --> R[Indicadores e relatórios]
    I --> M[MCP local de busca]
    M --> K[Agente Kiro]
    K --> U[Links e metadados com origem]
```

Fluxos distintos:

1. **Atualização cadastral:** o portal consulta as três fontes e reconcilia seus registros.
2. **Varredura documental:** um coletor percorre a raiz do Drive e grava o inventário.
3. **Busca do agente:** o MCP consulta o inventário local e devolve resultados selecionados ao modelo.
4. **Organização:** um plano é revisado e aprovado antes de alterar o Drive.
5. **Relatórios:** scripts geram planilhas com métricas e evidências datadas.

Atualizar um desses fluxos não atualiza necessariamente os demais.

## 7. Como a conexão com o Google Drive funciona

A implementação usa a **API Google Drive com OAuth**, por meio do projeto/aplicação Google já configurado no ambiente. O nome e o ID do projeto Google não foram novamente auditados para esta documentação.

O fluxo implementado é:

1. Ler a configuração OAuth do cliente e a credencial de autorização armazenadas localmente.
2. Trocar o `refresh_token` por um `access_token` no endpoint OAuth do Google.
3. Manter o token de acesso em memória para as chamadas da execução.
4. Consultar arquivos e pastas pela API, com paginação e parâmetros de suporte a Drives compartilhados quando aplicáveis.
5. Usar a chave de recurso da raiz, se configurada e necessária.
6. Devolver ao navegador somente os campos de negócio necessários, sem serializar tokens.

Configuração usada pelo código, sem reproduzir valores secretos:

- `~/.config/smart-folder/dashboard.json`: referências locais e escopo da raiz.
- `~/.config/mcp-gdrive/gcp-oauth.keys.json`: configuração OAuth da aplicação.
- `~/.config/mcp-google-drive/credentials.json`: autorização OAuth local.
- `~/.config/tiflux/credentials.env`: credencial TiFlux, conforme configuração.
- Credencial Triskelion: variável ou arquivo protegido apontado pela configuração.

Não é necessário colar tokens em HTML, planilhas ou prompts para executar a integração. Mudança de máquina exige configurar as credenciais, runtimes e caminhos; a cópia do código não transporta automaticamente o acesso.

## 8. Portal local de validação

O portal foi criado para conferir os metadados e as identidades antes de agir sobre o acervo. Ele não é a ferramenta de gestão do projeto e não é, por si só, um RAG de conteúdo.

| Módulo | Função |
|---|---|
| Consolidado | Reunir registros relacionados das fontes e visualizar lacunas. |
| Triskelion | Exibir os cadastros retornados pela integração. |
| Google Drive | Mostrar pastas diretas da raiz, com ID e link. |
| TiFlux | Conferir nome, razão social, CNPJ e status cadastral. |
| Vinculações | Aceitar, revisar ou recusar associações propostas. |
| Painel documental | Quantificar temas, arquivos e cobertura, com informações de origem. |
| Resumo das execuções | Apresentar o recorte das duas execuções verificadas de 29/10. |
| Alterações no Drive | Exibir histórico persistido e referências ao Drive. |
| Apresentação · Etapa 1 | Slides interativos, indicadores e busca real no inventário local. |
| Arquiteturas RAG | Opções futuras, diagramas e critérios de escolha. |

O botão **Atualizar APIs** renova cadastros. Ele não dispara a varredura recursiva dos 1.500 arquivos, não mede novamente o volume nem extrai conteúdo.

As decisões são persistidas localmente. Nas consultas cadastrais, falhas não devem apagar silenciosamente dados anteriores válidos; a interface deve mostrar estado e data da fonte.

### Segurança do portal

O fork foi preparado para escutar em `127.0.0.1`. O servidor aplica validação de Host, Origin nos POSTs, proteção contra requisições cross-site e rejeição de cabeçalhos de encaminhamento, além de uma lista explícita de arquivos estáticos permitidos.

Isso reduz exposição direta à rede. **Não significa que ninguém possa obter os tokens em qualquer situação.** Malware, processos locais, extensões maliciosas, compartilhamento de credenciais e túneis podem introduzir riscos. O portal não foi validado como ambiente corporativo multiusuário.

## 9. Inventário e metadados

Arquivo principal:

`src/smart_folder/panel_data/inventory_latest.json`

| Campo | Significado |
|---|---|
| `id` | ID estável do arquivo no Drive. |
| `name` | Nome devolvido pela API. |
| `mimeType` | Tipo MIME; pode ser genérico e não identificar o formato. |
| `clientFolder` | Pasta direta da raiz usada como contexto de cliente, quando identificada. |
| `path` | Caminho de pastas observado na varredura. |
| `createdTime` | Criação registrada pelo Drive; não necessariamente a data de negócio. |
| `modifiedTime` | Última alteração registrada; não prova aprovação de versão. |
| `webViewLink` | URL original ou derivada do ID, com origem identificada. |
| `version` | Versão de metadados fornecida pela API. |
| `missingFields` | Campos esperados que não vieram preenchidos. |

O inventário também registra data da coleta, raiz, completude, quantidade de pastas, atalhos, erros e fila pendente.

O coletor principal **não incluía `size` no snapshot de 03/11**. Os tamanhos foram levantados por uma rotina complementar em 04/11; não se deve presumir que uma nova execução do coletor principal repetirá essa medição.

## 10. Identidade: cliente, CNPJ, filial e alias

Identidade é uma relação entre registros de origem, não apenas um rótulo na interface.

Princípios utilizados:

- Preservar IDs, CNPJs e nomes originais.
- Comparar nomes normalizados e apelidos documentados.
- Usar CNPJ e referências explícitas entre Triskelion e TiFlux como evidência adicional.
- Separar correspondência cadastral, sugestão lexical e decisão humana.
- Permitir vínculo operacional de CNPJs divergentes quando houver evidência ou aceite identificável; divergência sozinha não prova filial ou troca de nome.
- Agrupar por raiz de CNPJ para análise operacional quando o critério for explícito; isso não é prova de grupo societário.
- Não criar aliases no sistema de origem só porque uma sugestão apareceu no relatório.

Exemplos conferidos:

- **AGR / Ecoagro:** cadastros relacionados pelo mesmo CNPJ completo; Ecoagro adotado como nome preferencial no consolidado local, preservando a origem.
- **3 Corações / Três Corações:** variante de nome conferida por evidência cadastral.
- **PORTALESCUDO / Sistema Escudo:** registros relacionados por CNPJ; seus nomes originais continuam rastreáveis.
- **Mub.Akquinet / Mub.one:** variante de termos e referências TiFlux com CNPJ comum, conforme relatório de conferência.
- **4bus:** cadastro TiFlux identificado no levantamento, mas sem cadastro destino Triskelion confirmado para gravar alias.

Uma lista composta de nomes no mapa histórico não significa que cada nome esteja automaticamente configurado como alias individual no mecanismo de busca. A busca usa as regras efetivamente implementadas em `document_search.py`.

## 11. Resultados e denominadores corretos

### 11.1 Inventário documental de 03/11

| Indicador | Resultado |
|---|---:|
| Arquivos únicos | 1.500 |
| Pastas percorridas | 641 |
| Atalhos não seguidos | 9 |
| Arquivos no recorte histórico associado à base | 558 |
| Percentual do inventário nesse recorte | 37,20% |
| Chaves históricas de associação identificadas | 47 |

### 11.2 Por que “47 clientes” precisou de explicação

Os 47 eram **chaves históricas do mapa de pastas**. Uma dessas chaves representava ICONDEV, PORTALESCUDO e Sistema Escudo. Expandindo os nomes associados, o recorte continha 49 entradas da base e 48 grupos operacionais.

Na conferência complementar, nove pastas apresentaram evidência de vínculo. Duas já correspondiam a clientes representados por outras pastas; portanto, acrescentaram sete entradas novas, sem repetir essas duas.

| Recorte | Entradas da base com arquivos | Grupos operacionais com arquivos | Arquivos únicos associados |
|---|---:|---:|---:|
| Mapa histórico expandido | 49 | 48 | 558 |
| Relatório complementar com evidências de 04/11 | 56 | 55 | 609 |

Denominadores do relatório complementar:

- **56 / 205 entradas = 27,32%.**
- **55 / 194 grupos operacionais = 28,35%.**

Os 194 são o agrupamento operacional das 205 entradas pela regra documentada, incluindo raiz de CNPJ quando identificada de forma unívoca. Não são uma validação jurídica do número de empresas.

Assim, “55 grupos, aproximadamente 28%” é utilizável com esse critério e denominador. Não equivale a 55 contratos atuais, nem a 55/205.

### 11.3 Relatórios não reescrevem automaticamente o portal

A conferência de 04/11 produziu uma camada derivada de relatório. Ela **não sobrescreveu automaticamente** `folder_associations.json`, o inventário ou todos os indicadores exibidos no portal/MCP.

É possível que a interface continue mostrando o recorte histórico de 558 arquivos e 47 chaves enquanto o relatório complementar mostra 609 arquivos e 55 grupos. Esses números representam regras/recortes diferentes, não devem ser tratados como a mesma métrica atualizada em todos os lugares.

Para consolidar a revisão no produto, falta promover os vínculos aprovados ao mapa canônico, recalcular indicadores, testar a busca e registrar uma versão coerente das fontes.

## 12. Temas e classificação documental

O trabalho separa duas dimensões:

- **Formato:** PDF, Word, PowerPoint, Google Docs, planilha, imagem etc.
- **Tema:** kickoff, assessment, projeto, relatório, migração, segurança, FinOps, GMUD, backup, encerramento, procedimento etc.

Um MIME genérico não significa que o arquivo não tenha conteúdo. Um nome sem tema reconhecido não significa que o documento não tenha assunto.

A classificação inicial aplica expressões lexicais ao título. Temas podem se sobrepor; suas porcentagens não precisam somar 100%.

No inventário inteiro de 1.500 arquivos, o levantamento de títulos encontrou 814 sem tema reconhecido. O relatório de formatos apontou 419 arquivos com formato não identificado por MIME genérico.

### Melhoria com nomes de subpastas

Mantendo o mesmo conjunto histórico de 558 arquivos:

| Método | Sem tema | Percentual dos 558 |
|---|---:|---:|
| Apenas título | 190 | 34,05% |
| Título; se não houver tema, usar subpastas | 151 | 27,06% |

A segunda regra deu contexto a 39 arquivos. Ela exclui o nome da pasta do cliente e registra a origem como **“inferido da subpasta; conteúdo não lido”**.

Essa melhoria não equivale à leitura semântica do documento. Uma subpasta pode conter conteúdos mistos. Não comparar esses 151 com o novo conjunto de 609 sem recalcular o denominador.

## 13. Volumetria: tamanho no Drive e cenário de exportação

Coleta complementar de 04/11, por ID, sem alterar arquivos.

| Medida | Resultado | Método |
|---|---:|---|
| Bytes medidos de 1.499 arquivos | 2.773.990.967 | Campo `size` da API. |
| Estimativa de um Sheets sem size | 10.180 bytes | Mediana dos outros 121 Sheets com tamanho disponível. |
| Total estimado dos 1.500 arquivos | **2,774001147 GB** | Medição + uma imputação explícita. |
| Equivalente em GiB | 2,583489890 GiB | Conversão binária. |
| Cenário alternativo de exportação | **1,502891589 GB estimados** | Arquivos comuns originais + projeção PDF de Docs/Slides/Sheets + dois Forms no tamanho Drive. |

Unidades: `1 GB = 1.000.000.000 bytes`; `1 GiB = 1.073.741.824 bytes`.

A API atual também retornou `size` para arquivos Google Workspace. A hipótese anterior de que seria necessário estimar todos os nativos não se confirmou no levantamento.

### Amostra de exportação

- População: 603 arquivos Google Docs, Slides e Sheets.
- Amostra: 30 IDs por tipo, 90 arquivos no total.
- Seleção: ordenação pseudoaleatória reproduzível por SHA-256 com salt fixo, sem usar o tamanho na escolha.
- Projeção por tipo: população × média dos bytes de PDF da amostra.
- Aproximação de intervalo de 95% do cenário: 1,396–1,610 GB, conforme método estatístico documentado.
- Foram medidos 337 PDFs ao longo da investigação, mas somente a amostra aleatória de 90 entrou na média projetada.
- PDFs foram contados e descartados, sem persistência de conteúdo, indexação ou envio a um modelo.
- Dois Forms não foram exportados; o cenário usa seus tamanhos informados pelo Drive.

O levantamento de tamanhos é de 04/11 e não um snapshot atômico: 31 arquivos tinham versão diferente daquela registrada em 03/11.

**GB não determina tokens, páginas OCR, chunks ou custo de resposta.** Essas grandezas ainda precisam ser medidas em um piloto de conteúdo.

## 14. Organização de pastas: fluxo e testes reais

O organizador é um fluxo separado da IA de busca:

```text
Identificar arquivos soltos
→ sugerir destinos
→ exibir plano
→ operador selecionar e aprovar
→ executar alterações autorizadas
→ registrar resultados e links
```

A proposta usa categorias, ano e mês derivados de metadados. A estrutura definitiva precisa de validação com o cliente; não deve ser considerada padrão aprovado apenas porque houve um teste.

### Execuções de 29/10

Horários de São Paulo:

| Pasta | Horário | Arquivos movidos | Pastas criadas |
|---|---|---:|---:|
| Softplan | 13:38 | 9 | 11 |
| 3 Corações | 13:53 | 4 | 10 |
| **Total** | — | **13** | **21** |

**Correção da interpretação histórica:** o plano do organizador abrangia a raiz, mas os nove movimentos efetivamente executados ocorreram dentro de Softplan. Arquivos planejados na raiz e não selecionados não foram movidos. A auditoria usa `result.moved` e `result.created`, não todos os itens planejados.

Não há evidência de que essas operações tenham ocorrido em cópias isoladas de teste. Elas ocorreram nas pastas reais abaixo de Clientes - Documentação Técnica.

### Possibilidade de reversão

Na inspeção de 04/11, os 13 arquivos ainda estavam nos destinos registrados e havia permissões para propor retorno às origens. Isso não é garantia de que o estado continue igual depois da inspeção, nem prova de rollback já executado/testado em escrita.

Plano proposto:

1. Avisar o cliente e aprovar lista e janela.
2. Preservar o histórico.
3. Revalidar pais atuais, versões, permissões, lixeira e colisões de nomes.
4. Retornar cada arquivo para o ID de pasta original, sem sobrescrever conteúdo.
5. Validar individualmente e interromper diante de divergência.
6. Só depois considerar lixeira reversível para pastas criadas que estejam comprovadamente vazias, de baixo para cima e com aprovação específica.

**Nenhuma reversão ou exclusão foi executada no fechamento.** A lista completa e os links estão em `04_auditoria_nomes_suporte_custos.xlsx`.

## 15. Agente Documenta Works no Kiro

Identificador: `documenta-works`.

O perfil utiliza um MCP local dedicado, por stdio, com três ferramentas de leitura:

| Ferramenta | Função |
|---|---|
| `find_documents` | Buscar por cliente, tema e palavras nos metadados; resultado limitado. |
| `list_clients` | Ajudar a localizar nomes de pastas presentes no inventário. |
| `inventory_status` | Informar data, idade, volume, escopo e limites do snapshot. |

### Fluxo de uma pergunta

```text
“Onde encontro o kickoff da Softplan?”
→ modelo interpreta a solicitação
→ chama find_documents
→ Python consulta o inventário local
→ ferramenta devolve resultados selecionados
→ modelo apresenta nomes, links, caminhos e datas
```

A busca não depende de o dashboard estar rodando. O inventário precisa existir, mas a API Drive não precisa ser consultada novamente para pesquisar o snapshot.

O perfil restringe ferramentas ao MCP dedicado; não habilita shell genérico, movimentação ou leitura de credenciais. MCPs globais não são automaticamente herdados por esse perfil.

### Limites do agente atual

- Busca lexical sobre metadados, não embeddings ou leitura de conteúdo.
- Não comprova vigência contratual.
- Não verifica ACL atual no Drive antes de mostrar um resultado do snapshot.
- URLs continuam sujeitas à permissão do usuário no Drive.
- Nome aproximado exige confirmação; não deve virar alias permanente só por uma conversa.
- O modelo pode receber a pergunta e metadados selecionados, como nomes, títulos, URLs e datas. **Busca local não significa geração offline.**
- Não usar o perfil atual como serviço multiusuário sem autenticação e autorização próprias.

### Descoberta do perfil e erro de fallback

Houve relatos de `agent "documenta-works" not found, using "kiro_default"`. O inicializador do projeto reinstala os perfis local/global, valida a configuração e verifica a descoberta antes de abrir o chat. Em falha, interrompe a inicialização.

As seis falhas MCP antigas mostradas no agente padrão não foram diagnosticadas individualmente. Não confundir perfil dedicado reconhecido com todos os MCPs globais corrigidos.

O perfil foi preparado para engine v2; não houve validação de migração para v3 neste trabalho.

Referência: [Manual do agente no Kiro](agente-documenta-works-kiro.md). Alguns trechos históricos desse manual antecedem as capturas posteriores do solicitante; distinguir validação local do código de demonstrações do modelo enviadas pelo usuário.

## 16. RAG futuro: buscar informação no conteúdo

RAG é o fluxo de recuperar evidências relevantes antes de gerar a resposta.

```mermaid
flowchart LR
    D[Documentos autorizados] --> E[Extração de texto]
    E --> C[Trechos com origem e permissões]
    C --> L[Índice lexical]
    C --> V[Embeddings e índice vetorial]
    U[Pergunta do usuário autenticado] --> F[Filtros e autorização]
    F --> L
    F --> V
    L --> R[Resultados combinados]
    V --> R
    R --> A[Modelo responde com trechos e fontes]
```

Princípios da proposta:

- Pastas ajudam pessoas; metadados e índices permitem busca transversal.
- Um documento pode ter vários assuntos sem ser duplicado em várias pastas.
- Campos exatos — IDs, CNPJ, datas e status — devem ser filtros ou consultas estruturadas.
- Busca lexical atende termos, números e expressões exatas; vetorial atende similaridade conceitual.
- Trechos precisam carregar ID do arquivo, URL, versão, data de sincronização e autorização.
- Atualização deve usar IDs/versões/hashes quando implementados; excluir/revogar precisa afetar índice e cache.
- Acesso deve ser filtrado antes de recuperar trechos e conferido antes de responder; política de acesso desconhecida deve bloquear a recuperação.
- Medir qualidade, fidelidade das fontes, recusa sem evidência, custo e latência.

**Nem toda busca de dados precisa de RAG:** perguntas sobre um cadastro ou contrato atual devem usar ferramentas de consulta à API autorizada quando essa for a fonte de verdade. RAG é apropriado para o conteúdo documental; não deve substituir uma consulta estruturada de vigência por inferência do modelo.

## 17. Opções de arquitetura

São três formas de entregar a busca, apoiadas por um pipeline de preparação.

| Opção | Como atende à pergunta | Ganho | Trabalho e decisões necessários |
|---|---|---|---|
| Agente local supervisionado | Ferramentas locais e, futuramente, recuperação de conteúdo autorizada | Aproveita a demonstração e o ambiente local | Máquina, cofre, atualização, escopo do modelo e revisão humana. |
| Site com IA na AWS | Site autenticado → API → recuperação autorizada → Bedrock → resposta com fontes | Acesso compartilhado e controle da experiência | SSO, ACL, ingestão, índice, observabilidade e operação. |
| Amazon Quick | Workspace gerenciado e conector Drive | Reduzir parte do desenvolvimento de interface/integração | Plano, região, identidades, ACL, formatos, limites e licença. |
| Pipeline AWS sob demanda | ECS Fargate coleta/trata e gera catálogo ou prepara conteúdo | Processamento sem servidor permanentemente ligado | É apoio; isoladamente não entrega uma IA que responde perguntas. |

### Exemplo AWS proposto

```text
Ingestão:
Drive/APIs autorizadas → container Fargate → S3 privado
→ extração/trechos → Titan Embeddings → S3 Vectors

Consulta:
site + SSO → API Gateway/Lambda
→ ferramenta de API para dados estruturados OU recuperação documental
→ filtros/ACL e conferência de acesso → Bedrock → resposta com fontes
```

S3 Vectors é uma opção vetorial, não um motor lexical completo. Para o pequeno piloto, um catálogo lexical pode complementar a recuperação. A qualidade deve decidir se um mecanismo híbrido mais completo é necessário.

O conector Drive do Quick tem suporte documentado a ACL e verificação de acesso na consulta. Isso não comprova que esteja configurado no ambiente e não concede acesso aos contratos TiFlux.

## 18. Custos: observado, referência e estimativa

### 18.1 Consumo observado do Kiro

| Demonstração | Créditos exibidos | Tempo |
|---|---:|---:|
| Sem agente dedicado, 3 Corações | 1,58 | 47 s |
| Com agente, Cervello | 0,22 | 14 s |
| Com agente, nome ambíguo | 0,02 | 8 s |
| Após confirmação do nome | 0,00 | 4 s |

A soma dos valores exibidos é 1,82 créditos. Isso **não é o consumo total do projeto**, não separa plano de adicionais e não garante gratuidade quando aparece 0,00. Consultas, contextos e condições diferentes não sustentam uma economia percentual controlada.

O usuário informou Kiro Pro da empresa. A referência pública consultada em 06/11 distingue Pro individual de modelos corporativos com pooling. Confirmar contrato legado/pooling, usuários e extrato antes de atribuir custo efetivamente faturado.

### 18.2 Modelo preliminar de infraestrutura

Valores em USD, região hipotética `us-east-1`, preços consultados em 06/11. Nenhuma conta ou fatura AWS do cliente foi consultada para o modelo.

| Cenário | Valor modelado | Condições |
|---|---:|---|
| Pipeline AWS sob demanda | Aproximadamente US$21/ano; envelope US$20–60 | Duas cargas de 4h, 1 vCPU/2 GiB; 3 GiB S3 e três segredos retidos por 12 meses. Não é uma IA completa. |
| Portal RAG AWS | Aproximadamente US$30/ano; envelope US$30–100 | 6.000 perguntas/ano, modelo barato, duas ingestões, 20 milhões de tokens de embedding hipotéticos e IdP existente. |
| Quick Professional organizacional | US$350/mês ou US$4.200/ano | Conta nova: US$250/mês + cinco usuários de US$20/mês; adicionais à parte. |
| Agente local | US$0 de infraestrutura AWS no desenho local | Licença, máquina, operação e eventuais créditos do modelo são custos separados. |

Os envelopes são provisões de planejamento, não intervalos estatísticos ou cotações. Estão fora: implantação/manutenção humana, OCR, transcrição, NAT/endpoints privados, WAF, chave dedicada, novas licenças de identidade, domínio, impostos e serviços adicionais exigidos pela TI.

Parar o processamento não elimina retenção, segredos ou assinatura. Duas campanhas por ano não implicam dois meses de cobrança em todo serviço. O cenário de Quick por dois meses exige confirmar contratação, cancelamento, retenção e reativação.

A memória de cálculo contém fórmulas, unidades, fontes, hipóteses e custos persistentes. **Não estimar tokens diretamente a partir de GB.**

## 19. Contratos de suporte e bloqueio TiFlux

Última evidência preservada: `GET /api/v2/contracts` retornou HTTP 403 em 04/11.

O Triskelion consultado expõe monitoramento e FinOps, mas não um campo específico que permita confirmar toda a população de contratos de suporte. Foram consultados 432 cadastros e 1.860 contas nesse levantamento; são registros, não contratos ativos únicos.

Quatorze documentos mencionam suporte/MSP no título. Três estavam fora da associação histórica: um kickoff Prover, um kickoff Mestry na pasta IAVA Software e um runbook V Lab. São indícios para investigação, não prova de contrato vigente.

Perguntas para o administrador/cliente:

1. Qual perfil/escopo de leitura libera contratos para a integração?
2. O bloqueio é da credencial, tenant ou módulo?
3. Quais campos identificam cliente, tipo de serviço, status, início, fim e cancelamento?
4. Qual é a regra oficial de contrato ativo?
5. Podemos validar a consulta com um caso de suporte conhecido?
6. Se a API não puder ser liberada, qual exportação oficial substitui a consulta?

Não há autorização implícita para elevar a integração a administrador nem para gravar dados contratuais. O objetivo dessa pendência é acesso mínimo de leitura.

## 20. Estrutura do projeto e arquivos principais

```text
smart-folder-local-only/
├── README.md                         # documentação herdada do Smart Folder ACP
├── LOCAL-ONLY.md                     # contexto do fork restrito à máquina
├── run-dashboard.sh                  # portal consolidado
├── run-organizer.sh                  # organizador independente
├── run-documenta-works.sh             # inicialização e verificação do agente
├── scan_inventory.py                 # varredura recursiva de metadados
├── config/kiro/                      # perfil e instruções canônicas do agente
├── .kiro/agents/                     # perfil do workspace
├── src/smart_folder/
│   ├── dashboard.py                  # HTTP local, estado e endpoints
│   ├── client_sources.py             # adaptadores das fontes e OAuth
│   ├── client_registry.py            # reconciliação cadastral
│   ├── link_decisions.py             # decisões humanas persistidas
│   ├── drive_organizer.py            # plano e execução aprovada
│   ├── organizer_web.py              # interface do organizador independente
│   ├── document_search.py            # busca de metadados e cache
│   ├── analytics_panel.py            # indicadores do portal
│   ├── dashboard_static/             # HTML, CSS e JS da aplicação
│   └── panel_data/                   # inventário e mapas locais
├── tools/                            # MCP, coletores e geradores de entregas
├── reports/                          # evidências e exportações datadas
├── docs/                             # apresentações, manuais e este documento
└── tests/                            # testes de integrações, busca e organização
```

O projeto original está em `/home/davidwp/smart-folder-acp`. O fork não foi publicado como repositório remoto neste trabalho e reutiliza runtimes do ambiente original. Caminhos absolutos e dependências precisam ser revistos para portabilidade.

Históricos e decisões compartilhados pelo ambiente:

- `~/.local/share/smart-folder/link-decisions.json`.
- `~/.local/share/smart-folder/drive-runs/`.
- `~/.local/share/smart-folder/organizer-runs/`.

Não confundir esses arquivos com credenciais.

## 21. Como operar localmente

### Iniciar o portal

```bash
cd /home/davidwp/smart-folder-local-only
./run-dashboard.sh --port 8886
```

Abrir `http://localhost:8886`. O inicializador possui porta padrão 8876; o argumento acima explicita a porta usada nas demonstrações. O endereço do servidor é loopback.

### Iniciar o organizador independente

```bash
cd /home/davidwp/smart-folder-local-only
./run-organizer.sh
```

Porta padrão do inicializador: 8878. Usar o organizador para inspecionar e preparar planos não autoriza executar alterações sem a revisão correspondente.

### Verificar a configuração do agente, sem abrir modelo

```bash
bash /home/davidwp/smart-folder-local-only/run-documenta-works.sh --check
```

Essa verificação não inicia uma conversa de modelo, mas **instala/reinstala perfis de workspace e globais** e executa validações do Kiro CLI.

### Abrir o agente

```bash
bash /home/davidwp/smart-folder-local-only/run-documenta-works.sh
```

O uso do modelo pode consumir créditos e enviar a pergunta/metadados selecionados ao serviço, conforme a configuração aprovada.

### Renovar o inventário

```bash
cd /home/davidwp/smart-folder-local-only
PYTHONPATH=src /home/davidwp/smart-folder-acp/.venv/bin/python scan_inventory.py
```

A rotina consulta o Drive em leitura e substitui o inventário local. Não move arquivos, mas muda o snapshot usado por indicadores e busca. Preservar evidências necessárias e conferir `complete`, erros, pendências e data ao final.

Os scripts de fechamento em `tools/` contêm datas, amostras e validações específicas do levantamento. Não são um scheduler de produção nem devem ser executados em massa sem revisar entradas e destino.

### Runtimes usados

- Portal e organizador: Python do ambiente `/home/davidwp/smart-folder-acp/.venv/`.
- MCP do agente: Python com SDK MCP em `/home/davidwp/.local/share/obsidian-rag/.venv/`.
- Geração das planilhas: `openpyxl` no Python disponível no ambiente.
- Verificação visual/PDF: Chromium via Playwright local.

A existência histórica desses runtimes não garante que estejam presentes em outra máquina ou após mudança de ambiente.

## 22. Entregáveis para consulta

| Entrega | Caminho |
|---|---|
| Apresentação da Etapa 1 e continuidade | [HTML](apresentacao-entregas-david.html) · [PDF](apresentacao-entregas-david.pdf) |
| Apresentação para TI, focada em IA de busca | [HTML](apresentacao-ti-arquiteturas-custos.html) · [PDF](apresentacao-ti-arquiteturas-custos.pdf) |
| Roteiro da apresentação para TI | [Markdown](apresentacao-ti-arquiteturas-custos-roteiro.md) |
| Clientes, documentos e indicadores iniciais | [Excel](../reports/planilhas-yasmin-2026-11-04/01_clientes_documentos_indicadores.xlsx) |
| Apelidos e revisão inicial | [Excel](../reports/planilhas-yasmin-2026-11-04/02_apelidos_triskelion_revisao.xlsx) |
| Volumetria e temas revisados | [Excel](../reports/fechamento-2026-11-04/03_volumetria_temas_revisados.xlsx) |
| Movimentos, nomes, suporte e custos | [Excel](../reports/fechamento-2026-11-04/04_auditoria_nomes_suporte_custos.xlsx) |
| Relatório complementar | [Markdown](../reports/fechamento-2026-11-04/relatorio-fechamento.md) |
| Pacote de fechamento | [ZIP](../reports/fechamento-2026-11-04/fechamento-documenta-works-2026-11-04.zip) |
| Memória de custos das arquiteturas | [Excel](../reports/arquiteturas-ti-2026-11-06/memoria-calculo.xlsx) · [JSON](../reports/arquiteturas-ti-2026-11-06/memoria-calculo.json) |
| Pacote da apresentação para TI | [ZIP](../reports/arquiteturas-ti-2026-11-06/apresentacao-ti-arquiteturas-custos.zip) |

As planilhas iniciais mantêm o recorte anterior; os arquivos de fechamento contêm a investigação complementar. Não apresentar todos como se tivessem a mesma data, regra e completude.

## 23. Validações realizadas e seus limites

Há evidências de:

- Testes de reconciliação, decisões, busca, paginação, falhas e proteções HTTP.
- Busca por cliente inexistente sem devolver documentos de outro cliente.
- Validação do perfil do Kiro, descoberta do agente e protocolo MCP local.
- Capturas do solicitante com respostas e créditos de consultas reais.
- Auditoria de 13 movimentos e 21 pastas criadas, por IDs e estado observado.
- Conciliação de 1.500 IDs, tamanhos, formatos, amostras e totais exportados.
- Planilhas reabertas, textos sem fórmulas injetadas e integridade dos pacotes/hashes.
- Slides verificados em desktop/mobile, tela cheia e PDF com 17 páginas na versão para TI.

Isso não equivale a teste de segurança independente, benchmark de latência, validação jurídica de grupos empresariais, confirmação de contratos ou homologação de produção.

Não foram reexecutados testes, consultas de APIs ou sessões de modelo apenas para escrever este Markdown; ele referencia as evidências de cada entrega.

### Evolução aprovada: instalação guiada do agente

Em 06/11 o solicitante aprovou o caminho de agente e pediu planejar a distribuição por script. O desenho prevê Windows/Linux e, como escolha inicial, cada usuário conectando o próprio Drive e atualizando seu inventário.

- [Arquitetura, fluxo guiado e segurança](superpowers/specs/2026-11-06-instalacao-guiada-documenta-works.md).
- [Plano de implementação em oito etapas](superpowers/plans/2026-11-06-instalador-documenta-works.md).

Os documentos acima registram o desenho original. Após autorização explícita, foram implementados pacote independente, OAuth/cofre, sincronização por contexto, verificação atual de acesso, MCP restrito, assistente e atualizações assinadas. [Estado executado e evidências](instalacao-documenta-works.md): testes com dados sintéticos e instalação de componentes em WSL2; aplicativo OAuth corporativo, cofre real e homologação ponta a ponta continuam pendentes. O inicializador agora delega ao produto portátil e não sobrescreve perfis pessoais.

## 24. Pendências e próximos passos

| Frente | Próximo passo | Critério de conclusão |
|---|---|---|
| Fonte contratual | Liberar leitura TiFlux ou obter exportação oficial | Contrato conhecido consultável, com serviço, vigência e cliente identificados. |
| Identidade | Rever casos ainda ambíguos e escolher IDs de destino | Evidência e decisão registradas sem duplicar clientes ou cadastrar alias no registro errado. |
| Mapa canônico | Promover revisão aprovada aos dados usados pelo produto | Portal, agente e relatórios com mesma versão/critério quando comparáveis. |
| Cobrança Kiro | Obter extrato e identificar plano/pooling | Separar consumo, licença e adicionais efetivamente cobrados. |
| Testes de organização | Alinhar com cliente se deseja reversão | Lista e janela aprovadas; revalidação imediata antes de qualquer ação. |
| Estrutura de pastas | Validar convenção operacional | Estrutura aceita, sem tratá-la como substituta do índice de busca. |
| IA de conteúdo | Autorizar amostra e extração | Perguntas de referência, fontes permitidas e autorização por usuário definidas. |
| Arquitetura TI | Escolher agente, site AWS ou Quick | Região, identidade, rede, owner e orçamento do piloto acordados. |
| Operação | Definir frequência, revogação e monitoramento | Atualização rastreável, falhas visíveis e processo de desligamento/limpeza. |
| Encerramento da Etapa 1 | Apresentar evidências e obter aceite | Responsável valida escopo, entregáveis e pendências explicitadas. |

## 25. Referências técnicas

### Implementação e evidências locais

- [Manual do agente](agente-documenta-works-kiro.md).
- [Escopo do inventário](escopo-inventario-fase-1.md).
- [Pastas, metadados e busca híbrida](organizacao-pastas-metadados-rag.md).
- `src/smart_folder/dashboard.py`, `client_sources.py`, `client_registry.py`, `link_decisions.py`, `document_search.py`, `analytics_panel.py` e `drive_organizer.py`.
- `reports/fechamento-2026-11-04/resumo-validado.json`, `volumetria-coleta.json`, `auditoria-movimentos.json`, `triskelion-escopo-suporte.json` e `tiflux-contratos-permissao.json`.
- `reports/arquiteturas-ti-2026-11-06/memoria-calculo.json` e catálogos públicos preservados.

### Documentação pública usada nas propostas

- [Google Drive — metadados e size](https://developers.google.com/workspace/drive/api/reference/rest/v3/files).
- [Google Drive — exportação](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export).
- [Amazon Bedrock — preços](https://aws.amazon.com/bedrock/pricing/).
- [Amazon S3 — preços](https://aws.amazon.com/s3/pricing/).
- [AWS Fargate — preços](https://aws.amazon.com/fargate/pricing/).
- [AWS Secrets Manager — preços](https://aws.amazon.com/secrets-manager/pricing/).
- [Amazon Quick — preços](https://aws.amazon.com/quick/pricing/).
- [Amazon Quick — ACL do Google Drive](https://docs.aws.amazon.com/quick/latest/userguide/google-drive-kb-acl.html).
- [Kiro — preços e modelos de assinatura](https://kiro.dev/pricing/).

Os links são referências verificadas nos trabalhos de 04 e 06/11. Valores devem ser novamente conferidos ao fechar uma contratação. Nenhuma recomendação neste documento autoriza implantar recursos, elevar permissões, cadastrar aliases ou mover/excluir documentos.
