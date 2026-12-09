# Documenta Works — interface local

Histórico: o primeiro protótipo aprovado (11/11/2026) está em `docs/prototipos/documenta-canva.html`; o design abaixo o substitui. Superfície: configuração e conversa locais, modo Operate.

## Identidade

Tema claro e escuro nas duas telas. A escolha fica em `localStorage` (`dw-theme`), com padrão do sistema e controle sol/lua. Visão geral, barra lateral e conversa usam fundos planos com neutros violetas. Os planos principais são diferenciados por tom e linha fina. Controles primários em lilás/roxo. Contraste AA verificado nos dois temas. A marca é o símbolo oficial da Dati em SVG inline (cores #6A38E8 e #5BBBEC); a referência em PNG está em `docs/marca/dati-simbolo-oficial.png`. O favicon é um SVG em `data:` (CSP `img-src 'self' data:`). Nada remoto: sem fontes, imagens ou scripts externos; fontes do sistema.

## Público leigo

- Linguagem simples, também nas mensagens do backend; termos técnicos só em "Ferramentas para a TI" e "Detalhes técnicos".
- Texto com no mínimo 14px (exceto o número de versão); resposta do chat em 16px.
- Uma ação principal por passo; o erro aparece perto da ação.
- Texto de custos e créditos fica no diálogo de ajuda ("Custos e privacidade"), não na tela.

## Navegação comum

A navegação da tela inicial oferece Visão geral, Conversa, Configuração e Ajuda da TI. O chat permite retornar à Visão geral e editar as pastas pelo escopo exibido. Em telas pequenas, a navegação fica no rodapé.

## Visão geral e configuração

- Com configuração salva, abra a Visão geral. Mostre a última coleta, o estado da busca e o acesso direto à conversa conforme a disponibilidade.
- Mostre a ação de retomar a coleta, conferir acesso, preparar a busca ou atualizar os documentos conforme o estado. Deixe os códigos de falha e a opção de refazer a coleta completa dentro de Ver detalhes.
- Exiba a contagem e o tempo da preparação. Anime o indicador apenas durante a atividade e use uma barra indeterminada quando o total for desconhecido.
- Em Configuração, mantenha as etapas Arquivo da empresa, Conta Google e Pastas do Drive. Avance depois de receber a configuração ou conectar a conta. Permita seleção explícita, busca de pastas e inclusão por link.
- Em Ajuda da TI, abra uma tela dedicada à instalação e à integração com a IA. O uso do conector em outra IA fica em um controle expansível na Visão geral.

## Chat

- Três colunas: trilho | conversa | painel Fontes (a partir de 1100px).
- Respostas em Markdown renderizado por código próprio em DOM (sem `innerHTML`); links só para Docs/Drive validados; citações [n] clicáveis; primeiro parágrafo destacado.
- Fontes como cartões com ícone por tipo (Documento, Planilha, Apresentação, PDF).
- "Pensando" com três pontinhos.
- Enter envia e Shift+Enter quebra linha; no celular, Enter quebra linha.
- Estado vazio enxuto: título + 3 sugestões; a dica fica no placeholder.
- Aviso de leitura parcial; "Ler o próximo documento (3 de 3)", com o mesmo texto no botão e na mensagem.
- "Copiar resposta" copia texto limpo; "Abrir documento".
- "Nova conversa" com desfazer por 5s; caixa bloqueada, com explicação, quando não dá para enviar; "Procurando em:" mostra o escopo.

## Acessibilidade

Respeitar `prefers-reduced-motion` e redução de transparência; fallback opaco sem `backdrop-filter`; contraste AA nos dois temas; alvos de toque ≥44px; teclado com foco preservado; sem `alert`/`confirm` (confirmações inline ou dialog).
