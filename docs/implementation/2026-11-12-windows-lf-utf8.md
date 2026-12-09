# Documenta Works 0.3.6 — correções Windows LF e UTF-8
Data: 2026-11-12T10:53:40.632379-03:00. Projeto /home/davidwp/smart-folder-local-only.
Relato do usuário: instalação remota Claude Code no Windows só concluiu após correções manuais newline LF no agente e UTF8 na leitura do inventário; segunda tentativa levou 3s sem recoleta, config persistido, pending removido, MCP ok. São evidências relatadas, não acesso remoto desta sessão.
Código conferido confirmou ambos defeitos: assistants.write_owned_text usava fdopen sem newline; browser_setup.sync integration_only lia inventory_latest.json sem encoding e capturava falha com fallback para sync completo.
Corrigidos newline="\n" e encoding="utf-8". Adicionada proteção: integração pendente sem inventário completo reutilizável gera SetupUIError explícito sem nova coleta silenciosa. Problema de reserialização Claude sem newline final pode ainda regravar agente, mas LF determinístico evita divergência de hash.
Validação: suíte fonte 497 passed in 26.18s; após inclusão de regressão de gravação simulando Windows e exigência de UTF8 no teste de integração, módulo dirigido 20 passed in 2.73s; Ruff passou. ZIP CRC, checksums internos e paridade de todos módulos do wheel conferidos. Sem Windows nativo nesta sessão, nem atualização da instalação remota.
Reconstruído dist/documenta-works-installer-0.3.6.zip; anterior preservado em backup-windows-036 com timestamp. SHA256 novo: 0ed2ae4ea0bcd3220506a687ef0a4d25c84d3e613af6f680eadc443f2873ebc5.
Evolução de [[2026-11-12-103020-codex-documenta-diagnostico-retomada-windows]].
