"""Valida metadados PE, ganchos de assinatura NSIS e workflow de Artifact Signing."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_nsis_installer_has_pe_version_metadata_and_signing_hooks():
    nsi = (ROOT / "packaging/windows/installer.nsi").read_text(encoding="utf-8")
    assert 'VIProductVersion "${FILE_VERSION}"' in nsi
    assert 'VIFileVersion "${FILE_VERSION}"' in nsi
    assert 'VIAddVersionKey "CompanyName" "${COMPANY_NAME}"' in nsi
    assert 'VIAddVersionKey "ProductName" "Documenta Works"' in nsi
    assert 'WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "${COMPANY_NAME}"' in nsi
    assert "!ifdef SIGN_CMD" in nsi
    assert "!uninstfinalize '${SIGN_CMD} \"%1\"' = 0" in nsi
    assert "!finalize '${SIGN_CMD} \"%1\"' = 0" in nsi


def test_windows_build_and_signing_scripts_exist():
    build_sh = (ROOT / "packaging/windows/build.sh").read_text(encoding="utf-8")
    assert 'COMPANY_NAME:-Dati Tecnologia' in build_sh
    assert '-DSIGN_CMD=' in build_sh
    assert 'sha256sum' in build_sh
    assert (ROOT / "packaging/windows/sign-file.sh").is_file()
    assert (ROOT / "packaging/windows/sign-file.ps1").is_file()


def test_github_workflow_covers_artifact_signing_and_verification():
    workflow = (ROOT / ".github/workflows/release-windows-signed.yml").read_text(encoding="utf-8")
    assert "id-token: write" in workflow
    assert "azure/login@v2" in workflow
    assert "Azure.CodeSigning.Dlib.dll" in workflow
    assert "packaging/windows/sign-file.ps1" in workflow
    assert "/DSIGN_CMD=" in workflow
    assert "Get-AuthenticodeSignature" in workflow
    assert "TimeStamperCertificate" in workflow
