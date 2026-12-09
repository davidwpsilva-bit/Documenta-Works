Data: 2026-11-17T09:44:03.639601-03:00

# Documenta Works 0.6.14 — instalador com correções do RAG e continuidade de cliente

Projeto: /home/davidwp/smart-folder-local-only
Evolui [[2026-11-17-094138-codex-documenta-chat-cliente-persistente]] e [[2026-11-17-091707-codex-documenta-rag-versao-atual]].

## Resultado
Instalador gerado: dist/documenta-works-installer-0.6.14.zip
Wheel: dist/release-0.6.14/documenta_works-0.6.14-py3-none-any.whl
Versão atualizada em src/documenta_works/__init__.py, identificação ACP em kiro_chat.py, packaging/agent/pyproject.toml, scripts/bootstrap_install.py e expectativas do teste do instalador. Inclui releitura autorizada de versões atuais, limite de candidatos por documento distinto, síntese com fontes e escopo de cliente persistente no chat, expansão e metadados.

## Validação
Suíte completa: 792 passed in 57.83s, via PYTHONPATH=src .venv-agent/bin/pytest -q. Ruff 0.15.0 passou em src/documenta_works, bootstrap_install e testes alterados. Build wheel offline com staging allowlisted e build_installer_bundle. verify_bundle do instalador confirmou checksums e wheel. Cinco módulos principais dentro do wheel comparados byte a byte aos fontes. Integridade CRC do ZIP verificada. Pacote segue estrutura da versão 0.6.13, sem OAuth incorporado, sem dados ou credenciais do ambiente de teste.

## Limites
Esta etapa gerou o pacote; não realizou instalação nativa Windows nem nova inferência Kiro. O runtime de teste permanece nominalmente 0.6.13 com patches locais aplicados nas etapas anteriores. O ZIP 0.6.13 foi preservado. Arquivo SHA256 ao lado do novo ZIP permite verificar a distribuição local.

SHA256: fbfe23fcd043154ed0235fba694cf32409f5761d4ced78b6f967135a238a2fa6
Tamanho: 258938 bytes.
