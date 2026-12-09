# Chat local Documenta Works — Kiro primeiro

Usuário pediu chat no navegador usando a IA da pessoa por ACP e escolheu a ordem: Kiro, depois Claude, por fim Codex. Esta entrega implementa somente Kiro, reaproveitando transporte conhecido, embeddings locais e validação de acesso da0.4.0. Próximos provedores são roadmap, não capacidades anunciadas.

## Fluxo e limites
Atalho/open → chat local (mesmo servidor de configuração) → pessoa envia pergunta conscientemente → backend faz search_context com credenciais/índice do perfil → trechos atuais autorizados → Kiro ACP escreve resposta em streaming → fontes verificadas em cartões próprios. Envio informa uso da conta/créditos Kiro. Abrir tela/status não consultaGoogle nem inicia prompt/modelo pago. Índice vazio, busca bloqueada ou zero trechos não inicia Kiro; orienta configuração/preparo.

Escolha técnica: recuperação controlada pelo backend e envio de contexto ao ACP, em vez de deixar um agente geral escolher ferramentas. Isso reaproveita o cliente ACP restrito da PoC e permite fontes independentes do texto gerado. Sem shell/fs/MCP externo no agente deste chat; preparo de índice continua separado na configuração. O chat usa as mesmas funções autorizadas do MCP, sem criar outro mecanismo de leitura.

Nova sessão ACP/provedor por turno, workspace temporário próprio, perfil dedicado sem ferramentas/MCP/resources. Nenhum trecho/answer anterior é reenviado como fonte. Até duas perguntas anteriores curtas podem contextualizar follow-up; a busca é feita novamente. Mudança de conta/pastas descarta contexto conversacional anterior. Limitação inicial: referências ao número exato de um item de resposta anterior podem exigir pergunta mais explícita.

## Transporte
KiroACPProvider.reply(prompt,on_chunk,cancel_event) é async; validaCLI2.20.1 e enginev2, cria subprocesso sem shell, inicializaACP e session/new, envia prompt somente no envio humano, transmite chunks textuais, cancela/encerra recursos em todos os caminhos. Não copiar tokens ou iniciar login automaticamente. Login Kiro permanece no cliente nativo e no mesmo ambiente/perfil da pessoa. ACP e retenção do Kiro seguem política própria; somente o aplicativo evita persistir chat. Autenticação ausente/incompatibilidade/erro são códigos controlados sem mensagens brutas/stderr/URLs deauth.

## Backend/HTTP
ChatController mantém uma conversa limitada em RAM por processo/URLlocal, um turno ativo, limite de histórico/saída, threadworker e cancel_event. Novo chat só quando o turno terminou/cancelou; callbacks vinculados ao turno para evitar atualizações atrasadas. Auditoria operacional registra chat_turn/status/ID, sem pergunta, resposta, fontes ou trechos. Falha da auditoria bloqueia execução antes da busca.

Integrar /<sessão>/chat/ e /chat/status e POST/chat/send,cancel,clear ao servidor127.0.0.1 existente, com Host/Origin/nonce/csrf, no-store, CSP e sem logsHTTP. GET não modifica dados nem inicia IA. Fontes do frontend vêm exclusivamente da busca validada; texto da IA é renderizado como texto seguro, sem aceitar HTML ou links inventados. Links de fonte somente HTTPSGoogle. Mensagens em memória até nova conversa/fechar; não usar storage ou transcrição em arquivo.

Contrato status: {provider:{id:'kiro',label:'Kiro',available,version,message}, busy,phase,messages:[{id,role,text,status,sources:[{number,name,path,url,version,readAt}],coverage}], revision,error,canSend}. POSTsend JSON{message}, cancel/clear{}, headerX-Documenta-Session. Respostas202aceita,409ocupado,400/422inválido,403origem. Pergunta até900chars (limite tokenizador ainda é112tokens), saídaaté48000chars, até32mensagens emRAM. Deadline de turno180s mais cancelamento/cleanup; buscas mantêm limites0.4.0.

## Interface
Preservar identidade atual: roxo profundo, lilás translúcido, vidro, tipografia do sistema; sem CDNs/fontes remotas. ModoOperate, conversa central, composer acessível, sugestões que só preenchem, fontes clicáveis, aviso de créditos, cancelamento e novas conversas; conexão instalada não equivale a login validado. Configurações acessíveis por ../. Mobile390px, teclado/foco, contraste, reduced-motion e fallback sem transparência.

## Entrega/validação
Versão0.5.0, dependênciaACP0.11.1, pacote/atalho/open atualizados para chat; configuração continua acessível e setup-web direto preservado. Não atualizar Claude/Codex nesta etapa. Testes RED→GREEN de controle, HTTP/CSRF, cancelamento, acesso/índicebloqueados, tool-denial, SDKstreamingfake e fonteXSS; suíte/ruff, revisão independente e inspeção visual desktop/mobile em passes limitados. Handshake/validação real sem prompt pode ser executado; não iniciar conversa paga ou Google real para homologar automaticamente. Registrar limites de autenticação/Windows/versão.

Fontes: src/smart_folder/acp_client.py (padrão existente); https://kiro.dev/docs/cli/acp/ ; https://agentclientprotocol.com/libraries/python ; helpCLI2.20.1 observado.
