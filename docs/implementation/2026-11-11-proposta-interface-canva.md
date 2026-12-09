# Proposta de interface — referência Canva

Data: 2026-11-11, America/Sao_Paulo.
Projeto: /home/davidwp/smart-folder-local-only.
Estado: proposta para aprovação; produto ainda não alterado.

## Objetivo e referência

Adaptar a tela local à referência PDF do usuário: fundo roxo profundo, luzes difusas discretas nas bordas, marca no topo, três cartões lilás arredondados e bastante espaço livre. Preservar todas as funcionalidades atuais de setup_page.py e browser_setup.py, sem mudar autenticação, escopo autorizado ou armazenamento.

## Organização proposta

- Passo 1, Configuração TI: estado do cliente OAuth e envio do JSON Desktop da empresa.
- Passo 2, Sua conta Google: escolha da IA, e-mail esperado, conexão e continuação do login Google. Manter acesso à opção de copiar o endereço local para o navegador usado pela pessoa.
- Passo 3, Pastas do Drive: escolha explícita entre escopo completo, compartilhados, Meu Drive ou pasta específica; lista e cartões de pastas compartilhadas, atualização dessa lista, link externo do Drive e entrada por link/ID. Preparação da busca e progresso com pastas, arquivos, pendências e pasta atual.
- Retomada: continuar configuração salva, data da coleta, acesso validado nesta sessão, atualização do inventário, alteração de conta/pasta e uso na IA.
- Uso na IA: instruções conforme CLI/aplicativo, comando e cópia, com lembrete de aprovação do MCP no aplicativo.
- Diagnóstico e integração: área expansível com verificar instalação, preparar IA globalmente e resultados independentes. Erros e login pendente continuam evidentes fora da área recolhida.
- Cabeçalho/rodapé: versão, conexão, encerramento, limites do produto e links de ajuda.

## Abordagens

Recomendada: três cartões compactos selecionam um painel de detalhes abaixo. Acomoda o passo 3 sem esticar os três cartões e mantém a referência visual. Alternativa: controles expansíveis dentro de cada cartão, com maior densidade e alturas desiguais. A escolha ainda pertence ao usuário.

## Comportamento e validação

Manter o HTML/CSS/JavaScript autocontido e as rotas existentes. Estados: pendente, em execução, concluído e erro; não confundir inventário pronto com MCP conectado. Não selecionar automaticamente escopo amplo. Teclado, foco visível, contraste, redução de movimento e cartões empilhados em telas menores. Validar controles e ações existentes, estados sintéticos e capturas desktop/mobile, sem OAuth real nem alteração de configuração pessoal. Não reconstruir nem sobrescrever ZIPs 0.3.1 nesta alteração de interface.
