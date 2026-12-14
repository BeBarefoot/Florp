import httpx
import pytest
from app.config import settings
from test_plan_api import client, plan


@pytest.mark.parametrize("reply,status", [
    ('{"action":"confirm"}', 200), ('{"action":"passage"}', 422),
    ('{"action":"reject","wall":"other"}', 502), ('{"action":"delete"}', 502)
])
def test_only_scoped_suggestions_without_writes(client, monkeypatch, reply, status):
    c, bid = client
    path = f"/blueprints/{bid}/plan"
    model = plan(openings=[dict(id="opening", kind="window", status="proposed",
                                hostWallId="w0", offsetPx=100, widthPx=80)])
    assert c.put(path, json=dict(expectedRevision=0, model=model)).is_success
    before = c.get(path).json()
    calls = []
    for name in ("ALL_PROXY", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(settings, "llm_api_key", "mock")

    async def fake(self, url, **kwargs):
        calls.append(kwargs["json"])
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": reply}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    body = dict(revision=1, opening="opening", observation="I see glass")
    assert c.post(path + "/review-assistant", json=body).status_code == 422
    assert c.post(path + "/review-assistant", json=dict(body, consent=True, revision=2)).status_code == 409
    assert not calls
    assert c.post(path + "/review-assistant", json=dict(body, consent=True)).status_code == status
    assert len(calls) == 1 and bid not in str(calls) and "walls" not in str(calls)
    assert c.get(path).json() == before
