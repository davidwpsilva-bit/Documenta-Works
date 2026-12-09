# Progresso do preparo semântico

Pedido: tornar visível o carregamento e saber se o preparo concluiu. Implementação mantém a interface e o lote existentes. Indicador meramente animado não informa avanço; por isso callbacks do núcleo fornecem etapas e contagens reais. Painel inline não bloqueia navegação. Não estima prazo ou porcentagem global.

Contrato: semanticProgress em status local; contagens, fase, tempo decorrido e segundos sem eventos. Nenhum nome, trecho ou credencial é transmitido no progresso. Carregar modelo usa indicador indeterminado; embeddings mostram trechos do documento atual e verificação mostra avanço da etapa. Complete, partial e error sempre encerram animação. Mais de 45 segundos sem evento informa demora sem afirmar travamento. Processamento existente e checkpoints são preservados; nova interface exige novo processo.
