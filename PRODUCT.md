# Documenta Works (`0.7.5`)

Aplicação local (Desktop Electron + servidor HTTP `127.0.0.1` + servidor MCP `stdio`) para pesquisar documentos autorizados no **Google Drive** com a própria conta do usuário e obter respostas com fontes verificáveis.

## O que a versão atual faz

- **Sincroniza metadados incrementalmente** via Google Drive Changes API (por pasta única, seleção explícita de até 100 pastas ou raízes virtuais, incluindo Shared Drives), com checkpoints retomáveis e promoção atômica.
- **Extrai texto sob demanda em memória** de 11 formatos (Google Docs, Sheets, Slides, PDF com fallback `pypdf` e OCR local, DOCX, XLSX, PPTX, Markdown, TXT, CSV até 128 MiB em streaming e JSON).
- **Indexa e busca semanticamente no dispositivo** com embeddings multilíngues ONNX locais (`paraphrase-multilingual-MiniLM-L12-v2`, 384d, FastEmbed `0.7.4`), índice vetorial criptografado com **AES-256-GCM** (`semantic-index.enc`, zero texto persistido), pontuação híbrida (cosseno + bônus lexical de título/caminho) e dupla checagem ao vivo de permissões (ACL) + SHA-256 dos trechos.
- **Responde no Chat Web e via MCP** integrando **Codex CLI**, **Claude Code CLI** e **Kiro CLI (ACP)** em modo efêmero zero-tool no chat e via servidor MCP global (`6` ferramentas auditadas) nos clientes instalados.
- **Opera 100% em modo somente leitura no Drive**, com OAuth2 Desktop PKCE, cofre nativo do sistema operacional (sem fallback em texto puro) e trilha de auditoria local sem PII com retenção de 30 dias.

Consulte [README.md](README.md), [docs/PROJETO-DOCUMENTA-WORKS.md](docs/PROJETO-DOCUMENTA-WORKS.md) e [docs/MOTOR-DE-BUSCA.md](docs/MOTOR-DE-BUSCA.md) para os detalhes completos do código e do motor de busca.
