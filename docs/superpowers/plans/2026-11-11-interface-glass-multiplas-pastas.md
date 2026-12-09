# Interface glass e múltiplas pastas — plano

Objetivo: aplicar o protótipo aprovado em docs/prototipos/documenta-canva.html à tela real, preservando autenticação, diagnóstico, retomada, validação online e armazenamento nativo.

Execução autorizada pelo usuário: implementar nesta sessão. Não há repositório Git nesta pasta; preservar fontes anteriores em arquivo local e artefatos publicados sem sobrescrita.

Arquitetura: navegador paginado de metadados via Drive; seleção explícita persistida como raiz sintética determinística. Adaptador apresenta apenas as raízes selecionadas, reutilizando traversal e busca com validação atual da cadeia de pais. Configurações de raiz única continuam válidas. UI autocontida com CSP e rotas loopback existentes.

- [x] Testar e implementar conjunto de raízes: deduplicação, limites, sobreposição, revogação, movimento fora do escopo, isolamento e persistência das resource keys no cofre.
- [x] Testar e implementar listagem paginada de pastas do Meu Drive, compartilhadas e subpastas. Excluir lixeira e atalhos; não ampliar seleção ao navegar.
- [x] Integrar layout aprovado, galeria e links múltiplos às ações reais; manter progresso, erros, retomada, diagnóstico no passo 1, preparação global e instruções da IA.
- [x] Validar testes completos, Ruff, fluxo HTTP real com Google sintético e capturas desktop/mobile. Não executar OAuth nem alterar instalação pessoal.
- [x] Publicar artefatos locais 0.3.2, atualizar ajuda e registrar evidências. Confirmar hashes anteriores antes/depois.

Foco de revisão: conjunto vazio/inválido, pasta revogada ou movida, paginação incompleta, caracteres hostis nos metadados, atualização de raiz única e falha parcial sem perder inventário/configuração anterior. Não declarar conexão MCP na IA nem Windows/OAuth homologados por simulação.

Validação final: 440 testes, Ruff e fluxo HTTP/CSP sintético passaram. Revisão independente: foco de teclado corrigido RED→GREEN; nenhum achado de escopo/vazamento. Relatório: docs/implementation/2026-11-11-interface-glass-multiplas-pastas-032.md. Sem commits porque a pasta não tem Git.
