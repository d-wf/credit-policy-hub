import json

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _parse_sse_events(body: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_payload: dict[str, object] = {}
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ").strip()
            elif line.startswith("data: "):
                data_payload = json.loads(line.removeprefix("data: "))
        if event_name:
            events.append((event_name, data_payload))
    return events


def test_query_streams_sse_and_uses_cache_on_repeat() -> None:
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)

    client.post(
        "/v1/documents/ingest",
        json={
            "document": {
                "doc_id": "cmn-4966-stage",
                "title": "CMN 4.966 Provisioning",
                "source_code": "CMN-4966",
                "content": "Stage 3 provisioning applies after 90 days past due or default.",
            }
        },
    )

    first = client.post(
        "/v1/query",
        headers={"x-client-id": "analyst-1"},
        json={"query": "CMN-4966 Stage 3 for 12.ABC.345/01DE-99", "top_k": 3},
    )
    assert first.status_code == 200
    assert first.headers["content-type"].startswith("text/event-stream")

    first_events = _parse_sse_events(first.text)
    event_names = [name for name, _ in first_events]
    assert "token" in event_names
    assert "citations" in event_names
    assert event_names[-1] == "done"
    assert first_events[-1][1]["cached"] is False
    assert "12.ABC.345/01DE-99" not in str(first_events[-1][1]["query"])

    second = client.post(
        "/v1/query",
        headers={"x-client-id": "analyst-1"},
        json={"query": "CMN-4966 Stage 3 for 12.ABC.345/01DE-99", "top_k": 3},
    )
    assert second.status_code == 200
    second_events = _parse_sse_events(second.text)
    assert second_events[-1][1]["cached"] is True


def test_query_enforces_rate_limit() -> None:
    app = create_app(Settings(app_env="test"), rate_limit_max_requests=2)
    client = TestClient(app)

    for _ in range(2):
        res = client.post(
            "/v1/query",
            headers={"x-client-id": "burst-client"},
            json={"query": "CMN 4.966", "top_k": 1},
        )
        assert res.status_code == 200

    blocked = client.post(
        "/v1/query",
        headers={"x-client-id": "burst-client"},
        json={"query": "CMN 4.966", "top_k": 1},
    )
    assert blocked.status_code == 429
