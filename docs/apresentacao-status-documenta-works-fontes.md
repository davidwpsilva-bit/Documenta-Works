# Apresentação de status — fontes e uso

Data: 03/11/2026, America/Sao_Paulo.

## Arquivos

- `apresentacao-status-documenta-works.html`: dez slides autossuficientes, azul-marinho, formato 16:9, fontes e capturas incorporadas. Sem chamadas automáticas de API.
- `apresentacao-status-documenta-works.pdf`: cópia estática de dez páginas.
- `assets-status/`: três capturas reais e imagens de validação. Não precisam acompanhar o HTML, pois as imagens já estão incorporadas nele.

## Fontes de cada grupo de informação

1. Inventário documental: `../src/smart_folder/panel_data/inventory_latest.json`, collectedAt `2026-11-03T17:02:52.372186+00:00` (14:02 −03). 641 pastas, 1.500 arquivos únicos, nove atalhos não seguidos, zero erros/pastas pendentes. Todos os arquivos possuem criação, modificação e URL retornadas pela API.
2. Indicadores: `../src/smart_folder/analytics_panel.py`, `panel_data/folder_associations.json` e `base.json`: 558 arquivos em pastas identificadas de 47 clientes da referência histórica de 205; 81 arquivos ainda classificados como revisáveis no mapa histórico. Aceite humano não foi utilizado para inventar novas associações nessa estrutura de dados. Temas calculados a partir dos títulos, com sobreposição, sem leitura do conteúdo.
3. Cadastros e capturas: `/api/state` do portal em 03/11. Snapshot das telas: Triskelion432, Drive157 pastas diretas, TiFlux689; horários de atualização cadastral13:19 −03, indicados nos slides e nas capturas. Esses totais não são clientes únicos nem contratos ativos. Após reativação do portal para a demonstração, uma nova consulta trouxe TiFlux690; as capturas preservam o snapshot explicitamente datado, não são um espelho vivo da API.
4. Referência de atividade: planilha `smart-folder-acp/reports/clientes_nao_localizados_base_ativa_2026-10-28.xlsx`, referência205 do snapshot Triskelion26/10; critério monitoramento e/ou FinOps. Último bloqueio contratual TiFlux /contracts observado30/10; não retestado para a apresentação.
5. Exemplo real de metadados: `Kickoff_Produto_FinOps_Softplan.pptx`, na pasta Softplan, selecionado no inventário; datas convertidas para São Paulo. Conteúdo não aberto.
6. Testes de organização: journals locais `~/.local/share/smart-folder/organizer-runs/a5ba8c852fed4988b97e9e86df5a889a.json` e `drive-runs/650b187fbaef4b14b30b531add4ae293.json`, de29/10. Softplan9 arquivos/11 pastas, 3 Corações4/10. Não confundir com total do inventário ou com lote histórico56 do MyDrive.
7. Status: `../reports/status-alinhados-trello-clickup-2026-11-03.md` e releitura remota das ferramentas: 20 subtarefas operacionais,16 concluídas/2 em andamento/2 a fazer.80% é proporção de tarefas, sem representar aceite final da Fase1.

## Integração com o portal

Botões abrem `http://localhost:8886/?module=analytics`, `?module=links` ou `?module=drive-history`. O frontend agora aceita módulo inicial validado contra os módulos existentes. O portal precisa estar em execução na máquina do operador; o HTML continua legível sem ele. Não foi utilizado iframe porque o portal bloqueia enquadramento por CSP, proteção mantida.

Pequenos ajustes para refletir a coleta: rótulo de cobertura agora depende de inventoryComplete; texto de inventário não diz parcial incondicionalmente; removida porta antiga8766 do cabeçalho.

## Validação

Chromium: oito slides, navegação, abas de capturas, ajuda, imagens incorporadas e link direto para o painel funcional; nenhum erro JavaScript ou transbordamento detectado. Canvas16:9 confirmado em desktop e viewport390×844. Revisão visual de slides1/3/6/8. PDF confirmado com oito objetos de página. Detector Impeccable executado, sem achados no fallback regex; dependências do parser estavam indisponíveis, portanto ele não comprova auditoria completa de contraste. Frontend do portal passou node --check.

## Uso

Setas ou espaço avançam slides. F ativa tela cheia; E habilita edição de títulos. “Baixar edição” salva outra cópia HTML. “Fontes / ajuda” explica datas, fontes e limites. O PDF não oferece abas ou edição interativas. Nenhuma publicação externa realizada.

## Capturas Kiro e consumo observado

Adicionados slides8 e9 com Screenshot_14.png e Screenshot_15.png fornecidas pelo solicitante, preservadas em assets-status/kiro-question.png e kiro-answer.png e incorporadas no HTML. Tela exibe Credits1.58 e Time47s: consumo de1,58 créditos e47 segundos em uma execução observada, não média/tokens/reais. Usuário informou agent documenta-works not found, using kiro_default. Logo, captura não comprova execução do perfil dedicado e medição não é atribuída a ele. Aviso6MCPfailures preservado, sem diagnóstico individual. Afirmações da resposta sobre tickets não foram revalidadas ou promovidas a dados confirmados do conector dedicado. Nenhuma sessão Kiro nova executada nesta atualização.

HTML e PDF agora têm dez slides/páginas. Chromium: dez slides sem overflow ou erroJS, imagens carregadas, navegação e abas funcionais,16:9 mantido em viewport móvel; slides8/9 inspecionados visualmente.

## Atualização: comparação sem e com o agente

A pedido do solicitante, teste1,58créditos/47s identificado expressamente como sem o agente dedicado, usando kiro_default. Novas capturas17/18 identificadas pelo solicitante como testes com o agente: Cervello0,22crédito/14s (8 correspondências,5 exibidas); SistemaEscudo/Evolke0,02/8s para esclarecer identidade, seguido de0,00exibido/4s após confirmação para a pasta Escudo. O valor0,00 é apenas leitura da interface e não comprova gratuidade. Capturas originais preservadas em assets-status/kiro-agent-cervello.png e kiro-agent-escudo.png e incorporadas ao HTML.

Slides10/11 apresentam as novas capturas e12 compara os resultados. Não calculada economia média nem fator causal: perguntas/clientes/históricos diferentes. Confirmado no código: somente3 ferramentas dedicadas, filtro em Python por cliente/tema e limite padrão5. Hipótese arquitetural: esse desenho pode reduzir exploração e contexto retornado; trajeto e tokens do teste sem agente não foram medidos. Modelo, esforço, histórico/cache e extensão das respostas não foram controlados.

Fonte oficial consultada03/11/2026: [Kiro — Related questions](https://kiro.dev/docs/billing/related-questions/), sobre créditos como unidade de trabalho, influência de modelo/contexto/saída e reutilização/cache. As capacidades gerais do produto não comprovam uso de cache ou modelo específico nestes testes. Não feita conversão monetária ou nova execução de modelo.

Versão atual:13slides no HTML e13páginas no PDF. Chromium: navegação,abas,ajuda e imagens carregadas; zero errosJS/overflow;16:9 em desktop eviewport390×844. Slides10/11/12 inspecionados visualmente. Os testes de agente foram executados pelo solicitante, conforme evidência enviada, e não pelo assistente nesta atualização.
