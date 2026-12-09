## Preparo automático do índice — versão 0.6.2

O botão “Preparar/continuar índice semântico” continua automaticamente os lotes enquanto houver documentos indexados com sucesso. Falhas isoladas não interrompem os demais documentos; se um lote inteiro não avançar, o preparo pausa para diagnóstico. O painel mostra quantos Google Docs estão no escopo, quantos já foram indexados e quantos ainda estão pendentes. Mantenha o lançador aberto; fechar a aba não encerra necessariamente o processo. O progresso por documento é salvo e retomado após nova abertura.

## Falha no preparo dos embeddings — versão 0.6.1

Se a configuração do Google Drive concluiu mas o índice semântico não, a tela agora distingue bloqueio local de Google Docs API desativada. Quando o Google retorna `SERVICE_DISABLED` para `docs.googleapis.com`, a TI deve habilitar a Google Docs API **no projeto do cliente OAuth Desktop do pacote**. A conta já pode ter consentido com `documents.readonly`; isso não habilita a API do projeto. Depois da habilitação, reabra o Documenta Works e clique em “Preparar/continuar índice semântico”. O progresso salvo é preservado. A URL oficial de instruções é https://developers.google.com/workspace/guides/enable-apis .

O bloqueio semântico passou a usar lock do sistema que é liberado quando um processo termina. Um lock legado numérico anterior pode exigir revisão pela TI; não remova arquivos de bloqueio de uma operação em andamento.

## Atualização incremental — versão 0.6.0

“Preparar minha busca” passa a preparar o inventário e, ao concluir a coleta, iniciar o índice semântico local. “Atualizar busca” usa o mesmo fluxo. O painel acompanha cada etapa; falhas ou lotes sem avanço pedem retomada explícita. A continuação automática tem limite de lotes/tempo para evitar tentativas sem fim.

Pastas específicas (inclusive várias pastas e raízes em Drives compartilhados) e Meu Drive usam atualização incremental. Os escopos amplos “Compartilhados comigo” e “Permitir tudo” ainda usam coleta completa de metadados para reconciliar os compartilhamentos; escolha pastas específicas para evitar essa varredura. Os embeddings continuam reaproveitados nesses modos.

A primeira coleta estabelece um marcador do registro de alterações do Drive. Inventários de versões antigas precisam dessa coleta inicial uma vez. Atualizações seguintes consultam as alterações desde o marcador: arquivos iguais reaproveitam metadados e embeddings locais; novos ou alterados são atualizados; removidos saem do índice. Mudanças estruturais em pastas podem exigir conferir a subárvore afetada. A leitura de uma fonte para responder no chat continua conferindo acesso e versão atuais.

Não há monitoramento contínuo do Drive: a atualização é iniciada pelo botão. Só abrir a aplicação não dispara uma varredura nem uma indexação.

## Progresso de embeddings — versão 0.5.1

Ao preparar o índice nas Configurações, acompanhe o painel: etapa, documentos processados no lote, trechos do documento atual e tempo decorrido. Durante o carregamento do modelo, a barra é indeterminada. Durante geração de embeddings/conferência final, ela representa apenas a etapa indicada, não uma previsão de tempo total.

Um aviso aparece após 45 segundos sem atualização de avanço; isso não comprova travamento. Cada chamada processa até 100 documentos e preserva checkpoints. “Continue o preparo” significa lote parcial salvo: clique novamente para retomar. “Preparo concluído” só aparece quando o núcleo confirmou o índice completo. Falhas encerram o indicador de carregamento.

Atualizações não modificam processos já abertos. Aguarde o lote atual terminar e reabra pelo lançador para carregar a nova interface. Não é necessário reinstalar modelo ou refazer a coleta.

## Chat local — versão 0.5.0

O atalho existente e `documenta-works open` agora abrem o chat no navegador. `documenta-works chat-web --no-browser` imprime o endereço local. Configurações continuam acessíveis pela tela.

Nesta primeira etapa, o chat usa Kiro CLI **2.20.1, engine v2**, instalado e autenticado no mesmo ambiente. No WSL, o login precisa existir dentro do WSL; uma sessão Windows não é copiada. O instalador não instala nem autentica o Kiro silenciosamente. Claude e Codex permanecem disponíveis via MCP; sua integração neste chat vem depois, nessa ordem.

Prepare o índice semântico nas configurações antes de perguntar. O fluxo é: buscar por contexto → reler documentos autorizados → enviar trechos ao Kiro → mostrar resposta e links. Embeddings são locais; os trechos enviados para redigir a resposta são processados pelo serviço Kiro usando a conta e os créditos da pessoa. Abrir a página não envia perguntas à IA.

O histórico do Documenta permanece em memória enquanto o servidor está aberto. O Kiro tem suas próprias políticas de histórico e retenção. O agente de redação usa perfil temporário sem ferramentas; solicitações ACP de acesso a arquivos, terminal e permissões são recusadas. O botão Interromper cancela a geração; fechar só a aba não equivale a encerrar o servidor.

Validação de desenvolvimento: transporte ACP simulado, testes HTTP e interface com documentos sintéticos. Conversa real com login pessoal e homologação Windows nativo são validações separadas.

> Documento histórico da base0.2.0. Para instalação global e retomada atuais, consulte instalacao-automatica-mcp.md (0.3.0).

# Documenta Works 0.2.1 — instalação, operação e evidências

> **Atualização:** o instalador agora pergunta qual IA o cliente já possui. Kiro é exigido somente para a opção Kiro. Codex e Claude Code recebem arquivos e guia por workspace; Claude Desktop recebe orientação para TI. Veja [o fluxo atualizado e a matriz por IA](integracao-ia-existente.md). As evidências de 211 testes abaixo registram a base 0.2.0; os testes atuais estão em `implementation/pytest-0.2.1.txt`.

Atualizado em 06/11/2026, America/Sao_Paulo. Esta entrega contém código executável, testes e artefatos locais. É uma **candidata de desenvolvimento**, ainda não liberada para implantação no cliente.

## O que foi entregue

| Parte | Implementado | Validação realizada | O que falta |
|---|---|---|---|
| Núcleo independente | Pacote `documenta_works`, sem portal, Obsidian, credenciais ou inventário do piloto | Busca sintética fora do projeto, wheel instalado em virtualenv nova, regressões do adaptador legado | Piloto funcional com usuário final |
| OAuth individual | Navegador, PKCE S256, state, callback IPv4 loopback efêmero, conta esperada, renovação | Mocks de sucesso, cancelamento, callback inválido, conta incorreta, falha e sanitização de logs | Aplicativo desktop/consentimento aprovados e login real |
| Cofre | WinVault/SecretService por `keyring`, sem fallback plaintext; WSL exige SecretService disponível | Mocks dos backends, erros e segredos sentinela | Cofre real em cada SO; não implementada ponte WSL → Windows |
| Inventário | Por conta/raiz, somente metadados, paginação, limites, atalhos não seguidos, candidato separado, promoção atômica | API simulada, falhas 403/429/rede, coleta parcial, conta errada, pasta movida, concorrência | Coleta real com o OAuth corporativo |
| Busca autorizada | Verifica conta, raiz, arquivo e ancestrais atuais; reconstrói nomes/caminhos atuais antes de retornar | Revogação do arquivo/pastas/raiz, movimento para fora do escopo, sugestões e listagem sem vazamento | Ensaio com permissões reais e latência de rede |
| MCP | Somente `find_documents`, `list_clients`, `inventory_status`, anotações de leitura externa | Handshake e chamada reais por stdio com catálogo indisponível; serviço sintético | Sessão Kiro com dados autorizados |
| Kiro | CLI 2.20.1/engine v2, seleção explícita de três ferramentas, MCP herdado desabilitado, workspace próprio | Validação de schema e descoberta reais; modelo não chamado | Conversa real; v3 bloqueado até homologação |
| Assistente | Nove etapas, voltar/repetir/cancelar, setup/configure/sync/doctor/chat | Fluxo completo com Google/cofre/Kiro simulados; instalação real chega ao assistente | Usabilidade com outra pessoa |
| Atualização | ZIP assinado Ed25519, hashes, proteção de caminhos, runtime anterior preservado, ponteiro atômico, lock | Assinatura incorreta, corrupção, downgrade, interrupção, versão conflitante e despacho CLI/MCP testados | Chave/canal corporativo; nenhum pacote publicado |
| Desinstalação | Retira perfil/lançador próprios, respeita alterações; módulo de remoção de release por manifesto assinado | Preserva dados e arquivos de outras aplicações | Purga automatizada de runtimes/credenciais não faz parte do comando atual |

## Arquitetura resultante

```mermaid
flowchart LR
    S[Bash / PowerShell] --> I[Bootstrap Python: consentimento e runtime novo]
    I --> W[Assistente em português]
    W --> O[OAuth desktop: navegador, PKCE e state]
    O --> V[Cofre nativo do usuário]
    W --> C[Contexto: conta + raiz]
    C --> Y[Sync de metadados]
    V --> D[Drive API: somente GET]
    D --> Y
    Y --> P[Snapshot candidato]
    P -->|completo| A[Snapshot ativo: troca atômica]
    K[Kiro: perfil restrito no workspace próprio] --> M[MCP stdio: três ferramentas]
    M --> Q[Busca local de candidatos]
    A --> Q
    Q --> R[Validar conta, arquivo e ancestrais no Drive]
    D --> R
    R -->|somente autorizados| K
    U[ZIP + manifesto + assinatura + chave confiável externa] --> B[Bootstrap: verificar e ativar release]
    B --> M
```

Conteúdo não é aberto, baixado, extraído ou enviado ao modelo. O modelo pode receber a pergunta e os **metadados selecionados**; esta solução não é inteiramente offline. Não há RAG nem alteração de arquivos do Drive.

`drive.metadata.readonly` permite ler metadados de arquivos acessíveis à conta e não limita o consentimento a uma pasta. A raiz é uma restrição adicional do aplicativo. A TI precisa aprovar o aplicativo e esse escopo. Referência: [escopos oficiais do Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth).

## Instalar a candidata

Use o diretório `dist/documenta-works-installer-0.2.1/` ou seu ZIP, obtidos pelo canal aprovado. **Os checksums do bundle comprovam integridade, não a identidade do publicador.** A distribuição inicial assinada/canal corporativo ainda precisa ser estabelecida pela TI. Não distribua o repositório completo, relatórios ou a pasta `panel_data`.

Pré-requisitos: Python 3.12+, a IA selecionada (Kiro CLI 2.20.1 somente para a opção Kiro), cofre nativo disponível e aplicativo OAuth desktop aprovado. O instalador explica os caminhos e pede confirmação antes de criar a virtualenv e instalar dependências públicas fixadas. Não altera PATH, política PowerShell, Python global ou instala Kiro como administrador.

Linux/WSL, na pasta extraída:

```bash
bash install.sh
```

Windows, em PowerShell, na pasta extraída:

```powershell
.\Install-DocumentaWorks.ps1
```

Se a política corporativa bloquear scripts, solicite à TI o canal permitido; o instalador não altera a política de execução.

O instalador gera um **runtime novo** antes de substituir o lançador; uma instalação anterior continua disponível se pip/validação falhar. Caminhos do runtime variam por instalação. A localização efetiva está no arquivo próprio `install.json`. Acrescente o diretório do lançador ao PATH por procedimento aprovado, ou use o caminho completo:

| Sistema | Lançador | Configuração | Inventários |
|---|---|---|---|
| Linux/WSL | `~/.local/bin/documenta-works` | `~/.config/documenta-works/` | `~/.local/share/documenta-works/contexts/<hash>/` |
| Windows | `%USERPROFILE%\AppData\Local\DocumentaWorks\bin\documenta-works.cmd` | `...\DocumentaWorks\config\` | `...\DocumentaWorks\data\contexts\<hash>\` |

O assistente orienta o login existente da IA escolhida (Kiro possui fluxo oficial na CLI), pede o arquivo de configuração pública do aplicativo OAuth desktop aprovado, confere a conta esperada, abre o navegador e pede o link/ID da raiz. Não pede senha Google no terminal. Tokens e resource keys são armazenados apenas no cofre; o JSON do contexto guarda referências. Configuração OAuth desktop não equivale às credenciais de usuário: nunca use o arquivo de tokens do piloto.

Na opção Kiro, o perfil fica em `config/workspace/.kiro/agents/documenta-works.json`; o lançador abre o Kiro nesse workspace. Não substitui `~/.kiro/agents/documenta-works.json` nem herda MCPs do projeto do desenvolvedor. Arquivos de propriedade usam extensão `.owned` para não serem confundidos com agentes pelo Kiro.

## Comandos

```bash
documenta-works setup
documenta-works configure
documenta-works sync
documenta-works doctor
documenta-works doctor --online
documenta-works chat
documenta-works update --package release.zip --manifest release.manifest.json --signature release.sig --trusted-key chave-ti.pub
documenta-works uninstall
```

- `setup`/`configure`: o mesmo assistente; permite selecionar outra conta/raiz sem misturar catálogos. O contexto anterior só é substituído ao concluir.
- `sync`: coleta somente a raiz do contexto atual. Limites: 10 mil pastas, 40 mil arquivos e 900s; limite/falha gera candidato parcial e conserva o snapshot válido. Não segue atalhos.
- `doctor`: inspeção local de dependências/configuração e backend de cofre, sem login, modelo ou consulta ao Drive. Não comprova o token/ACL: isso requer `--online`.
- `doctor --online`: valida conta e raiz com GETs; pode renovar o token pelo fluxo OAuth e atualizar o cofre, mas não altera documentos. Falha de autorização bloqueia resultados.
- `chat`: verifica Kiro exato, perfil esperado, descoberta, MCP e acesso ao contexto antes de iniciar a engine v2 explicitamente. Falha bloqueia a abertura; não usa `kiro_default`. Abrir chat é a ação explícita que poderá consumir créditos.
- `update`: não busca nem baixa código automaticamente. Requer pacote, manifesto, assinatura e chave Ed25519 raw de 32 bytes entregue separadamente pela TI. Assinatura é sobre JSON canônico (`canonical_manifest`), com assinatura raw de 64 bytes. Não use chave obtida dentro do mesmo pacote. Sem inputs assinados, informa pendência e não ativa nada. Testes usam chaves efêmeras sintéticas, não uma autoridade corporativa.
- `uninstall`: confirma a remoção de perfil/lançador somente se os hashes/propriedade conferirem. **Preserva inventários, tokens, releases e runtime**; não revoga a autorização Google. Remoção total/revogação requer procedimento separado da TI depois de fechar os processos. `--yes` automatiza apenas essa remoção conservadora.

Exemplo de pergunta: “Onde encontro o kickoff do cliente Árvore?”. Nomes devem existir na pasta do próprio usuário; exemplos são fictícios. Um resultado confirma metadados e acesso durante a consulta, não conteúdo, contrato ativo ou versão aprovada. Sugestões de nomes não viram associações automáticas.

A busca verifica até 100 candidatos por chamada e verifica o orçamento de 15s entre arquivos; uma requisição/linha ancestral em andamento pode prolongar esse tempo. Não apresenta o total bruto do catálogo como se tudo tivesse sido autorizado. `list_clients` também limita candidatos e só retorna nomes apoiados por documentos verificados. Catálogo desatualizado pode causar ausência de resultados: execute `sync`.

Se um processo for morto durante sync/update, pode sobrar `.sync.lock` no contexto ou `.update.lock` em releases. Não remova enquanto houver operação em andamento. A TI deve verificar o PID registrado e o estado anterior antes de retirar um lock abandonado; não há recuperação automática de lock nesta candidata.

## Matriz realmente validada

| Ambiente | Evidência real nesta entrega | Limite |
|---|---|---|
| WSL2 x86_64, kernel 6.6.87.2, glibc 2.39, Python 3.12.3 | Suíte automatizada, build wheel, instalação por Bash em HOME/venv limpos com espaços/acentos, busca sintética e MCP stdio fora do projeto | Assistente cancelado antes do login; cofre/OAuth e conversa real não homologados |
| Kiro CLI 2.20.1/v2 no WSL2 | Schema e descoberta em workspace temporário com sessão Kiro existente; MCP sintético | Nenhuma chamada ao modelo; HOME sem login é rejeitado até autenticação oficial |
| Linux nativo | Resolução de caminhos/rotas coberta por testes simulados; código Python executado sob WSL | Sem máquina Linux nativa: não homologado |
| Windows nativo x86_64 | Rota de caminhos/pré-verificação simulada; script PowerShell criado | Sem execução PowerShell/WinVault real: não homologado |
| WSL + SecretService | Backend e erros simulados | SecretService real e callback pelo navegador pendentes; sem ponte Windows |
| Kiro v3/outras versões/ARM64 | Bloqueio automatizado | Sem suporte anunciado. Template v3 é apenas referência não ativável |

## Testes e reprodução

Resultado final: **211 testes passaram em 18,98s**, incluindo a suíte legada; Ruff aprovado.

Evidências em `docs/implementation/`: `pytest-final.txt`, `build.txt`, `evidence.json` e `progress.md`. A suíte completa inclui regressões do portal e testes novos; dados externos são simulados. O teste stdio e os testes HTTP locais precisam que o ambiente permita subprocessos/loopback; a primeira execução em sandbox restrita falhou no encerramento do subprocesso, e foi reexecutada fora dessa restrição, sem rede externa ou modelo.

```bash
PYTHONPATH=src .venv-agent/bin/python -m pytest -q
.venv-agent/bin/ruff check src/documenta_works scripts/bootstrap_install.py tools/build_agent_release.py tools/build_installer_bundle.py
.venv-agent/bin/python tools/build_agent_release.py --output dist/agent-0.2.1 --version 0.2.1 --wheel
```

`.venv-agent` é o ambiente de desenvolvimento local, não algo que deve ser copiado. O builder monta um projeto temporário com allowlist exclusivamente de `src/documenta_works`, constrói o wheel independente e não importa `smart_folder`/Textual. A instalação real foi testada com esse wheel e dependências, fora da árvore original.

## Estrutura e arquivos alterados

```text
src/documenta_works/
  catalog.py                     núcleo extraído, caminho explícito
  paths.py, preflight.py          isolamento, locks e inspeção
  oauth.py, vault.py, drive.py    autenticação, cofre e API GET
  config.py, sync.py, search.py   contexto, coleta e consulta autorizada
  mcp_server.py, profiles.py      ferramentas e perfil Kiro restrito
  wizard.py, doctor.py, cli.py    experiência de terminal e comandos
  bootstrap.py, release.py,
  uninstall.py                   versão ativa, assinatura e propriedade
src/smart_folder/document_search.py  adaptador legado
scripts/install.sh, Install-DocumentaWorks.ps1, bootstrap_install.py
packaging/agent/pyproject.toml, requirements.lock
tools/build_agent_release.py, build_installer_bundle.py
tools/documenta_works_mcp.py      adaptador para bootstrap seguro
config/kiro/templates/            v2 e referência v3 não homologada
tests/test_agent_*.py             novos testes de produto
```

Também adaptados `run-documenta-works.sh`, `config/kiro/documenta-works.json` e o empacotamento raiz. O inicializador agora não instala/sobrescreve perfis a cada execução e `--check` executa diagnóstico. A busca antiga continua disponível ao portal por adaptador. O MCP antigo **deixa de servir o catálogo do piloto sem autenticação**: exige o novo setup e falha fechado até então. Nenhuma configuração pessoal já instalada foi editada nesta entrega. `scan_inventory.py` foi auditado, mas permanece como ferramenta histórica do piloto; o produto portátil usa `sync.py` e não lê suas credenciais ou sua saída.

## Pendências antes do cliente e riscos residuais

1. TI aprovar aplicativo OAuth desktop, consentimento, escopo de metadados e política do provedor Kiro; sem isso o login real está bloqueado.
2. Executar instalação, navegador/callback, cofre e revogação reais em Windows/Linux/WSL; testar proxy corporativo e duas identidades. A matriz atual não é homologação completa.
3. Definir chave pública confiável, assinatura do bundle inicial e canal de distribuição. Constraints fixam versões, mas o instalador ainda depende do PyPI aprovado e não usa wheelhouse multiplataforma offline com hashes de todas as dependências. Não publicar esta candidata como release corporativa assinada.
4. Medir latência com acervo real autorizado e revisar limites de candidatos. Não há cache de permissão compartilhado: segurança foi priorizada, mas rede e profundidade de pastas afetam o tempo.
5. Validar permissões locais/ACLs de arquivos no Windows; no POSIX novos snapshots usam arquivo 0600 e diretórios novos 0700. Máquina/conta de SO comprometida não é isolada pelo aplicativo.
6. Drive não oferece transação entre todos os GETs e o envio ao modelo: uma mudança de permissão imediatamente após checagem tem uma janela residual. Conteúdo nunca é lido e falhas de checagem não liberam o candidato.
7. Purga de runtimes antigos, credenciais órfãs de setups cancelados e revogação Google ainda são procedimentos de TI. Não há remoção silenciosa de tokens nem promessa de revogação remota.
8. Fazer piloto com pessoa que não desenvolveu o código, pergunta/dados expressamente autorizados e observação de créditos. Nenhum consumo de modelo foi medido nesta implementação.

Fontes de implementação: [OAuth desktop Google](https://developers.google.com/identity/protocols/oauth2/native-app), [Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth), [Kiro: configuração atual e diferenças v2/v3](https://kiro.dev/docs/custom-agents/configuration-reference/). Documentação consultada nesta sessão não substitui as validações reais pendentes.
