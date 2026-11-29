import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from assistant import AI, Bot, Store, digest_candidates, latest_closed_period, main_keyboard, make_digest, parse_schedule_command, parse_simple_reminder


def test_only_approved_source_is_ingested(tmp_path):
    store = Store(str(tmp_path / "test.sqlite3"))
    now = datetime.now(timezone.utc)
    assert not store.ingest(1, 1, now, "private", None)
    store.add_source(2, "approved", "consent record")
    assert store.ingest(2, 1, now, "public event", "https://t.me/example/1")
    assert not store.ingest(2, 1, now, "public event", None)
    assert len(store.search("public event")) == 1


def test_reminder_claims_once(tmp_path):
    store = Store(str(tmp_path / "test.sqlite3"))
    now = datetime.now(timezone.utc)
    store.add_reminder("test", now)
    claimed = store.claim_due(now)
    assert len(claimed) == 1
    assert store.claim_due(now) == []
    store.finish_reminder(claimed[0])
    assert store.claim_due(now) == []


def test_stale_reminder_claim_is_recovered(tmp_path):
    store = Store(str(tmp_path / "stale.sqlite3"))
    now = datetime.now(timezone.utc)
    store.add_reminder("test", now)
    assert len(store.claim_due(now)) == 1
    assert len(store.claim_due(now + timedelta(minutes=6))) == 1


def test_5000_messages_from_40_sources(tmp_path):
    store = Store(str(tmp_path / "load.sqlite3"))
    end = datetime(2026, 11, 29, 19, 0, tzinfo=timezone.utc)
    for source in range(40):
        store.add_source(source, f"source {source}", "synthetic consent")
    for message in range(5000):
        assert store.ingest(message % 40, message, end - timedelta(minutes=1), f"Важное событие #{message}", None)
    rows = store.period(end)
    assert len(rows) == 5000
    assert len(digest_candidates(rows)) <= 220
    store.disable_source(4, delete=True)
    assert store.db.execute("SELECT COUNT(*) FROM messages WHERE chat_id=4").fetchone()[0] == 0


def test_simple_russian_reminder():
    now = datetime(2026, 11, 29, 12, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    text, due, repeat = parse_simple_reminder("Напомни завтра в 7 утра взвеситься", now)
    assert text == "взвеситься"
    assert due == datetime(2026, 11, 30, 7, 0, tzinfo=now.tzinfo)
    assert repeat is None
    _, due, _ = parse_simple_reminder("Напомни через 20 минут выключить духовку", now)
    assert due == now + timedelta(minutes=20)


def test_reporting_boundary_at_2200_moscow(tmp_path):
    store = Store(str(tmp_path / "boundary.sqlite3"))
    store.add_source(-1001, "test", "synthetic consent")
    moscow = ZoneInfo("Europe/Moscow")
    end = datetime(2026, 11, 29, 22, 0, tzinfo=moscow)
    assert store.ingest(-1001, 1, end - timedelta(seconds=1), "before", None)
    assert store.ingest(-1001, 2, end, "after", None)
    assert [r["text"] for r in store.period(end)] == ["before"]
    assert [r["text"] for r in store.period(end + timedelta(days=1))] == ["after"]


def test_search_reaches_older_messages(tmp_path):
    store = Store(str(tmp_path / "search.sqlite3"))
    store.add_source(-1001, "test", "synthetic consent")
    now = datetime.now(timezone.utc)
    store.ingest(-1001, 1, now - timedelta(days=7), "консьержи вернулись", None)
    for mid in range(2, 3005):
        store.ingest(-1001, mid, now, f"другое сообщение {mid}", None)
    assert store.search("консьержи")[0]["message_id"] == 1


def test_workers_ai_response_shapes(tmp_path, monkeypatch):
    monkeypatch.setenv("CF_ACCOUNT_ID", "synthetic")
    monkeypatch.setenv("CF_API_TOKEN", "synthetic")
    ai = AI(Store(str(tmp_path / "ai.sqlite3")))
    replies = iter(({"success": True, "result": {"response": "первый"}},
                    {"success": True, "result": {"choices": [{"message": {"content": "второй"}}]}}))
    ai.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=next(replies))))

    async def run():
        assert await ai.ask("system", "context", "question") == "первый"
        assert await ai.ask("system", "context", "question") == "второй"
        await ai.http.aclose()

    asyncio.run(run())


def test_digest_falls_back_when_ai_quota_is_exhausted(tmp_path):
    store = Store(str(tmp_path / "digest.sqlite3"))
    store.add_source(-1001, "source", "synthetic consent")
    end = datetime(2026, 11, 29, 22, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    store.ingest(-1001, 1, end - timedelta(minutes=1), "Важное объявление", "https://t.me/example/1")

    class NoBudgetAI:
        async def ask(self, *args, **kwargs):
            return "Лимит запросов ИИ на сегодня исчерпан."

    digest = asyncio.run(make_digest(store, NoBudgetAI(), end.tzinfo, end))
    assert "ИИ недоступен" in digest
    assert "https://t.me/example/1" in digest


def test_latest_closed_period_switches_at_2200():
    tz = ZoneInfo("Europe/Moscow")
    before = datetime(2026, 11, 29, 21, 59, 59, tzinfo=tz)
    after = datetime(2026, 11, 29, 22, 0, tzinfo=tz)
    assert latest_closed_period(before) == datetime(2026, 11, 28, 22, 0, tzinfo=tz)
    assert latest_closed_period(after) == after


def test_media_calls_and_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("CF_ACCOUNT_ID", "synthetic")
    monkeypatch.setenv("CF_API_TOKEN", "synthetic")
    store = Store(str(tmp_path / "media.sqlite3"))
    store.add_source(-1001, "source", "synthetic consent")
    store.ingest(-1001, 1, datetime.now(timezone.utc), "[photo]", None)
    ai = AI(store)
    replies = iter(({"success": True, "result": {"response": "Текст объявления"}},
                    {"success": True, "result": {"text": "Голосовое объявление"}}))
    ai.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=next(replies))))

    async def run():
        assert await ai.media("photo", b"fake image") == "Текст объявления"
        assert await ai.media("voice", b"fake audio") == "Голосовое объявление"
        await ai.http.aclose()

    asyncio.run(run())
    store.save_media_result(-1001, 1, "photo", "Текст объявления")
    assert store.media_result(-1001, 1, "photo") == "Текст объявления"
    store.disable_source(-1001, delete=True)
    assert store.media_result(-1001, 1, "photo") is None


def test_recurring_reminders(tmp_path):
    tz = ZoneInfo("Europe/Moscow")
    now = datetime(2026, 11, 29, 12, 0, tzinfo=tz)
    store = Store(str(tmp_path / "repeat.sqlite3"))
    body, due, schedule = parse_schedule_command("/weekly ПН 07:00 взвеситься", now)
    assert due == datetime(2026, 11, 30, 7, 0, tzinfo=tz)
    rid = store.add_reminder(body, due, schedule=schedule)
    claimed = store.claim_due(due)
    assert len(claimed) == 1
    store.finish_reminder(claimed[0])
    next_due = datetime.fromisoformat(store.db.execute("SELECT due_at FROM reminders WHERE id=?", (rid,)).fetchone()[0])
    assert next_due.astimezone(tz) == datetime(2026, 12, 7, 7, 0, tzinfo=tz)


def test_weekdays_schedule_skips_weekend():
    tz = ZoneInfo("Europe/Moscow")
    friday = datetime(2026, 12, 4, 9, 0, tzinfo=tz)
    _, due, _ = parse_schedule_command("/weekdays 08:00 взять вещи", friday)
    assert due == datetime(2026, 12, 7, 8, 0, tzinfo=tz)


def test_menu_edits_previous_message(tmp_path):
    store = Store(str(tmp_path / "menu.sqlite3"))
    bot = Bot("synthetic", -1001, 123)
    calls = []

    async def fake_call(method, payload):
        calls.append((method, payload))
        return {"message_id": 77}

    bot.call = fake_call

    async def run():
        await bot.menu("menu", main_keyboard(), store)
        await bot.menu("menu", main_keyboard(), store)
        await bot.http.aclose()

    asyncio.run(run())
    assert [method for method, _ in calls] == ["sendMessage", "editMessageText"]
    assert calls[1][1]["message_id"] == 77


def test_neuron_estimate_cap_is_enforced(tmp_path):
    store = Store(str(tmp_path / "budget.sqlite3"))
    assert store.reserve_ai(10, estimate=600, neuron_cap=1000)
    assert not store.reserve_ai(10, estimate=500, neuron_cap=1000)
    row = store.db.execute("SELECT requests,estimated_neurons FROM usage").fetchone()
    assert tuple(row) == (1, 600)


def test_source_cursor_handles_media_only_and_out_of_order(tmp_path):
    store = Store(str(tmp_path / "cursor.sqlite3"))
    store.add_source(-1001, "source", "synthetic consent")
    assert store.last_message_id(-1001) == 0
    store.advance_cursor(-1001, 10)
    store.advance_cursor(-1001, 8)
    assert store.last_message_id(-1001) == 10
    store.disable_source(-1001, delete=True)
    assert store.last_message_id(-1001) == 0
