# Documenta Works — arquitetura da instalação guiada

> Registro original de desenho. Implementação autorizada posteriormente: veja [estado executado, testes e bloqueios](../../instalacao-documenta-works.md). Checklists abaixo preservam o planejamento histórico, não substituem a matriz de validação real.

Data: 06/11/2026 · America/Sao_Paulo.
Estado: proposta técnica para revisão; instalador ainda não implementado.

## 1. Decisões do solicitante

- O caminho aprovado para o produto é o agente de busca.
- A instalação deve ser executada por script e guiar o usuário.
- Cobrir Windows e Linux. “Ambos” foi interpretado como essas duas famílias; WSL é uma rota Windows adicional.
- Cada usuário conecta seu próprio Google Drive e atualiza seu inventário. A alternativa foi escolhida como ponto de partida, sujeita à verificação no piloto.

Proposta técnica: assistente de terminal em português, com navegador para autenticação e comandos simples para o uso posterior. Não exige que o usuário edite JSON, descubra caminhos Python ou compartilhe senhas.

## 2. Objetivo e limite do primeiro instalador

**Entregar:** uma instalação por usuário capaz de autenticar o próprio Drive, inventariar uma raiz escolhida, instalar o perfil correto do Kiro e localizar documentos com fontes.

O MVP distribui a busca de metadados já demonstrada. Não passa a responder sobre conteúdo somente por ter sido instalado: leitura de documentos/RAG é uma evolução separada, com autorização, extração e avaliação próprias.

Fora do MVP: movimentação/renomeação/exclusão de arquivos, alterações no Triskelion/TiFlux, acesso contratual novo, serviço compartilhado, publicação web, AWS, instalação como administrador e agendamento permanente por padrão.

## 3. O ponto de partida confirmado

Código existente:

- `run-documenta-works.sh`: instala perfis local/global, valida e abre o Kiro.
- `config/kiro/documenta-works.json`: perfil com caminhos absolutos deste ambiente.
- `tools/documenta_works_mcp.py`: MCP por stdio, três ferramentas de leitura.
- `src/smart_folder/document_search.py`: busca no inventário JSON local.
- `scan_inventory.py`: coleta recursiva com credenciais/configuração desta máquina.

Limitações de portabilidade:

1. Runtime MCP aponta para a venv do Obsidian RAG.
2. Prompt e conector apontam para `/home/davidwp/...`.
3. O catálogo usa `panel_data` do repositório.
4. O lançador reinstala perfis ao iniciar, podendo substituir ajustes sem um fluxo específico de atualização.
5. A busca atual não verifica acesso ao Drive em tempo real.
6. O pacote original contém outros produtos e dados; não deve ser distribuído integralmente.

Kiro observado neste ambiente: CLI 2.20.1/engine v2. A referência oficial atual do v3 usa outro modelo de permissões e pode ignorar perfis v2 sem migração. Não copiar o perfil atual para toda versão presumindo compatibilidade.

## 4. Alternativas e escolha recomendada

| Alternativa | Vantagem | Custo/limite |
|---|---|---|
| Scripts separados completos em PowerShell e Bash | Integração direta com cada sistema | Duplica autenticação, validações e suporte. |
| Launchers finos + assistente Python comum | Reaproveita o núcleo, mantém comportamento uniforme | Requer runtime Python e adaptadores pequenos de SO. |
| Container como requisito para todo usuário | Empacota dependências | Docker/virtualização aumenta a barreira no computador corporativo. |

**Recomendação:** launchers finos e assistente comum. A proposta não instala container, portal ou banco remoto.

## 5. Experiência guiada

```text
Pacote aprovado pela TI
  → iniciar Install-DocumentaWorks.ps1 ou install.sh
  → escolher instalação nova / reparar / atualizar
  → checar SO, arquitetura, Python, Kiro, rede e cofre
  → mostrar o que será instalado e onde
  → criar runtime isolado por usuário
  → orientar login do Kiro, se necessário
  → autenticar Google no navegador
  → escolher e validar raiz do Drive
  → criar inventário do usuário
  → gerar e validar perfil/MCP
  → testar localmente, sem chamar modelo
  → mostrar tutorial e oferecer abrir o agente
```

Mock textual da tela:

```text
Documenta Works — instalação guiada

Você vai instalar uma IA para encontrar documentos no seu Drive.
O agente localizará nomes, caminhos, datas e links. Não moverá arquivos.

[1/7] Verificar este computador
[2/7] Preparar os componentes
[3/7] Entrar no Kiro
[4/7] Conectar seu Google Drive
[5/7] Escolher a pasta de trabalho
[6/7] Criar e validar seu inventário
[7/7] Concluir e aprender a usar

Conta Google: usuario@empresa…
Pasta: Documentação Técnica
Acesso: somente leitura
Dados: salvos nesta conta do computador

A pergunta e os resultados selecionados poderão ser enviados ao modelo Kiro.
O teste local não inicia uma conversa nem mede créditos do modelo.

[Continuar] [Voltar] [Cancelar]
```

A conta exibida deve ser a autenticada de fato, mascarada. Os números da coleta são descobertos durante a execução: mostrar “pastas lidas / arquivos encontrados”, sem inventar percentual com denominador desconhecido.

Ao terminar:

```text
Agente instalado e configuração validada.
Inventário: [quantidade real] arquivos · [data e estado reais]

Exemplos:
- Onde encontro o kickoff de [cliente presente no seu inventário]?
- Quais assessments temos para [cliente]?
- Qual é a data da base que você está usando?

Comandos disponíveis:
  documenta-works chat
  documenta-works sync
  documenta-works doctor

[Abrir o agente agora — pode consumir créditos] [Concluir]
```

O exemplo de cliente deve vir da base do usuário ou usar um exemplo sintético rotulado. Não embutir nomes de clientes da instalação de David.

## 6. Plataformas e compatibilidade

| Rota | Tratamento proposto |
|---|---|
| Windows 11 nativo / PowerShell | Rota suportada pela documentação atual do Kiro; homologar o adaptador de versão antes de anunciar suporte do Documenta Works. |
| Windows com WSL/Ubuntu | Rota próxima do piloto atual; executar o runtime no Linux e orientar navegador/callback e cofre do Windows. |
| Linux/Ubuntu nativo | Launcher Bash e runtime Python por usuário. Homologar distribuição, glibc e arquitetura da release. |
| Outras distribuições/ARM64/Windows antigo | Detectar e informar a matriz disponível; não instalar silenciosamente um binário incompatível. |

Matriz da primeira release deve declarar **SO + arquitetura + versão Kiro + engine** efetivamente testados. Homologação dos alvos é critério de entrega, não um fato já estabelecido.

Adaptadores de perfil:

- v2: compatibilidade com o perfil/engine já demonstrado, se ainda permitido pela política da TI.
- v3: template de permissões próprio, baseado na referência atual e testado com CLI real.
- Versão desconhecida: interromper com orientação; não ampliar permissões ou iniciar `kiro_default`.

Não fazer downgrade, migrar o perfil pessoal ou alterar MCPs globais automaticamente para contornar incompatibilidade.

O perfil da release deve desativar herança de MCPs/powers quando o formato oferecer esses controles e permitir somente as três ferramentas de busca/estado: `find_documents`, `list_clients` e `inventory_status`. Não liberar todo um servidor indiscriminadamente, ferramentas builtin ou ferramentas futuras por wildcard. Login e configuração pertencem ao assistente, não a uma ferramenta genérica do modelo.

## 7. Arquitetura do pacote

```mermaid
flowchart TD
    PS[Launcher PowerShell] --> W[Assistente Python]
    SH[Launcher Bash] --> W
    W --> P[Pré-verificação e caminhos por SO]
    W --> R[Runtime privado e release versionada]
    W --> O[OAuth do próprio usuário]
    O --> C[Cofre de credenciais do SO]
    W --> S[Sincronizador por raiz autorizada]
    S --> I[Inventário local do usuário]
    W --> K[Perfil Kiro por versão]
    K --> M[MCP dedicado]
    M --> I
    M --> A[Verificação de acesso atual via Drive]
    M --> U[Resultados autorizados para o modelo]
```

Componentes distribuídos: código de busca, instalador, MCP, templates, configuração OAuth pública de aplicação desktop aprovada e manifesto da release.

**Não distribuir:** tokens, credenciais dos usuários/empresa, chave API compartilhada, inventário real, base de 205 clientes, nomes/aliases de clientes, históricos, screenshots, logs privados ou diretórios `.kiro` pessoais.

O cliente OAuth desktop é um cliente público; sua configuração não substitui autenticação do usuário nem deve ser confundida com um segredo confidencial de servidor. Aprovação da aplicação, consentimento e escopos são responsabilidade definida com a TI.

## 8. Instalação e estado por usuário

Usar diretórios nativos calculados em tempo de execução, sem referências a David:

| Conteúdo | Linux / WSL | Windows nativo |
|---|---|---|
| Configuração | `~/.config/documenta-works/` | `%LOCALAPPDATA%\DocumentaWorks\config\` |
| Releases/runtime | `~/.local/share/documenta-works/releases/` | `%LOCALAPPDATA%\DocumentaWorks\releases\` |
| Dados | `~/.local/share/documenta-works/data/` | `%LOCALAPPDATA%\DocumentaWorks\data\` |
| Logs de diagnóstico | `~/.local/state/documenta-works/` | `%LOCALAPPDATA%\DocumentaWorks\logs\` |
| Perfil Kiro | Escopo do usuário instalado, conforme adaptador Kiro | Escopo do usuário instalado, conforme adaptador Kiro |

Cada identidade Google e raiz formam um contexto separado. Nunca mesclar automaticamente dados de contas pessoais, corporativas ou raízes diferentes.

Linux: diretórios privados e arquivos sensíveis restritos ao usuário. Windows: ACL do usuário, não só uma tradução de `chmod`. Criptografia de disco segue política da TI, sem presumir que está habilitada.

## 9. Autenticação, permissões e cofre

### Kiro

Usar o login oficial e as políticas da empresa. O assistente explica como entrar e verifica o estado permitido pela versão instalada; não captura senha ou exporta tokens do Kiro.

### Google Drive

Aplicação desktop aprovada, navegador do sistema, PKCE, `state`, callback em loopback e porta efêmera. Timeout/cancelamento devem encerrar o callback. Não usar fluxo antigo de copiar código no terminal nem pedir a senha Google.

O escopo proposto para inventariar a raiz existente é leitura (`drive.readonly`), sujeito à aprovação TI/Google. **Esse escopo não é restrito a uma pasta no OAuth**: a limitação à raiz escolhida é aplicada pelo aplicativo. Explicar isso no consentimento e na configuração corporativa.

Não incluir escopos de escrita para o instalador ou para o agente de busca. Outros escopos só em funcionalidade separada e autorizada.

### Armazenamento dos tokens

- Linux com sessão gráfica: Secret Service/keyring aprovado.
- Windows nativo: cofre do Windows/DPAPI vinculado ao usuário.
- WSL: adaptador homologado com cofre/DPAPI do Windows, sem token em argumentos ou saída do terminal; comunicação privada capturada pelo processo. Alternativa: Secret Service aprovado no WSL.
- Sem backend seguro disponível: parar antes de persistir o token e orientar configuração. Não usar fallback silencioso em texto aberto.

A implementação precisa de integração real nos alvos; não basta o import de `keyring` funcionar. Não remover o cofre de outra aplicação.

### Triskelion e TiFlux

O MVP funciona com Drive. Integrações adicionais são opcionais e configuradas apenas com acesso individual/serviço autorizado pela TI. Não embutir chaves de David, não criar uma chave compartilhada para todos e não declarar contratos liberados por concluir a instalação.

## 10. Sincronização do inventário

- Usuário fornece link/ID da raiz; parsear URL/resource key e validar formato e acesso.
- Identificar a conta efetivamente autenticada; aplicar domínio/conta esperados quando houver política corporativa.
- Percorrer somente a raiz aprovada e descendentes; não seguir atalhos para fora do escopo.
- Preservar ID, nome, MIME, caminho, datas, versão, URL, size quando disponível e estado da coleta.
- Não abrir conteúdo no MVP de metadados.
- Tratar 401, 403, 404, 429, paginação, interrupção e limites de execução.
- Gravar coleta candidata separada; promover atomicamente apenas após validação.
- Preservar último snapshot válido quando a nova coleta falhar; coleta parcial fica explicitamente separada.
- Alterar conta/raiz exige novo contexto; não reaproveitar silenciosamente mapa de identidade de outro usuário.

Por padrão, atualização manual pelo comando `sync`. Agendamento só em uma etapa posterior, com opção explícita e política definida. Uma atualização manual não torna o índice permanentemente atual.

## 11. Permissões na busca e dados enviados ao modelo

A cópia do catálogo por usuário não substitui autorização atual. Um arquivo pode ter acesso revogado depois da coleta.

Proposta para a primeira distribuição:

1. Buscar candidatos localmente.
2. Validar os candidatos com as credenciais atuais do próprio usuário, antes de devolver títulos, caminhos ou URLs ao modelo.
3. Omitir arquivo revogado, na lixeira, inacessível ou fora do contexto autorizado.
4. Diante de falha de validação/rede, não transmitir o resultado não validado; explicar a pendência.
5. Não usar a credencial de um curador para conferir acesso de outro usuário.

A checagem de metadados não promete leitura de conteúdo. Essa capacidade adicional precisa de suas próprias verificações.

O MCP distribuído deixa de ser estritamente sem acesso externo se fizer essa validação: suas anotações/descrição devem refletir a consulta ao Drive. Ele continua sem ferramentas de escrita.

O usuário deve saber que pergunta e resultados selecionados podem integrar o contexto do provedor Kiro. O teste de instalação usa dados sintéticos e handshake local; o primeiro teste com modelo é uma escolha explícita, com aviso de consumo.

## 12. Comandos propostos — ainda não implementados

| Comando | Função |
|---|---|
| `documenta-works setup` | Assistente de instalação/configuração. |
| `documenta-works doctor` | Verificação local, sem modelo e sem alteração de configuração. |
| `documenta-works doctor --online` | Checagens de rede/acesso autorizadas, sem chamada ao modelo. |
| `documenta-works configure` | Rever conta, raiz e preferências. |
| `documenta-works sync` | Renovar inventário do próprio contexto. |
| `documenta-works chat` | Verificar requisitos e abrir o agente correto. |
| `documenta-works update` | Validar e aplicar uma release aprovada. |
| `documenta-works uninstall` | Remover componentes próprios, com opções explícitas para dados e credenciais. |

O modo interativo é o padrão. Automação não interativa posterior deve usar configuração e referências ao cofre; nunca segredo em argumento, log ou prompt de modelo.

## 13. Erros devem orientar uma ação

| Situação | Mensagem/ação esperada |
|---|---|
| Python ou Kiro ausente | Explicar o componente e abrir instrução oficial; instalação de dependência requer ação explícita. |
| Windows sem rota homologada | Oferecer WSL suportado; não habilitar recurso do SO ou reiniciar automaticamente. |
| Login cancelado/expirado | Voltar à autenticação; preservar a instalação e não marcar a etapa como concluída. |
| Cofre indisponível | Orientar backend suportado; não gravar token em JSON aberto. |
| Pasta sem acesso | Mostrar conta mascarada e pedir outra raiz ou revisão de permissão. |
| Política corporativa bloqueia OAuth | Gerar diagnóstico sem segredo para a TI, sem contornar política. |
| Rate limit ou coleta parcial | Informar limite/pasta pendente, permitir retomar e preservar snapshot válido. |
| Agente não reconhecido/MCP falha | Bloquear chat e oferecer reparar/diagnosticar; jamais cair em agente padrão. |
| Arquivo foi revogado | Omitir resultado antes do modelo e informar que precisa de atualização/validação. |

## 14. Distribuição, atualização e reversão

Pacote versionado obtido de canal corporativo HTTPS aprovado. O responsável pela release fornece manifesto assinado e hashes; um hash baixado pelo mesmo canal sozinho só detecta corrupção, não autentica o fornecedor.

- Verificar origem, assinatura e hashes antes de instalar.
- Descompactar com proteção contra caminhos absolutos, `..` e links maliciosos.
- Usar runtime isolado por usuário e dependências fixadas; não instalar no Python global ou reutilizar a venv de Obsidian.
- Nunca executar download arbitrário com `curl | bash` como mecanismo de distribuição do Documenta Works.
- Mostrar destino e componentes antes de alterar a máquina; não solicitar privilégios administrativos por padrão.
- Manter a release anterior; ativar a nova somente após validação.
- Preservar ajustes/dados; detectar perfil homônimo e pedir decisão antes de substituir um perfil que não pertença ao instalador.
- Registrar somente arquivos pertencentes à instalação para permitir desinstalação segura.
- Remoção local de token e revogação da autorização Google são ações diferentes; oferecer instruções/opção explícita de desconexão, sem alegar revogação remota se não confirmada.

## 15. Critérios de aceite

- Instalar em usuário novo e caminho com espaços/acentos, sem depender de `/home/davidwp` ou de outra aplicação.
- Login pelo navegador, cofre validado e contexto por conta/raiz.
- Buscar no inventário do próprio usuário e impedir que um arquivo revogado entre no contexto do modelo.
- Ferramentas restritas; sem MCPs genéricos, shell ou escrita herdados automaticamente.
- Perfil correto validado nas versões/engines anunciadas; abertura funciona fora da pasta de instalação.
- `doctor` não altera perfis nem chama modelo; teste sintético de MCP não consome créditos do modelo.
- Cancelar e repetir não duplica perfis, destrói dados ou registra etapas incompletas como sucesso.
- Atualização com falha preserva release/snapshot válidos.
- Desinstalação remove somente componentes próprios e pergunta sobre dados/credenciais.
- Manual de suporte explica cada erro e identifica versão/etapa sem segredos.

## 16. Pendências antes da primeira release

| Item | Responsável proposto | Impacto |
|---|---|---|
| Homologar matriz SO/CPU/Kiro/engine | Desenvolvimento + TI | Define os binários e perfis distribuídos. |
| Aplicação OAuth corporativa e consentimento | TI/Google Workspace | Login de cada usuário pode ser bloqueado sem essa aprovação. |
| Canal, assinatura e política de atualização | TI + responsável pela release | Define a origem confiável do instalador. |
| Cofre/DPAPI e fluxo navegador no WSL | Desenvolvimento + TI | Precisa funcionar sem tokens em texto aberto. |
| Permissão de uso do provedor Kiro e modelo | TI + responsável pelos dados | Define o que pode ser enviado ao modelo. |
| Limites de raiz, retenção e atualização | Responsável pelos documentos | Evita ampliação de escopo ou exposição indevida. |

## 17. Fontes e evidências

Implementação atual: `run-documenta-works.sh`, `config/kiro/documenta-works.json`, `tools/documenta_works_mcp.py`, `src/smart_folder/document_search.py` e `scan_inventory.py`.

Referências oficiais consultadas em 06/11/2026:

- [Kiro — instalação e plataformas](https://kiro.dev/docs/getting-started/installation/).
- [Kiro — configuração de agentes e diferenças v2/v3](https://kiro.dev/docs/custom-agents/configuration-reference/).
- [Google — OAuth para aplicações desktop](https://developers.google.com/identity/protocols/oauth2/native-app).

Nada nesta proposta afirma que o instalador, login por usuário ou nova verificação de ACL já estejam implementados. A aprovação do agente não é autorização para distribuir credenciais/dados do piloto ou instalar na máquina de terceiros sem o fluxo acordado.
