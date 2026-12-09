# Assinatura Authenticode do Instalador Windows (Microsoft Artifact Signing)

Este guia documenta como ativar a assinatura digital do **Documenta Works Desktop** para passar no **Controle Inteligente de Aplicativos (Smart App Control)** e no **Microsoft Defender SmartScreen** do Windows 11.

## O que é assinado no pipeline

1. **Binários nativos Python sem assinatura** (`.pyd` / `.dll` em `resources/python/Lib/site-packages`, como `pywin32`), mantendo intactas as assinaturas originais de `electron.exe` e `python.exe`.
2. **`Desinstalar.exe`** gerado pelo NSIS via `!uninstfinalize` (antes de ser embutido no instalador).
3. **`Documenta-Works-<versao>-Windows-x64.exe`** via `!finalize`, já com metadados PE (`VIProductVersion`, `CompanyName`, `FileDescription`, `OriginalFilename`) e carimbo de tempo **RFC 3161** (`http://timestamp.acs.microsoft.com`).

---

## 1. Configurar Microsoft Artifact Signing no Azure

1. No portal do Azure, procure por **Artifact Signing** (antigo *Trusted Signing*) e crie uma **Artifact Signing Account** (ex.: região `East US` → endpoint `https://eus.codesigning.azure.net/`).
2. Em **Identity validations**, inicie a validação da organização (**Dati Tecnologia**, usando CNPJ / dados fiscais da empresa).
3. Após a aprovação da identidade, crie um **Certificate Profile** do tipo **Public Trust** (obrigatório para confiança pública no Smart App Control e SmartScreen).
4. Crie um **App Registration** no Microsoft Entra ID para o GitHub Actions com **Federated Credential (OIDC)** apontando para:
   - **Organization:** `davidwpsilva-bit`
   - **Repository:** `Documenta-Works`
   - **Entity type:** `Branch` (`main`) e/ou `Tag` (`v*`)
5. No recurso **Artifact Signing Account → Access control (IAM)**, atribua ao App Registration o papel **`Artifact Signing Certificate Profile Signer`** (antigo *Trusted Signing Certificate Profile Signer*).

---

## 2. Configurar Secrets e Variables no GitHub

No repositório `davidwpsilva-bit/Documenta-Works`, acesse **Settings → Secrets and variables → Actions**:

### Repository Secrets
| Nome | Valor |
|---|---|
| `AZURE_CLIENT_ID` | Application (client) ID do App Registration |
| `AZURE_TENANT_ID` | Directory (tenant) ID do Entra ID |
| `AZURE_SUBSCRIPTION_ID` | ID da assinatura Azure onde está o Artifact Signing |

### Repository Variables
| Nome | Exemplo |
|---|---|
| `AZURE_SIGNING_ENDPOINT` | `https://eus.codesigning.azure.net/` |
| `AZURE_SIGNING_ACCOUNT` | Nome da sua Artifact Signing Account |
| `AZURE_SIGNING_CERT_PROFILE` | Nome do Certificate Profile (*Public Trust*) |

---

## 3. Gerar o instalador assinado

### Via GitHub Actions (recomendado)
- **Manual:** vá em **Actions → Build e Assinatura Windows (Microsoft Artifact Signing) → Run workflow** (opcionalmente marque `publish_release` para anexar à Release).
- **Automático por tag:**
  ```bash
  git tag v0.7.5
  git push origin v0.7.5
  ```

O workflow [release-windows-signed.yml](../.github/workflows/release-windows-signed.yml) baixa/valida o Electron e Python, assina `.pyd`/`.dll` não assinados, compila e assina `Desinstalar.exe` + `Documenta-Works-<versao>-Windows-x64.exe`, valida `Get-AuthenticodeSignature` (`Status == Valid` + timestamp) e publica `.exe`, `.sha256` e `latest.json`.

### Via build local (PFX / token / HSM)
No Linux/WSL (requer `makensis` e `osslsigncode`):
```bash
SIGN_PFX=/caminho/certificado.pfx \
SIGN_PFX_PASSWORD_FILE=/caminho/senha.txt \
COMPANY_NAME="Dati Tecnologia" \
bash packaging/windows/build.sh dist/documenta-works-installer-0.7.5.zip dist/signed
```

No Windows (PowerShell + `signtool.exe`):
```powershell
$env:SIGN_PFX = 'C:\caminho\certificado.pfx'
$env:SIGN_PFX_PASSWORD = '...'
& packaging\windows\sign-file.ps1 -Path 'dist\Documenta-Works-0.7.5-Windows-x64.exe' -Verify
```
