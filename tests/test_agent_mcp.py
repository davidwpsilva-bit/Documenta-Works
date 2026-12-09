import sys
import pytest
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from documenta_works.mcp_server import create_server


@pytest.mark.asyncio
async def test_stdio_discovery_no_config_fails_closed(tmp_path):
    # Real stdio handshake, no Google or model request.
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "documenta_works.mcp_server", "--config", str(tmp_path / "absent.json")],
        env={
            "HOME": str(tmp_path),
            "PYTHONPATH": str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"),
        },
    )
    with anyio.fail_after(15):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert {x.name for x in tools} == {
                    "find_documents",
                    "list_clients",
                    "inventory_status",
                    "read_document",
                    "search_context",
                    "prepare_context_index",
                }
                assert all(
                    x.annotations.openWorldHint and (x.annotations.readOnlyHint == (x.name != "prepare_context_index")) for x in tools
                )
                result = await session.call_tool("find_documents", {"client": "Sentinela"})
                text = " ".join(x.text for x in result.content if hasattr(x, "text"))
                assert "access_unverified" in text and "Traceback" not in text


@pytest.mark.asyncio
async def test_only_authorized_service_exposed(tmp_path):
    from documenta_works.request_audit import RequestJournal

    class Service:
        def search(self, *args):
            return {"status": "ok", "results": [{"name": "Sintético"}]}

        def clients(self, *args):
            return {"matches": ["Exemplo"]}

        def status(self):
            return {"contentIndexed": False}

    server = create_server(lambda: Service(), journal_factory=lambda: RequestJournal(tmp_path))
    result = await server.call_tool("find_documents", {"client": "Exemplo"})
    assert "Sintético" in str(result)
