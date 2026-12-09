# Documenta Works 0.2.10 — reaproveitar perfil Chrome existente

Data: 10/11/2026, America/Sao_Paulo. Projeto: /home/davidwp/smart-folder-local-only.

## Problema observado e limites da investigação

Usuário relatou Chrome aberto como se fosse outro perfil. Inspeção confirmou `webbrowser.open` sem seleção de perfil no bootstrap, reabertura da janela, setup-web e OAuth. Isso explica a falta de preferência corporativa; não comprova que o aplicativo tenha criado um novo perfil no computador do usuário. O sintoma real de Windows não foi reproduzido nesta sessão.

## Alteração

Novo módulo stdlib `src/documenta_works/browser_launcher.py`, reutilizado pelo runtime e copiado de forma allowlisted e com hash para o bootstrap. Consulta somente `Local State` (IDs de diretório, rótulos de conta, último perfil e perfis recentemente ativos), validando diretórios existentes Default/Profile N. Não lê bases de cookies, senhas ou tokens, não edita perfis e não cria `user-data-dir` temporário.

Preferência: e-mail exato informado > conta @dati.com.br > perfil recentemente ativo > último utilizado. Lançamento por lista de argumentos, sem shell, `--profile-directory` e `--new-tab`, sem modo convidado, anônimo, depuração remota ou perfil temporário. Falha/ausência de perfil identificável retorna ao navegador padrão com `new=0`; não há garantia de janela exata. Local State é detalhe interno e pode variar. O perfil assinalado recentemente ativo não é prova de janela aberta.

OAuth recebe `login_hint` apenas se conta esperada for e-mail; permissionId opaco não é enviado como dica. Mantidos PKCE, state, consentimento e confirmação da identidade retornada antes de persistir credenciais no cofre. Conta Chrome não prova a conta Google autenticada. Rótulos consultados ficam somente em memória e não são incluídos no JSON de auditoria.

Alterados: oauth.py, browser_setup.py, scripts/bootstrap_install.py, scripts/installer_gui.pyw, builder de bundle, versão e documentação. MVP continua somente metadados.

## Validação

Teste primeiro: 13 falhas esperadas por ausência do helper/login_hint, com dados fictícios. Após implementar: 65 testes direcionados passaram. Suite completa final: **350 passed in 20.10s**, registrada em `pytest-0.2.10.txt`. Ruff passou. Rotas Windows/Linux/macOS testadas com caminhos sintéticos; chamada de Chrome simulada. Cobertos preferência corporativa, e-mail exato, empate, caminho inválido/ausente, domínio semelhante malicioso, metadados corrompidos, erro de subprocesso e fallback. Estado original preservado no teste.

Wheel construído offline. Manifesto, CRC dos ZIPs e igualdade do helper do bootstrap com o wheel verificados. Entregas em dist/documenta-works-installer-0.2.10.zip e dist/documenta-works-entrega-0.2.10.zip; hashes em SHA256SUMS correspondentes. Pacote genérico sem configuração OAuth real. Nenhum navegador pessoal aberto nem login Google real executado nesta sessão.

## Pendências

Homologar Chrome real Windows: perfil Dati já existente, mais de um perfil corporativo, navegador já aberto, e login esperado. Executar o novo instalador para atualizar o runtime sem apagar a instalação anterior. Perfis sob política de diretório personalizado, Chrome Windows iniciado a partir do WSL e metadados não reconhecidos caem no navegador padrão. Mac possui apenas cobertura sintética da rota e não foi homologado. Nenhuma homologação nova de Kiro ou sessão de IA.

Fontes primárias: [Chromium user data directory](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md), [atributos de perfil](https://chromium.googlesource.com/chromium/src/+/lkgr/chrome/browser/profiles/profile_attributes_entry.cc), [Google OAuth Desktop/login_hint](https://developers.google.com/identity/protocols/oauth2/native-app). Essas fontes apoiam o desenho, não comprovam o comportamento no Windows do usuário.
