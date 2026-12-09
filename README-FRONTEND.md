# Documenta Works 0.6.4 + redesign — Kit isolado de Front-end

**Versão do kit:** 0.6.4 + redesign.

## O que mudou nesta versão

- Novo visual: fundo roxo com luzes difusas, vidro lilás, símbolo oficial da Dati em SVG inline e favicon SVG `data:` (ver `DESIGN.md`).
- Linguagem simples para público leigo; termos técnicos apenas em "Ferramentas para a TI"/"Detalhes técnicos".
- Navegação Conversa / Configuração na barra lateral (tablet: controle segmentado; celular: abas fixas no rodapé).
- Configuração: passos verticais com linha de progresso, boas-vindas na primeira visita, área de soltar arquivo, login guiado, galeria com "Selecionar/✓ Selecionada", barra de seleção sticky, "Tudo pronto!" que leva ao chat, ajuda em dialog e "Fechar configuração" com confirmação inline.
- Chat: trilho | conversa | painel Fontes, citações [n] clicáveis, aviso de leitura parcial, Copiar resposta / Abrir documento, "Nova conversa" com desfazer de 5s, caixa bloqueada com explicação, "Procurando em:" e ajuda.
- Acessibilidade: reduced-motion, reduced-transparency, fallback sem backdrop-filter, alvos ≥44px, sem alert/confirm.

Este pacote contém apenas os arquivos do projeto necessários para redesenhar e testar as telas do **Documenta Works** de forma 100% isolada (sem login Google real, sem Kiro CLI pago e sem interferir no ambiente de testes principal).

## 1. Onde está o front-end

- **Tela de Conversa (Chat Web):** `src/documenta_works/chat_page.py` (constante `PAGE`)
- **Tela de Configuração / Índices / Pastas:** `src/documenta_works/setup_page.py` (constante `PAGE`)
- **Diretrizes de design e acessibilidade:** `DESIGN.md`
- **Protótipo de referência:** `docs/prototipos/documenta-canva.html`

> **Importante:** o servidor Python serve cada página como HTML único autocontido (sem assets remotos, sem CDN, sem fontes externas) e injeta o token da sessão substituindo `__SESSION__` no CSP `nonce="__SESSION__"` e na constante `token = "__SESSION__"`.

## 2. Pré-requisitos na máquina dela (Python 3.12+)

Em uma virtualenv isolada:
```bash
python3 -m venv .venv
source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -c packaging/agent/requirements.lock cryptography keyring mcp google-auth google-auth-oauthlib agent-client-protocol pytest requests
```

## 3. Como visualizar e testar ao vivo sem conta Google

Dentro da pasta extraída:

```bash
# Tela do Chat (abre um servidor local sintético com respostas e fontes simuladas)
PYTHONPATH=src:tests python3 tests/chat_ui_fixture.py

# Tela de Configuração / Pastas / Progresso
PYTHONPATH=src:tests python3 tests/setup_ui_fixture.py
```

Cada comando imprime uma URL local (`http://127.0.0.1:<porta>/<sessao>/...`) para abrir direto no navegador.

## 4. Contratos HTTP com o backend (`src/documenta_works/browser_setup.py`)

Todas as requisições `GET` e `POST` usam o prefixo de sessão `/<session>/`.
Toda requisição `POST` exige:
- Header `Content-Type: application/json`
- Header `X-Documenta-Session: <session>` (o mesmo `token` injetado em `__SESSION__`)
- Origem `http://127.0.0.1:<porta>`

### Rotas do Chat (`/chat/`)
- `GET /<session>/chat/` — HTML do chat (`chat_page.py`)
- `GET /<session>/chat/status` — estado atual (`provider`, `busy`, `phase`, `messages`, `revision`, `error`, `canSend`)
- `POST /<session>/chat/send` — body `{"message": "..."}` (1 a 900 chars)
- `POST /<session>/chat/cancel` — body `{}`
- `POST /<session>/chat/clear` — body `{}`

Campos relevantes de cada fonte em `message.sources`:
- `number`, `name`, `path` (array), `url` (`https://docs.google.com/...` ou `https://drive.google.com/...`), `version`, `readAt`
- Opcionais: `modifiedTime`, `formatLabel` (`"Google Docs"`, `"Google Sheets"`, `"Google Slides"`, `"PDF"`, etc.), `contentRead` (`false` quando for referência somente de metadados)

### Rotas de Configuração (`/`)
- `GET /<session>/` — HTML de configuração (`setup_page.py`)
- `GET /<session>/status` — estado completo (OAuth, seleção de pastas, `syncProgress`, `semanticProgress`, `diagnosticChecks`, etc.)
- `POST /<session>/{configure,connect,restore,sync,index,diagnose,repair,shared,browse,selection,close}`

## 5. Regras de segurança e testes obrigatórios do front-end

- **Nunca usar `innerHTML` / `insertAdjacentHTML`** com dados vindos de documentos, nomes de arquivo, caminhos ou respostas da IA: use sempre `textContent` (`text()` / `element()`).
- **Validar URLs** de fontes antes de montar `<a href>` (somente `https:` em `docs.google.com` ou `drive.google.com`).
- **Manter os IDs e atributos de acessibilidade** esperados pelos testes (`#status`, `#error`, `#messages`, `#message`, `#send`, `#cancel`, `#clear`, `#empty`, etc.).
- A CSP em `browser_setup.py` passou a ter `img-src 'self' data:` (apenas para o favicon SVG embutido).
- Rodar a validação automatizada (`tests/test_page_markup.py` verifica o balanceamento de tags das páginas):

```bash
PYTHONPATH=src:tests pytest tests/test_chat_page.py tests/test_chat_http.py tests/test_agent_browser_setup.py tests/test_page_markup.py
```

No Windows use ponto e vírgula: `PYTHONPATH=src;tests`.

### Notas conhecidas

- `test_chat_send_rejects_cross_origin_and_missing_nonce` pode falhar de forma intermitente no Windows (WinError 10053); já existia no kit original.
- `tests/test_semantic_context.py` falha no Windows por encoding cp1252 (também pré-existente).
- Os scripts `tools/check_*_ui.cjs` precisam de Playwright instalado. A tela de boas-vindas aparece na primeira visita; o check pode precisar definir `localStorage['dw-welcome-dismissed']='1'` antes de interagir.
