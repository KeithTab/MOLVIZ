"""Catalog requests use the selected API, role, account and pagination rules."""

import io
import json

import pytest

from molviz.agent.catalog import list_models
from molviz.agent.provider import ModelService, model_clients
from molviz.desktop.workbench import Workbench


def responses(monkeypatch, pages):
    calls = []
    def receive(request, timeout):
        calls.append(request)
        return io.BytesIO(json.dumps(pages[len(calls) - 1]).encode())
    monkeypatch.setattr("molviz.agent.catalog.urlopen", receive)
    return calls


@pytest.mark.parametrize("provider", ["compatible", "deepseek", "openai"])
def test_live_account_models_and_refresh(monkeypatch, provider):
    calls = responses(monkeypatch, [
        {"data": [{"id": "older", "created": 3}, {"id": "new", "created": 9},
                  {"id": "text", "input_modalities": ["text"]}]},
        {"data": [{"id": "just-released"}]},
    ])
    service = ModelService(provider=provider, api_key="account-key")
    assert [x["id"] for x in list_models(service, "critic")] == ["new", "older"]
    assert [x["id"] for x in list_models(service, "planner")] == ["just-released"]
    assert all(r.full_url == service.base + "/models" and
               r.get_header("Authorization") == "Bearer account-key" for r in calls)


def test_native_catalog_protocols(monkeypatch):
    calls = responses(monkeypatch, [
        {"data": [{"id": "old", "created_at": "2025-01-01T00:00:00Z"}],
         "has_more": True, "last_id": "page token"},
        {"data": [{"id": "new", "created_at": "2026-01-01T00:00:00Z"}], "has_more": False},
        {"models": [{"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}],
         "nextPageToken": "next/token"},
        {"models": [{"name": "models/live", "supportedGenerationMethods": ["generateContent"]}]},
    ])
    assert [m["id"] for m in list_models(ModelService(provider="anthropic", api_key="a"), "planner")] == ["new", "old"]
    assert "after_id=page+token" in calls[1].full_url and calls[1].get_header("X-api-key") == "a"
    assert calls[0].get_header("Anthropic-version") == "2023-06-01"
    assert [m["id"] for m in list_models(ModelService(provider="gemini", api_key="g"), "critic")] == ["live"]
    assert "pageToken=next%2Ftoken" in calls[3].full_url and calls[3].get_header("X-goog-api-key") == "g"


def test_catalog_saved_key_stays_with_role_and_endpoint(monkeypatch, tmp_path):
    workbench = Workbench(tmp_path)
    workbench.preferences(str(tmp_path), "", {"planner": {
        "model": "m", "endpoint": "http://localhost:8000/v1", "api_key": "saved"},
        "critic": None})
    calls = responses(monkeypatch, [{"data": []} for _ in range(5)])
    monkeypatch.setenv("MOLVIZ_API_KEY", "ambient")
    workbench.model_catalog("planner", "compatible", "http://localhost:8000/v1", use_saved=True)
    workbench.model_catalog("critic", "compatible", "http://localhost:8000/v1", use_saved=True)
    workbench.model_catalog("planner", "compatible", "http://localhost:8001/v1", use_saved=True)
    workbench.model_catalog("planner", "compatible", "http://localhost:8000/v1", api_key="typed")
    workbench.model_catalog("planner", "compatible", "http://localhost:8000/v1", use_saved=False)
    assert [r.get_header("Authorization") for r in calls] == ["Bearer saved", None, None, "Bearer typed", None]


def test_follow_resolves_each_run_and_freezes_the_sent_id(monkeypatch):
    config = {"planner": {"provider": "anthropic", "follow_latest": True}, "critic": None}
    keys = {"planner": "demo"}
    calls = responses(monkeypatch, [
        {"data": [{"id": "old", "created": 1}, {"id": "first", "created": 2}]},
        {"data": [{"id": "new-release", "created": 3}, {"id": "first", "created": 2}]},
        {"data": [{"id": "undated"}]},
    ])
    model_clients(config, api_keys=keys, resolve=False)
    assert not calls
    first, _ = model_clients(config, api_keys=keys)
    second, _ = model_clients(config, api_keys=keys)
    assert first.model == "first" and second.model == "new-release"
    assert json.loads(first._request("JSON", "{}", None).data)["model"] == "first"
    with pytest.raises(ValueError, match="No model creation dates"):
        model_clients(config, api_keys=keys)


def test_critic_uses_reported_capabilities(monkeypatch):
    responses(monkeypatch, [{"data": [
        {"id": "text", "capabilities": {"image_input": {"supported": False}}},
        {"id": "vision", "capabilities": {"image_input": {"supported": True}}},
        {"id": "audio", "output_modalities": ["audio"]},
    ]}])
    rows = list_models(ModelService(provider="anthropic", api_key="demo"), "critic")
    assert [(m["id"], m["vision"]) for m in rows] == [("vision", True)]
