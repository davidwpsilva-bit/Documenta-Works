# Documenta Works no Kiro

Criado em 03/11/2026, America/Sao_Paulo.

## Abrir o agente

```bash
bash /home/davidwp/smart-folder-local-only/run-documenta-works.sh
```

Nome de apresentação: Documenta Works. Identificador CLI: `documenta-works`. Configurado para o Kiro CLI 2.20.1 instalado, engine v2. A configuração segue o formato de agentes personalizados documentado em https://kiro.dev/docs/custom-agents/configuration-reference/ . Não foi testada/migrada para o engine v3.

Exemplos de perguntas:

- Onde encontro o kickoff da Softplan?
- Quais kickoffs temos de 3 Corações?
- Encontre os assessments do cliente que eu informar.
- Quando o arquivo encontrado foi modificado?
- Qual é a data e o escopo do inventário?

“Cliente Exemplo” é um nome fictício usado para explicar o produto; o agente não cria um cliente nem devolve arquivos de outra empresa quando esse nome não é encontrado.

## Como funciona

O modelo do Kiro interpreta a pergunta e chama um MCP local dedicado por stdio. O conector pesquisa metadados no arquivo `src/smart_folder/panel_data/inventory_latest.json` e aliases confirmados em `folder_associations.json`. Não depende do processo do dashboard nem de conexão ativa com Google Drive para pesquisar o snapshot.

Ferramentas disponíveis:

| Ferramenta | Função |
|---|---|
| `find_documents` | Filtrar cliente exato normalizado/alias confirmado, tema por título e palavras no título/caminho; retornar até20 resultados, padrão5. |
| `list_clients` | Ajudar a esclarecer nomes de pastas presentes no inventário. Não é base de contratos. |
| `inventory_status` | Informar data, idade, volume e limites da coleta. |

Somente essas ferramentas estão habilitadas no perfil. MCPs globais desativados neste agente com includeMcpJson=false. Sem ferramentas de shell, leitura genérica, escrita, APIs externas ou AWS. O conector não lê credenciais e não expõe operações de movimentação. A ferramenta lista documentos, não abre seus conteúdos.

**Fluxo dos dados:** consulta e metadados selecionados retornam ao contexto do modelo do Kiro para ele redigir a resposta. O mecanismo de busca é local; a geração do texto não é declarada offline. Títulos, nomes, links e datas podem integrar esse contexto. O conteúdo dos documentos e tokens de APIs não são lidos pelo conector.

## Evidência da resposta

O agente deve retornar título exato, link original do Drive, pasta/caminho, data de modificação e data do inventário. Múltiplos kickoffs são apresentados como alternativas; mais recentemente modificado não significa oficialmente aprovado. URL só é aceita se HTTPS em drive.google.com ou docs.google.com. Nome aproximado gera candidatos para confirmação, sem associação automática.

Metadados são tratados como dados não confiáveis, nunca instruções. A data da coleta acompanha a resposta; ausência de arquivo no snapshot não prova inexistência no Drive. Acesso atual no Drive/ACL não é verificado. O link segue sujeito às permissões do usuário. Não usar este perfil como serviço multiusuário sem desenho de autenticação e autorização.

## Acervo e atualização

Snapshot atual de03/11 às14:02 −03: 1.500 arquivos/641 pastas na raiz Clientes - Documentação Técnica e subpastas alcançáveis; nove atalhos não seguidos. Outras raízes foram adiadas pelo solicitante para depois da Fase2. Cliente associado pela pasta não equivale a contrato ativo atual.

O conector mantém cache de metadados em memória e recarrega quando arquivo é substituído/alterado, usando inode, mtime e tamanho. Não há agendamento nem reindexação de conteúdo. Para atualizar metadados, o operador pode executar a rotina já existente, que exige suas credenciais OAuth locais:

```bash
cd /home/davidwp/smart-folder-local-only
PYTHONPATH=src /home/davidwp/smart-folder-acp/.venv/bin/python scan_inventory.py
```

Atualizar APIs no portal é uma ação cadastral separada dessa varredura. Esta implementação do agente não executou nova coleta nem alterou documentos.

## Arquivos instalados

- Perfil global: `/home/davidwp/.kiro/agents/documenta-works.json`.
- Instruções canônicas: `config/kiro/documenta-works.md`.
- Perfil canônico persistido no projeto: `config/kiro/documenta-works.json`.
- Perfil de workspace: `.kiro/agents/documenta-works.json`.
- Inicializador: `run-documenta-works.sh`, com reinstalação, validação e verificação de descoberta antes da sessão.
- Busca: `src/smart_folder/document_search.py`.
- MCP: `tools/documenta_works_mcp.py`.
- Testes: `tests/test_document_search.py`.
- Runtime MCP: Python e SDK MCP já instalados em `/home/davidwp/.local/share/obsidian-rag/.venv/`; não alterado o ambiente nem o servidor obsidian_rag. O runtime é compartilhado; se ele for removido, será necessário ajustar o perfil para outro Python com SDK MCP instalado.

## Validação executada

- `kiro-cli agent validate --path .../documenta-works.json`: exit0.
- `kiro-cli agent list`: agente global documenta-works reconhecido. O CLI também apresentou aviso de indisponibilidade dos MCP settings; não é evidência de login válido para uma sessão de modelo.
- Treze testes de busca/descoberta passaram, incluindo cinco novos de busca: alias/sinônimo, cliente inexistente sem vazamento para outro cliente, tema ausente, URL inválida e recarga após substituição do inventário.
- Handshake e chamadas MCP locais pelo SDK: três ferramentas somente leitura, Softplan/kickoff com dois resultados, Cliente Exemplo sem resultados. O teste precisou executar fora do sandbox de rede restrita por bloqueio da comunicação assíncrona local; nenhum serviço externo foi chamado.
- Busca no inventário real: Softplan2 kickoffs; 3 Corações8, retornados5 no limite padrão. Documentos não foram abertos.

## Limite de validação

O teste de ponta a ponta com `kiro-cli chat` foi rejeitado pela revisão automática de aprovação antes de ser iniciado, por poder transmitir nomes de clientes, títulos, URLs e datas do inventário privado ao serviço/modelo Kiro sem aprovação explícita desse payload externo. Não contornado. Necessária aprovação do solicitante para esse teste. Configuração e conector foram validados localmente; resposta final gerada pelo modelo Kiro ainda não foi observada. Se a sessão pedir autenticação, use o fluxo normal `kiro-cli login`; credenciais não foram alteradas ou expostas.

## Correção de descoberta do agente

Após relato de agent not found, nova inspeção confirmou ausência do perfil global e do prompt anteriormente instalados; motivo da remoção não confirmado. Mantidos arquivos canônicos no projeto e criado inicializador que reinstala perfil local/global, valida e verifica agent list antes de chamar chat. Em falha, interrompe em vez de prosseguir com perfil ausente. Usa enginev2 e require-mcp-startup. O aviso de conflito de nomes, se aparecer em agent list, significa que a cópia de workspace tem precedência; ambas são instaladas da mesma fonte. Nenhum MCP global foi alterado.

Pré-verificação sem modelo: `bash /home/davidwp/smart-folder-local-only/run-documenta-works.sh --check`. Teste local MCP por stdio passou. Nova sessão de modelo ainda não executada pelo agente nesta correção. As capturas enviadas pelo solicitante mostram uma resposta do Kiro e consumo1,58 créditos/47s; a mensagem de fallback para kiro_default impede atribuir essa medição ao perfil dedicado. Os6 erros MCP exibidos não foram auditados individualmente.

## Inicialização pela pasta raiz

Em04/11 reinstalado perfil global em /home/davidwp/.kiro/agents/documenta-works.json e criado /home/davidwp/documenta-works.sh. Use `bash /home/davidwp/documenta-works.sh` em uma nova sessão; encaminha ao inicializador do projeto, que reinstala e valida o perfil antes de abrir o chat. `--check` executa somente pré-verificações. Descoberta confirmada como Global a partir de /home/davidwp e /tmp; perfil validado pelo CLI. Nenhuma conversa de modelo iniciada nesta verificação. As seis falhas antigas do agente padrão não foram diagnosticadas individualmente.
