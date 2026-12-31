import httpx
import pytest
from fastapi import HTTPException

from app.integrations import ai_providers


@pytest.mark.parametrize("provider", ["openai", "groq", "openrouter", "nvidia", "anthropic", "gemini"])
async def test_discovery_uses_provider_endpoint_and_auth(provider, monkeypatch):
    requests = []
    async def handle(request):
        requests.append(request)
        if provider == "gemini":
            assert request.headers["x-goog-api-key"] == "test-key"
            assert request.url.params["pageSize"] == "1000"
            if "pageToken" not in request.url.params:
                return httpx.Response(200, json={"models": [{"name": "models/one", "displayName": "One", "supportedGenerationMethods": ["generateContent"]}, {"name": "models/embedding", "supportedGenerationMethods": ["embedContent"]}], "nextPageToken": "next"})
            assert request.url.params["pageToken"] == "next"
            return httpx.Response(200, json={"models": [{"name": "models/two", "supportedGenerationMethods": ["generateContent"]}]})
        if provider == "anthropic":
            assert request.headers["x-api-key"] == "test-key"
            assert request.headers["anthropic-version"] == "2023-06-01"
            assert request.url.params["limit"] == "1000"
            if "after_id" not in request.url.params:
                return httpx.Response(200, json={"data": [{"id": "one", "display_name": "One"}], "has_more": True, "last_id": "one"})
            return httpx.Response(200, json={"data": [{"id": "two"}], "has_more": False})
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(200, json={"data": [{"id": "one", "name": "One"}, {"id": "two"}]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    models = await ai_providers.discover_models(provider, "test-key")
    assert {model["id"] for model in models} == {"one", "two"}
    assert str(requests[0].url).split("?")[0] == ai_providers.PROVIDERS[provider].models_url


async def test_discovery_rejects_bad_credentials_without_exposing_them(monkeypatch):
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(401, json={"error": "test-key"}))
    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs))
    with pytest.raises(HTTPException) as error:
        await ai_providers.discover_models("groq", "test-key")
    assert error.value.status_code == 400
    assert "test-key" not in str(error.value.detail)


async def test_discovery_rejects_repeated_page_cursor(monkeypatch):
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"models": [], "nextPageToken": "repeated"}))
    monkeypatch.setattr(ai_providers.httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs))
    with pytest.raises(HTTPException) as error:
        await ai_providers.discover_models("gemini", "test-key")
    assert error.value.status_code == 502
