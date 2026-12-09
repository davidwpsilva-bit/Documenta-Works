# Documenta Works 0.3.2 — interface aprovada e múltiplas pastas

Data: 2026-11-11, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.

## Entrega

Aplicado o protótipo aprovado à tela real: marca no topo sem banner, passos compactos, liquid glass roxo, diagnóstico/integração dentro do painel do passo 1, galeria de pastas selecionáveis e cartão de links/IDs. Mantidos OAuth, retomada, preparação global, instruções da IA, erros e progresso real com contagens; progresso indeterminado evita uma porcentagem enganosa por fila variável.

O backend lista páginas de até 100 pastas do Meu Drive, compartilhadas ou de uma subpasta. O filtro por nome é local às páginas já carregadas. Até 100 raízes explícitas podem ser combinadas; links com resourcekey guardam somente a referência no JSON e a chave no cofre. O conjunto possui ID determinístico e reaproveita sincronização atômica e validação online de ancestrais. Sobreposições não duplicam arquivos. Configurações anteriores continuam válidas. Não foi alterada instalação pessoal, cofre, serviço de sistema ou integração global real nesta implementação.

## Fontes alteradas

- src/documenta_works/setup_page.py: interface real e controles.
- src/documenta_works/browser_setup.py: navegação, sincronização de múltiplas raízes e estado da tela.
- src/documenta_works/folder_scope.py: fronteira explícita e verificação atual de raízes.
- src/documenta_works/drive.py: listagem paginada de pastas.
- src/documenta_works/config.py: restauração de conjuntos e referências do cofre.
- src/documenta_works/request_audit.py: categoria browse, sem nomes/links em diagnósticos.
- Versão em __init__.py, packaging/agent/pyproject.toml e scripts/bootstrap_install.py: 0.3.2.
- DESIGN.md, docs/AJUDA-PARA-IA.md e docs/INSTRUCOES-PARA-IA.md: comportamento e limites atuais.

## Validação

- `PYTHONPATH=src .venv-agent/bin/python -m pytest -q`: **440 passed in 20.16s** na execução final.
- `.venv-agent/bin/python -m ruff check src/documenta_works scripts tests`: **All checks passed**.
- Testes novos: limites/deduplicação do conjunto, revogação e movimento para fora do escopo, sobreposição e preservação do snapshot, restauração do cofre, navegação sem mudança de autorização e atualização 0.3.0/0.3.1 → 0.3.2.
- `tools/check_setup_ui.cjs` + `tests/setup_ui_fixture.py`: servidor HTTP/CSP real com Google sintético, importação OAuth sintética, conta sintética, diagnóstico, paginação, seleção entre páginas, deduplicação, vazio com links acessíveis, sync e configuração reais no diretório temporário, teclado e mobile 390px sem overflow.
- Revisão independente encontrou perda de foco ao selecionar/remover cartões. Reprodução por Enter falhou antes da correção e passou depois; foco também permanece após polling. Revisão não encontrou vazamento por revogação nem ampliação de escopo.
- Capturas desktop 1440×1000 e mobile 390×844 inspecionadas; o layout mantém a direção aprovada.
- Wheel comparado byte a byte aos módulos da fonte; extraído em diretório temporário, iniciou MCP stdio e descobriu exatamente find_documents, list_clients e inventory_status, sem chamar Google ou modelo.
- CRC dos ZIPs e os 24 hashes do manifesto interno conferidos. Quatro ZIPs 0.3.0/0.3.1 com hashes anteriores preservados.

O detector visual sinalizou Arial no símbolo +; foi substituído pela fonte herdada. O detector não é prova de acessibilidade ou contraste; as verificações citadas são de Chromium e não homologam outros navegadores.

## Artefatos

- dist/documenta-works-installer-0.3.2.zip — SHA-256 `7d59c12a4ffeccc29dba06368f09c046237ed8e4123baf7dec88c2eb6cbd7996`.
- dist/documenta-works-entrega-0.3.2.zip — SHA-256 `5908d413f34b9cb636cff899f79b8241b1d5ed421721903384fa6170e0ecba2e`.
- Checksums em dist/SHA256SUMS-0.3.2 e dist/SHA256SUMS-entrega-0.3.2.
- Wheel em dist/agent-0.3.2/documenta_works-0.3.2-py3-none-any.whl.

Pacotes genéricos sem cliente OAuth corporativo, credenciais ou dados pessoais. Nenhuma publicação externa foi executada.

## Limites e retomada

Instalação real em Windows, consentimento Google e conexão dentro de uma sessão de IA continuam pendentes. O runtime já instalado não é atualizado ao editar a fonte: executar o instalador 0.3.2 para usar esta versão. Depois de salvar múltiplas raízes, versões antigas não compreendem o conjunto; antes de um rollback para 0.3.1, reconfigure raiz única usando a versão nova. Os runtimes e inventários anteriores permanecem separados.

Plano: docs/superpowers/plans/2026-11-11-interface-glass-multiplas-pastas.md. Não há Git nesta pasta; fontes anteriores foram preservadas em /tmp/documenta-works-before-032.tar.gz para comparação durante a revisão. Esse backup temporário não substitui versionamento durável.
