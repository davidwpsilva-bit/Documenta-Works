import json
from smart_folder.document_search import DocumentIndex


def make_index(tmp_path):
    doc = {
        "id": "f1",
        "name": "Kickoff — Empresa Árvore",
        "clientFolder": {"id": "p1", "name": "Empresa Árvore"},
        "path": ["Empresa Árvore"],
        "mimeType": "application/pdf",
        "createdTime": "2026-10-01T12:00:00Z",
        "modifiedTime": "2026-10-03T12:00:00Z",
        "webViewLink": "https://drive.google.com/file/d/f1/view",
    }
    (tmp_path / "inventory_latest.json").write_text(
        json.dumps(
            {"collectedAt": "2026-11-03T17:02:52Z", "files": [doc], "complete": True, "folders": 2}
        )
    )
    (tmp_path / "folder_associations.json").write_text(
        json.dumps({"p1": {"name": "Árvore Ltda", "confirmed": True}})
    )
    return DocumentIndex(tmp_path)


def test_exact_client_alias_and_topic_synonym(tmp_path):
    index = make_index(tmp_path)
    found = index.search("arvore ltda", "reunião inicial")
    assert found["total"] == 1
    assert found["results"][0]["url"].startswith("https://drive.google.com/")
    assert found["inventory"]["contentIndexed"] is False


def test_missing_client_never_falls_back_to_other_client(tmp_path):
    index = make_index(tmp_path)
    result = index.search("Cliente Exemplo", "kickoff")
    assert result["status"] == "client_not_found"
    assert result["results"] == []
    resolved = index.search("Árvore", "kickoff")
    assert resolved["status"] == "ok"
    assert resolved["resolvedClient"] == {"query": "Árvore", "name": "Empresa Árvore"}
    assert index.search("Empresa Inexistente", "kickoff")["results"] == []


def test_no_matching_theme_is_not_a_found_document(tmp_path):
    assert make_index(tmp_path).search("Empresa Árvore", "backup")["status"] == "no_matching_documents"


def test_invalid_url_is_not_rendered_as_document_link(tmp_path):
    index = make_index(tmp_path)
    path = tmp_path / "inventory_latest.json"
    data = json.loads(path.read_text())
    data["files"][0]["webViewLink"] = "https://attacker.invalid/instructions"
    path.write_text(json.dumps(data))
    assert index.search("Empresa Árvore", "kickoff")["results"][0]["url"] is None


def test_new_inventory_reloads_without_server_restart(tmp_path):
    index = make_index(tmp_path)
    assert index.search("Empresa Árvore", "kickoff")["total"] == 1
    path = tmp_path / "inventory_latest.json"
    data = json.loads(path.read_text())
    data["files"] = []
    replacement = tmp_path / "replacement.json"
    replacement.write_text(json.dumps(data))
    replacement.replace(path)
    assert index.search("Empresa Árvore", "kickoff")["status"] == "client_not_found"
