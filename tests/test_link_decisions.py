import pytest

from smart_folder.client_registry import reconcile_clients
from smart_folder.link_decisions import DecisionStore, apply_decisions


def fixture_rows():
    return reconcile_clients(
        [{"id": "t", "name": "Empresa", "cnpj": "12345678000190"}],
        [{"id": "f", "name": "Empresa", "cnpj": "12345678000190"}],
        [{"id": "g", "name": "Empresa", "cnpj": "", "link": "https://drive.google.com/drive/folders/g"}],
    )


def test_accept_merge_reject_unmerge_and_persistence(tmp_path):
    store = DecisionStore(tmp_path / "decisions.json")
    rows, links = apply_decisions(fixture_rows(), store.read())
    assert len(links) == 1
    link = links[0]
    store.save(link["leftRef"], link["rightRef"], "accepted")
    rows, links = apply_decisions(fixture_rows(), DecisionStore(store.path).read())
    assert len(rows) == 1 and rows[0]["coverage"] == 3
    assert rows[0]["manualAccepted"] is True
    assert links[0]["status"] == "accepted"
    store.save(link["leftRef"], link["rightRef"], "rejected")
    rows, links = apply_decisions(fixture_rows(), store.read())
    assert len(rows) == 2
    assert not any(r["candidates"] for r in rows)
    assert links[0]["status"] == "rejected"
    assert len(store.read()[0]["history"]) == 2


def test_manual_acceptance_allows_different_cnpjs(tmp_path):
    store = DecisionStore(tmp_path / "decisions.json")
    store.save("triskelion:t", "gdrive:g", "accepted")
    rows = fixture_rows()
    next(row for row in rows if row["gdrive"])["cnpj"] = "98765432000190"
    result, links = apply_decisions(rows, store.read())
    assert len(result) == 1
    assert not links[0]["blocked"]
    assert links[0]["status"] == "accepted"
    assert result[0]["cnpjs"] == ["12345678000190", "98765432000190"]


def test_corrupt_decisions_never_silently_overwritten(tmp_path):
    path = tmp_path / "decisions.json"
    path.write_text("broken")
    with pytest.raises(ValueError):
        DecisionStore(path).save("a", "b", "accepted")
    assert path.read_text() == "broken"


def test_rejected_pair_blocks_transitive_acceptance(tmp_path):
    rows = reconcile_clients(
        [{"id": "t", "name": "Empresa", "cnpj": ""}],
        [{"id": "f", "name": "Empresa", "cnpj": ""}],
        [{"id": "g", "name": "Empresa", "cnpj": ""}],
    )
    store = DecisionStore(tmp_path / "decisions.json")
    store.save("triskelion:t", "tiflux:f", "accepted")
    store.save("tiflux:f", "gdrive:g", "accepted")
    store.save("triskelion:t", "gdrive:g", "rejected")
    merged, links = apply_decisions(rows, store.read())
    assert len(merged) == 3
    assert sum(link["blocked"] for link in links) == 2
