from fastapi import FastAPI
from fastapi.testclient import TestClient

import chat.router as chat_mod
from chat.tools import configure_chat


async def fake_predictions(lat, lon):
    return [{"id": 1, "type": "flood", "risk": 0.7, "lat": lat, "lon": lon, "label": "Inundații: 60 mm/48h"}]


def make_client():
    configure_chat(
        hazards=lambda: {"status": "demo", "hazards": [
            {"type": "flood", "lat": 45.75, "lon": 21.23, "radius_m": 500, "label": "Test"}]},
        predictions=fake_predictions,
    )
    app = FastAPI()
    app.include_router(chat_mod.router)
    return TestClient(app)


BODY = {"messages": [{"role": "user", "content": "Care e riscul?"}], "plan": "pro", "role": "ngo",
        "context": {"position": {"lat": 45.75, "lon": 21.23}}}


def test_basic_plan_is_blocked():
    r = make_client().post("/chat", json={**BODY, "plan": "basic"})
    assert r.status_code == 403


def test_missing_key_returns_503(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert make_client().post("/chat", json=BODY).status_code == 503


def test_tool_loop_returns_reply(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    seen = {"n": 0, "systems": [], "last_convo": None}

    async def fake_llm(client, convo, system):
        seen["n"] += 1
        seen["systems"].append(system)
        seen["last_convo"] = convo
        if seen["n"] == 1:
            return {"stop_reason": "tool_use", "content": [
                {"type": "tool_use", "id": "t1", "name": "get_risk_predictions", "input": {"lat": 45.75, "lon": 21.23}}]}
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Risc ridicat de inundații."}]}

    monkeypatch.setattr(chat_mod, "call_llm", fake_llm)
    r = make_client().post("/chat", json=BODY)
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == "Risc ridicat de inundații."
    assert body["tools_used"] == ["get_risk_predictions"]
    assert "45.75" in seen["systems"][0]
    assert "Inundații: 60 mm/48h" in seen["last_convo"][-1]["content"][0]["content"]
