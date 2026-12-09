from smart_folder.client_registry import reconcile_clients


def client(id, name, cnpj="", **extra):
    return dict(id=id, name=name, cnpj=cnpj, **extra)


def test_cnpj_and_explicit_id_join_but_names_only_suggest():
    trisk = [client("t1", "Empresa", "12345678000190", tifluxIds=["10"], aliases=[])]
    tiflux = [client("10", "Empresa SA", "12345678000190")]
    folders = [client("g1", "Empresa", link="https://drive.google.com/drive/folders/g1")]
    rows = reconcile_clients(trisk, tiflux, folders)
    company = next(r for r in rows if r["triskelion"])
    folder = next(r for r in rows if r["gdrive"])
    assert company["coverage"] == 2
    assert company["tiflux"][0]["id"] == "10"
    assert folder["coverage"] == 1
    assert folder["review"] is True
    assert folder["candidates"][0]["id"] == company["id"]
    assert folder["cnpj"] == ""


def test_conflicting_cnpj_cannot_join_even_with_explicit_id():
    rows = reconcile_clients(
        [client("t1", "A", "12345678000190", tifluxIds=["10"])],
        [client("10", "A", "98765432000190")], [],
    )
    assert len(rows) == 2
    assert all(r["review"] for r in rows)
    assert all(r["coverage"] == 1 for r in rows)


def test_duplicates_folders_and_missing_ids_are_preserved():
    folders = [client("g1", "Mesmo nome"), client("g2", "Mesmo nome")]
    rows = reconcile_clients([], [], folders)
    assert len(rows) == 2
    assert {r["gdrive"][0]["id"] for r in rows} == {"g1", "g2"}


def test_no_transitive_merging_across_conflicting_cnpjs():
    rows = reconcile_clients(
        [client("a", "A", tifluxIds=["1", "2"])],
        [client("1", "A", "12345678000190"), client("2", "B", "98765432000190")],
        [],
    )
    assert len(rows) == 3
    assert all(r["coverage"] == 1 for r in rows)
    assert all(r["review"] for r in rows)


def test_exact_cnpj_preserves_multiple_source_records():
    rows = reconcile_clients(
        [client("t1", "A", "12345678000190")],
        [client("1", "A", "12345678000190"), client("2", "A filial", "12345678000190")], [],
    )
    assert len(rows) == 1
    assert len(rows[0]["tiflux"]) == 2
    assert rows[0]["review"] is True
