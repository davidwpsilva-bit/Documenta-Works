# Smart Folder ACP

> Documenta Works0.3.0: agente e MCP globais por usuário no Codex/Claude Code/Kiro, atalho Abrir Documenta Works e retomada do inventário salvo sem reinstalar. [Guia atual](docs/instalacao-automatica-mcp.md).

> 0.2.13: falha da CLI Codex Windows não encerra diagnóstico: tenta aplicativo e distribuições WSL existentes. Detecção WSL não ativa ponte nem compartilha credenciais. [Guia](docs/instalacao-automatica-mcp.md).

> 0.2.12: a IA pode fornecer contexto temporário (IA escolhida, e-mail e raiz confirmados) para abrir a tela preenchida e editável. Sem login ou varredura automática. [Guia](docs/instalacao-automatica-mcp.md).

> 0.2.11: correção da detecção do Codex no Windows e da mensagem indevida sobre Kiro. Login Google por link na própria tela para continuar no perfil já conectado. [Guia](docs/instalacao-automatica-mcp.md).

> Documenta Works 0.2.10: abre a configuração e o login no perfil Chrome existente, priorizando a conta informada ou `@dati.com.br`. Sem perfil identificável, usa o navegador padrão. [Instalação e limites](docs/instalacao-automatica-mcp.md).

> Documenta Works 0.2.9: instalação com janela e configuração visual local. No Windows, extraia o pacote e abra `Instalar-Com-Tela.cmd`. Para reabrir a configuração, use `Abrir-Configuracao.cmd`. [Guia da tela](docs/instalacao-automatica-mcp.md).

> Atualização 0.2.8: [OAuth corporativo provisionado automaticamente](docs/AUTOMATIZAR-INSTALACAO-OAUTH.md). A TI prepara o ZIP uma vez; cada pessoa mantém login próprio, sem procurar o JSON. Inclui painel, guia para IA, JSON por chamada MCP e retenção de 30 dias. Pacote em `dist/documenta-works-installer-0.2.8.zip`.

> Atualização 0.2.1: [usar a IA existente do cliente — Codex, Kiro ou Claude](docs/integracao-ia-existente.md). O setup pergunta a opção e prepara a integração MCP; homologação de sessão por provedor é explicitada no guia.

> Documentação principal do Documenta Works: [visão completa do projeto](docs/PROJETO-DOCUMENTA-WORKS.md).

> Base histórica do agente portátil 0.2.0 (para a seleção de IA atual, veja a atualização acima): [instalação, arquitetura, evidências e pendências](docs/instalacao-documenta-works.md). Código em `src/documenta_works`; instaladores em `scripts/`; wheel e bundle em `dist/`. Candidata de desenvolvimento, ainda sem OAuth/cofre real homologados.

PoC de um organizador de pastas que demonstra ACP fora de uma IDE. O modo simples agrupa
arquivos soltos na raiz por extensão sem iniciar IA; o modo inteligente envia somente os
metadados desses arquivos ao Kiro CLI. Arquivos que já estejam dentro de subpastas são
preservados e não entram no plano.
por ACP e recebe uma proposta sem executar ferramentas.

O fluxo de segurança é sempre:

```text
ANALISAR → PROPOR → REVISAR → APROVAR → EXECUTAR
```

## Versão focada em vasculhar e aprovar organização no Drive

```bash
./run-organizer.sh
# http://127.0.0.1:8768
```

Clique **Vasculhar arquivos soltos** para percorrer a raiz de documentação configurada
e suas subpastas. A varredura usa somente metadados, em background, com contagem de
pastas/arquivos/sugestões e opção de cancelar. Abrir a página não inicia consulta Drive
nem movimentações. Não consulta Triskelion/Tiflux ou cadastros de clientes.

Cada sugestão mostra arquivo, local atual, destino e motivo. O padrão proposto é
`Pasta/Tipo/Ano/Mês`, pela criação UTC. Na raiz, nome de arquivo contendo o nome único
de uma pasta pode sugerir associação; isso exige revisão e não prova identidade. Sem
associação única, o destino sugerido fica na própria raiz por tipo/data. Em subpastas,
o contexto principal é a pasta diretamente abaixo da raiz; arquivos em estruturas
diferentes do padrão são apenas candidatos para revisão. Não lê conteúdo e não usa IA.

As pastas já na estrutura reconhecida (PDFs, Planilhas, Imagens, Documentos,
Apresentacoes, Compactados ou Outros / ano de quatro dígitos / mês 01–12) têm seu
conteúdo preservado sem varredura adicional. Atalhos não são seguidos e arquivos sem
data válida ficam preservados com aviso. Limites: 1.000 pastas, 20.000 arquivos, 20
níveis e cinco minutos; resultados parciais continuam disponíveis para aprovação individual, com revalidação ao vivo de cada arquivo e destino selecionado.

Selecione individualmente as sugestões, ou use selecionar todas as elegíveis, revise e
marque a confirmação antes de **Aprovar e executar selecionados**. Nenhuma sugestão vem
aprovada. Arquivos não selecionados permanecem onde estão. Duplicidade/colisão de nome
bloqueia a sugestão. Não há exclusão, sobrescrita ou renomeação nesta varredura. A
nova varredura pode ser feita para descobrir arquivos adicionais, mas não é necessária para
aprovar sugestões já encontradas. A aprovação de sugestões de descoberta não expira
por tempo: origem, cadeia de pastas, versões e destinos são sempre revalidados ao vivo
antes de qualquer escrita. Arquivos alterados e colisões continuam bloqueados; não há
retry automático de mutações. Após executar um grupo, **Revisar sugestões restantes**
abre uma revisão nova sem os arquivos já movidos, mantendo o resultado anterior no histórico.

Busca e paginação de 50 linhas ajudam a revisar a lista. Execuções persistem em
`~/.local/share/smart-folder/organizer-runs/` (JSON 600), com IDs de origem/destino e
resultados parciais, consultáveis após reiniciar e baixáveis. Não há rollback
automático: confira o Drive em caso de interrupção. Um rascunho não executado da
interface anterior foi preservado em `~/.local/share/smart-folder/organizer-drafts/`
ao atualizar esta versão.

Código: `src/smart_folder/organizer_web.py`, `drive_discovery.py` e `organizer_static/`.
Reutiliza DriveClient e o organizador anterior onde aplicável. Outra porta:
`./run-organizer.sh --port 8878`. Usa a mesma raiz/OAuth local existentes.

## Requisitos e instalação

- Python 3.11+
- `kiro-cli` autenticado e disponível no `PATH` para o modo inteligente

```bash
python3 -m venv .venv
.venv/bin/pip install --index-url https://pypi.org/simple -e '.[dev]'
.venv/bin/smart-folder --path demo
```

## Interface web local

A versão web preserva o mesmo controller, análise read-only, validação e confirmação humana
da TUI. Ela mostra cada tarefa e evento ACP em tempo real por polling local, mantém erros
visíveis com orientação de recuperação e só executa movimentos depois de uma confirmação
explícita no plano revisado.

```bash
.venv/bin/smart-folder-web
```

Se o projeto já estiver no ambiente virtual, mas o entrypoint ainda não tiver sido criado
por causa de uma falha no índice Python, use o inicializador independente da instalação:

```bash
./run-web.sh
```

Para reparar uma instalação configurada com AWS CodeArtifact, renove primeiro o login do
`pip` usando o profile AWS autorizado para a conta e região corretas. Como alternativa
temporária, quando a política do ambiente permitir acesso ao PyPI público, instale informando
explicitamente o índice somente naquele comando, sem gravar credenciais no projeto:

```bash
.venv/bin/pip install --index-url https://pypi.org/simple -e .
```

Acesse `http://127.0.0.1:8765`. O servidor escuta exclusivamente em localhost. Para usar
outra porta ou impedir que o navegador seja aberto automaticamente:

```bash
.venv/bin/smart-folder-web --port 8877 --no-open
```

Diagnóstico read-only:

```bash
.venv/bin/smart-folder doctor demo
```

Eventos ACP e stderr sanitizados:

```bash
.venv/bin/smart-folder --debug-acp --path demo
```

O `uu-usagi` usa o primeiro quadro do spritesheet original em terminais com protocolo gráfico
provável (Kitty, WezTerm ou iTerm2) e fallback ASCII nos demais. Para forçar o comportamento:

```bash
SMART_FOLDER_USAGI_GRAPHICS=1 .venv/bin/smart-folder --path demo
SMART_FOLDER_USAGI_GRAPHICS=0 .venv/bin/smart-folder --path demo
```

Agente futuro específico:

```bash
.venv/bin/smart-folder --agent smart-folder-organizer --path demo
```

## Arquitetura

### Dashboard de clientes — Documenta Works

```bash
./run-dashboard.sh
# http://127.0.0.1:8766
```

Aplicação monolítica local, com quatro módulos: Triskelion, Google Drive, Tiflux e
Consolidado. O botão **Atualizar APIs** consulta os três cadastros em paralelo, pagina
os resultados e mostra estado, contagem e horário de cada fonte. Nenhuma consulta é
iniciada ao abrir a página; o intervalo mínimo entre atualizações é de 60 segundos.
Busca por nome/CNPJ/ID, filtros de associação, paginação e exportação CSV operam sobre
os dados em memória. O CSV exporta todas as linhas filtradas, inclusive fora da página.

Os conectores usam as credenciais locais já existentes, somente no servidor:

- Triskelion: variável `TRISK_KEY` ou arquivo definido em `triskelionKeyFile`.
- Tiflux: variável `TIFLUX_API_TOKEN` ou arquivo `~/.config/tiflux/credentials.env`.
- Google Drive: OAuth Desktop em `~/.config/mcp-gdrive/gcp-oauth.keys.json` e refresh
  token em `~/.config/mcp-google-drive/credentials.json`; renovação somente em memória.

Configuração opcional: `~/.config/smart-folder/dashboard.json` (permissão `600`). Campos:
`triskelionKeyFile`, `tifluxCredentialsFile`, `driveFolderId` e `driveResourceKey`.
Não copie credenciais nem resource keys para o repositório. O Drive lista somente as
subpastas diretas da raiz configurada de documentação; não lê conteúdo de documentos.

A consolidação confirma vínculos apenas por CNPJ completo ou IDs Tiflux referenciados
no Triskelion, desde que não haja conflito de CNPJ. Nomes, apelidos e razão social
normalizados geram sugestões explícitas para revisão; pastas não são mescladas por nome.
Cadastros múltiplos são preservados e sinalizados. CPF não é exibido como CNPJ.
Status cadastral Tiflux não comprova contrato ativo; contratos não são consultados.

Se uma fonte falhar, sua última coleta válida é preservada em memória e marcada como
anterior. O consolidado informa coleta parcial. Reiniciar o processo limpa os dados;
não há persistência de cadastros ou tokens pelo dashboard. O serviço escuta apenas em
localhost, valida Host/Origin e limita alterações no Drive a planos aprovados explicitamente. Triskelion e Tiflux permanecem somente leitura.
Para outra porta: `./run-dashboard.sh --port 8877`.

```text
Textual TUI
    ↓
FolderOrganizerController
    ├── SimpleOrganizer (determinístico)
    └── KiroACPClient (SDK ACP oficial → kiro-cli acp)
            ↓
       plano estruturado
            ↓
validate_plan (allowedRoot, symlink, overwrite, duplicatas)
            ↓
revisão humana → execute_plan (mkdir + move)
```

O cliente anuncia zero capacidades de filesystem e terminal. Pedidos de permissão são
negados; chamadas de leitura, escrita e terminal retornam `method_not_found`. O agente recebe
nome, extensão, tamanho, modificação UTC, path relativo e diretórios existentes. Conteúdo não
é lido nem enviado.

## Segurança e limites do MVP

- paths absolutos, `..`, origens duplicadas e destinos duplicados são inválidos;
- a resolução real deve permanecer dentro de `allowedRoot`;
- symlinks de origem são bloqueados, inclusive os que escapam da raiz;
- destinos existentes nunca são sobrescritos;
- confiança abaixo de 70% exige revisão e vem desmarcada;
- somente arquivos do topo entram no modo simples, evitando reorganizar estrutura existente;
- histórico em `~/.smart-folder/history.jsonl` guarda apenas timestamp, raiz, modo e contagens.

A seleção individual de operações `NEEDS_REVIEW` ainda não tem checkbox no MVP: elas são
exibidas, mas não executadas. O parser aceita JSON cercado por Markdown ou texto adicional,
mas rejeita respostas sem `operations` válidas. Não há parsing profundo, OCR ou inspeção de
conteúdo.

## Demo

A pasta `demo/` contém placeholders com nomes convincentes. Para comparar os modos sem
alterar a demo original, copie-a para uma pasta temporária antes de aprovar movimentos.

```bash
cp -R demo /tmp/smart-folder-demo
.venv/bin/smart-folder --path /tmp/smart-folder-demo
```

No modo por tipo, a proposta usa `PDFs`, `Planilhas`, `Imagens`, `Documentos`,
`Compactados` e `Apresentacoes`. No inteligente, o contexto dos nomes permite ao Kiro propor
categorias como `FinOps`, `Seguranca`, `Infraestrutura` e `Reunioes`.

## Testes

```bash
.venv/bin/pytest -q
.venv/bin/ruff check src tests
```

O transporte usa o SDK Python ACP oficial, hoje fixado na família `0.11.x`. A integração foi
projetada para ACP v1, compatível com o `kiro-cli acp` utilizado na validação desta PoC.

Referências: [documentação ACP do Kiro](https://kiro.dev/docs/cli/acp/) e
[SDK Python oficial](https://agentclientprotocol.com/libraries/python).

## Revisão de vínculos e organização no Google Drive

A aba **Vinculações** apresenta sugestões entre registros, com nome, CNPJ e IDs das
fontes lado a lado. **Aceitar** une os registros no consolidado; **Revisar** mantém a
decisão pendente; **Recusar** retira a sugestão e desfaz a união local anterior. Todas
as decisões são reversíveis nos filtros Aceitos/Recusados e persistem, com histórico,
em `~/.local/share/smart-folder/link-decisions.json` (permissão 600). Identidades usam
IDs estáveis. Mudança de CNPJ, referências ausentes ou conflitos entre decisões invalidam
a aceitação e exigem revisão. Aceitar exige coleta válida das três APIs.

Após aceitar um vínculo com pasta, no consolidado use **Planejar organização do Drive**.
A prévia consulta metadados ao vivo e lista cada movimento. Padrão desta versão:
`Pasta do cliente/Tipo de arquivo/Ano de criação/Mês de criação` (UTC), com categorias
PDFs, Planilhas, Imagens, Documentos, Apresentacoes, Compactados e Outros. Pode renomear
a pasta do cliente para o nome canônico, desde que não haja colisão na raiz. Não
renomeia arquivos, não lê conteúdo e preserva subpastas existentes e atalhos.

Somente marcar a confirmação e clicar **Aprovar e executar no Drive** inicia mudanças
reais via API. O plano expira em 15 minutos, é de uso único e revalida escopo, versões,
conteúdo e destinos antes das alterações. Destinos ambíguos ou arquivos de mesmo nome
impedem a execução; nenhum arquivo é excluído ou sobrescrito. Não há retry automático
de mutações. Falhas podem deixar pastas criadas ou movimentos já concluídos; a tela
mostra resultado parcial. IDs de origem/destino, criações e renomeações ficam em
`~/.local/share/smart-folder/drive-runs/` com acesso restrito, para conferência e
recuperação manual. Alterar a decisão do vínculo não desfaz movimentos físicos.

A organização é limitada aos arquivos soltos diretamente na pasta aceita, por pasta
e plano. Não percorre recursivamente pastas antigas nem consolida fisicamente pastas
duplicadas. Triskelion e Tiflux continuam somente leitura. As permissões do OAuth
existente determinam se criar/mover/renomear é permitido; o dashboard não amplia scopes.

### Histórico unificado na grade do dashboard

A aba **Alterações no Drive** (`REGISTRY_VIEWER.EXE // DATA_GRID`, porta 8766) lê
os journals tanto de `~/.local/share/smart-folder/drive-runs/` quanto de
`~/.local/share/smart-folder/organizer-runs/`. Execuções do organizador independente
aparecem com essa origem, incluindo contagens de arquivos movidos, pastas criadas e
renomeações. Mesmo ID em ambos os diretórios aparece uma vez, preferindo o arquivo
mais recente. Registros inválidos geram aviso sem ocultar os válidos.

A grade e o contador consultam o endpoint local `/api/drive/history` a cada cinco
segundos com a página visível, ao focar a janela e ao abrir a aba. Não repete chamadas
a Triskelion/Tiflux/Drive nem altera arquivos remotos. Os módulos de cadastro continuam
usando a atualização manual das APIs. As pastas mostradas no cadastro Drive são
apenas filhas diretas da raiz; pastas de tipo/ano/mês criadas dentro de clientes
aparecem nas contagens do histórico, sem serem tratadas como novos clientes.
