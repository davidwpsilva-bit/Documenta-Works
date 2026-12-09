import pytest

from smart_folder.client_sources import SourceError, fetch_gdrive, fetch_tiflux, fetch_triskelion


def test_triskelion_paginates_and_omits_private_fields():
    calls = []

    def get(url, headers, data=None):
        calls.append(url)
        if len(calls) == 1:
            return {"dados": [{"id": "1", "nome": "A", "csm_email": "private",
                    "referencias": {"cnpj": "12.345.678/0001-90", "tiflux_client_ids": [5]}}],
                    "paginacao": {"tem_mais": True, "cursor_proximo": "next"}}, {}
        return {"dados": [], "paginacao": {"tem_mais": False}}, {}

    result = fetch_triskelion("secret", get=get)
    assert len(calls) == 2 and "cursor=next" in calls[1]
    assert result[0]["cnpj"] == "12345678000190"
    assert result[0]["tifluxIds"] == ["5"]
    assert "csm_email" not in result[0]


def test_tiflux_pages_by_total_and_omits_cpf():
    calls = []

    def get(url, headers, data=None):
        calls.append(url)
        return [{"id": len(calls), "name": "A", "social_revenue": "12345678901"}], {"X-Total-Items": "2"}

    result = fetch_tiflux("secret", get=get)
    assert len(result) == 2
    assert "offset=2" in calls[1]
    assert result[0]["cnpj"] == ""


def test_pagination_loop_is_error_not_partial_success():
    def get(url, headers, data=None):
        return {"dados": [], "paginacao": {"tem_mais": True, "cursor_proximo": "same"}}, {}

    with pytest.raises(SourceError):
        fetch_triskelion("secret", get=get)


def test_gdrive_paginates_and_forwards_resource_key():
    calls = []

    def get(url, headers, data=None):
        calls.append((url, headers))
        if len(calls) == 1:
            return {"files": [{"id": "g1", "name": "A", "createdTime": "2026-01-01"}], "nextPageToken": "p2"}, {}
        return {"files": [{"id": "g2", "name": "A"}]}, {}

    rows = fetch_gdrive("token", "root", "resource", get=get)
    assert len(rows) == 2
    assert "pageToken=p2" in calls[1][0]
    assert calls[0][1]["X-Goog-Drive-Resource-Keys"] == "root/resource"
    assert rows[0]["link"] == "https://drive.google.com/drive/folders/g1"


def test_gdrive_incomplete_search_cannot_be_success():
    def get(url, headers, data=None):
        return {"files": [], "incompleteSearch": True}, {}

    with pytest.raises(SourceError):
        fetch_gdrive("token", "root", "", get=get)
