import json
import httpx

from app.agents import providers


async def test_openai_compatible_provider_request_and_tool_call(monkeypatch):
    async def handle(request):
        assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        payload = json.loads(request.content)
        assert payload["model"] == "chat-model"
        assert payload["messages"] == [{"role": "user", "content": "Add a task"}]
        assert payload["tools"] and payload["tool_choice"] == "auto"
        return httpx.Response(200, json={"choices": [{"message": {"content": "", "tool_calls": [{"id": "call-1", "function": {"name": "create_task", "arguments": '{"title":"Example"}'}}]}}], "usage": {"total_tokens": 7}})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    provider = providers.OpenAIProvider("test-key", "chat-model", "https://api.groq.com/openai/v1", "groq")
    result = await provider.complete([{"role": "user", "content": "Add a task"}])
    assert result["tool_calls"] == [{"name": "create_task", "arguments": {"title": "Example"}, "id": "call-1"}]
    assert result["provider"] == "groq:chat-model"
    assert result["tokens"] == 7


async def test_anthropic_provider_request_and_tool_call(monkeypatch):
    async def handle(request):
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "test-key"
        payload = json.loads(request.content)
        assert payload["system"] == "Be helpful"
        assert payload["messages"] == [{"role": "user", "content": "Add a task"}]
        assert payload["tools"]
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Okay."}, {"type": "tool_use", "id": "call-2", "name": "create_task", "input": {"title": "Example"}}], "usage": {"input_tokens": 4, "output_tokens": 2}})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    provider = providers.AnthropicProvider("test-key", "claude-model")
    result = await provider.complete([{"role": "system", "content": "Be helpful"}, {"role": "user", "content": "Add a task"}])
    assert result["content"] == "Okay."
    assert result["tool_calls"] == [{"name": "create_task", "arguments": {"title": "Example"}, "id": "call-2"}]
    assert result["tokens"] == 6
