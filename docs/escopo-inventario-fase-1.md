# Escopo do inventário — Fase 1

Alinhamento registrado em 03/11/2026, America/Sao_Paulo.

## Raiz atual

[Clientes - Documentação Técnica](https://drive.google.com/drive/folders/0B8P-Xu51RvM-Zmw5NGhxeEZGcUU), incluindo suas subpastas alcançáveis pela credencial autorizada. A coleta é recursiva e somente de metadados. Atalhos são contabilizados, sem seguir seus destinos. Cobertura completa é limitada a esse alcance; não significa acesso universal.

## Outras pastas e Drives

O solicitante confirmou que existem outras raízes e esclareceu que entram somente depois da Fase 2. Portanto, não integram o levantamento atual da Fase 1. Os respectivos links ainda não foram fornecidos e não foram procurados ou acessados para ampliar o escopo.

## Metadados

O coletor solicita ID, nome, tipo, caminho, pasta de cliente, versão, criação, modificação e URL de visualização. Datas são valores da API, mantidos em ISO 8601 UTC; não são inferidas pelo nome. Se a API não devolver uma data, o registro usa null e sinaliza o campo em missingFields. A URL é a webViewLink da API ou um endereço derivado do fileId, com a origem registrada em urlSource. Nenhuma permissão é concedida pelo link.

Saída: `src/smart_folder/panel_data/inventory_latest.json`. A gravação usa arquivo temporário e substituição atômica. Os temas e indicadores do portal são recalculados a partir desse arquivo; o botão Atualizar APIs continua sendo uma atualização cadastral, não o disparo da varredura recursiva.

Este alinhamento não altera a base histórica de clientes ativos, não confirma contratos atuais e não representa aceite final da Fase 1 pelo responsável do projeto.
