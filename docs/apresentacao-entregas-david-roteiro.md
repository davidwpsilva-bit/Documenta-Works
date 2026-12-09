# Documenta Works — roteiro para apresentar as entregas técnicas

Apresentação complementar de 04/11/2026, com dados da coleta de 03/11. Foco: mostrar implementação, motivo e evidência de cada entrega, dentro do contexto do mapeamento da Fase 1.

## Abertura sugerida

“Quero complementar os indicadores mostrando o trabalho técnico que permitiu chegar até eles. Além do levantamento, construí um ambiente local para integrar, conferir e revisar os dados. Também preparei uma demonstração de consulta para mostrar uma aplicação prática do inventário.”

## Sequência dos slides

1. **O trabalho por trás dos números:** apresente o objetivo e a aplicação local.
2. **O que implementei:** conecte cada entrega ao problema que ela resolve.
3. **Caminho até os dados:** explique fontes, preservação de IDs, critérios de associação e revisão humana. Atualizar cadastros é diferente de varrer o acervo.
4. **Metadados:** use o arquivo Softplan para mostrar nome, pasta, criação, modificação, tipo e link. Todos os 1.500 arquivos possuem datas e URL retornadas pela API; o conteúdo não foi lido.
5. **Resultados:** explique 641 pastas/1.500 arquivos, 558 em pastas identificadas de 47 clientes da base histórica de 205. As associações são pela pasta e os temas pelo título. Não declare contrato atual confirmado.
6. **Portal:** mostre as abas de capturas e, se o portal estiver ativo, abra a demonstração local. A revisão de vínculos permite aceitar, revisar e recusar; os IDs originais são preservados. Filtro vazio não comprova ausência de todos os casos históricos.
7. **Organização:** diferencie inventário de movimentação. Os testes de 29/10 foram Softplan9arquivos/11pastas e3Corações4/10, após aprovação; não houve reorganização completa do Drive.
8. **Agente:** apresente como demonstração adicional, com pesquisa sobre metadados. Alterne entre Cervello e Escudo. Escudo mostra confirmação humana diante de nome ambíguo. Não descreva como RAG de conteúdo.
9. **Consumo:** use os números exibidos nas capturas, distinguindo agente padrão e dedicado. Clientes, perguntas e histórico diferem; a hipótese de menor exploração não comprova economia média. O0,00 exibido não comprova gratuidade.
10. **Fechamento:** recapitule entregas demonstráveis e decisões necessárias para fechar a fase. Não confunda protótipo operacional com aceite final do projeto.

## Fechamento sugerido

“O resultado técnico é um inventário rastreável, um portal para validar as informações e uma demonstração de consulta baseada nesses dados. O próximo alinhamento é sobre critérios finais, contagem por empresa e entrega compartilhada. O agente mostra uma possibilidade de uso; o foco da fase continua sendo o mapeamento.”

## Arquivos e uso

- HTML: `apresentacao-entregas-david.html`. Setas/espaço para navegar, F para tela cheia, abas nas capturas, Fontes/ajuda para limites.
- PDF: `apresentacao-entregas-david.pdf`, dez páginas, versão estática.
- Capturas e fontes estão incorporadas ao HTML; funciona offline. Links localhost precisam do portal em execução na máquina do operador. Nenhum serviço externo, API cadastral ou modelo foi consultado para gerar este material.
- A apresentação anterior e o PDF de Reunião2 foram preservados. Esta versão é um complemento técnico independente.
- Gerador: `tools/build_entregas_presentation.py`, baseado na identidade e em evidências da apresentação anterior. QA: `tools/check_entregas_slides.cjs`.

## Seção de continuidade acrescentada em 04/11/2026

A apresentação agora tem22slides/páginas. Slides1–10 preservados; slides11–22 são proposta futura, identificada como não implantada. Botões Entregas/Continuidade saltam entre os dois blocos. Use a segunda parte apenas quando couber discutir próximos passos.

11. **Pastas e recuperação:** cliente/ano/mês organiza a navegação; perguntas por assunto precisam de catálogo e índices.
12. **Comparação:** notas1–5 são avaliação analítica fornecida para debate, não benchmark; maior complexidade significa maior esforço.
13. **Localização e temas:** exemplo fictício de pastas/nomes e assuntos multivalorados; não impor movimento ao acervo.
14. **Identidade/descrição/datas:** distinguir IDs, tipo e assuntos; data documental/vigência não são automaticamente datas do Drive.
15. **Versão/acesso/reprodutibilidade:** client_id não concede acesso; considerar ACLs, retenção, pipeline e modelo.
16. **Trechos:** documentos longos podem exigir assuntos por chunk; tamanho/sobreposição serão medidos.
17. **Arquitetura:** ingestão autorizada em segundo plano; consulta lexical+semântica com filtros, ranking e fonte.
18. **Exemplo híbrido:** separar filtros exatos, termos e conceitos em pergunta fictícia sobre aditivos/reajuste.
19. **Custo/governança:** processamento incremental, versões, propagação de revogação/exclusão e retenção contextual.
20. **Plano:** aproveitar inventário existente; autorizar conteúdo e mapear identidade/acesso antes de indexar.
21. **Piloto:** perguntas de referência, precisão/recall/ranking, latência, custo e testes de segurança. Nenhuma meta acordada.
22. **Fontes:** referências primárias verificáveis; estudos sem identificação no texto recebido não foram usados como comprovação.

Apoio detalhado: organizacao-pastas-metadados-rag.md. As fontes verificadas não comprovam configuração real no nosso ambiente. CONARQ/e-ARQ foram usados como referências documentais, sem presumir obrigação normativa geral ao projeto.
