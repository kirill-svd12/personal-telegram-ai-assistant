import httpx

from d1_store import D1Connection


def test_d1_adapter_sends_bound_parameters_and_reads_metadata(monkeypatch):
    monkeypatch.setenv("CF_GATEWAY_URL", "https://assistant.example.com")
    monkeypatch.setenv("CF_GATEWAY_SECRET", "token")
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={"success": True, "result": [{"success": True,
            "results": [{"id": 12, "title": "ok"}], "meta": {"changes": 1, "last_row_id": 12}}]})

    db = D1Connection()
    db.client.close()
    db.client = httpx.Client(transport=httpx.MockTransport(respond))
    try:
        cursor = db.execute("SELECT * FROM sources WHERE chat_id=?", (12,))
        assert cursor.fetchone() == {"id": 12, "title": "ok"}
        assert cursor.rowcount == 1
        assert cursor.lastrowid == 12
        assert calls[0].url.path == "/query"
        assert b'"params":[12]' in calls[0].content
    finally:
        db.close()


def test_d1_adapter_raises_on_query_error(monkeypatch):
    monkeypatch.setenv("CF_GATEWAY_URL", "https://assistant.example.com")
    monkeypatch.setenv("CF_GATEWAY_SECRET", "token")

    def respond(request):
        return httpx.Response(200, json={"success": False, "errors": [{"message": "bad sql"}]})

    db = D1Connection()
    db.client.close()
    db.client = httpx.Client(transport=httpx.MockTransport(respond))
    try:
        try:
            db.execute("bad sql")
        except RuntimeError:
            pass
        else:
            assert False, "D1 error must fail"
    finally:
        db.close()
