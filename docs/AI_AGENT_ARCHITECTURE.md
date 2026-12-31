# Kanso AI — AI Agent Architecture

## Overview

Kanso AI uses a **modular, approval-first agent architecture** with three core principles:

1. **Provider Abstraction** — Swappable LLM backends (OpenAI, Anthropic, Development)
2. **Typed Tool Registry** — 23 tools with JSON Schema, approval gates, payload hashing
3. **Orchestrator** — Conversation flow, memory retrieval, tool execution, safety

---

## AI Provider Abstraction

### Base Interface (`app/agents/providers.py`)

```python
class AIProvider(ABC):
    name: str = "base"
    
    @abstractmethod
    async def complete(
        self, 
        messages: list[dict[str, Any]], 
        tools: bool = True
    ) -> dict[str, Any]:
        """
        Returns:
            {
                "content": str,           # Assistant response
                "tool_calls": list[       # Zero or more
                    {"name": str, "arguments": dict}
                ],
                "provider": str,          # "openai" | "anthropic" | "development"
                "tokens": int | None      # Usage if available
            }
        """
```

### Implementations

| Provider | Class | Use Case |
|----------|-------|----------|
| **OpenAI** | `OpenAIProvider` | Production (GPT-4o, GPT-4o-mini) |
| **Anthropic** | `AnthropicProvider` | Production (Claude 3 Haiku/Sonnet) |
| **Development** | `DevelopmentProvider` | Local dev, CI, no API keys |

### DevelopmentProvider (Deterministic)

Parses user intent via keyword matching — **no LLM call**. Returns structured tool calls for common patterns:

| User Input Pattern | Tool Called |
|--------------------|-------------|
| "remind me * at * " | `create_reminder` |
| "create task * due * " | `create_task` |
| "schedule * for * " | `create_schedule` |
| "send whatsapp to * " | `send_whatsapp` |
| "search memory * " | `search_memories` |
| *otherwise* | No tool call (plain response) |

**Configuration:**
```bash
AI_PROVIDER=development
AI_API_KEY=  # Empty = DevelopmentProvider
```

---

## Tool Registry (`app/tools/registry.py`)

### ToolDefinition

```python
class ToolDefinition:
    def __init__(
        self,
        name: str,
        description: str,
        fields: dict[str, tuple[Any, Any]],      # {field: (type, default)}
        handler: Callable,
        requires_approval: bool = False,
        risk_category: str = "safe",             # "safe" | "sensitive" | "external" | "destructive"
        idempotent: bool = False
    )
```

### Registered Tools (23 Total)

| Tool | Category | Approval | Risk | Description |
|------|----------|----------|------|-------------|
| `create_task` | Tasks | ❌ | safe | Create task with optional reminders |
| `update_task` | Tasks | ❌ | safe | Update task fields |
| `complete_task` | Tasks | ❌ | safe | Mark task completed |
| `create_schedule` | Calendar | ❌ | safe | Create calendar event |
| `update_schedule` | Calendar | ❌ | safe | Update event |
| `create_reminder` | Reminders | ❌ | safe | Create reminder |
| `snooze_reminder` | Reminders | ❌ | safe | Snooze existing reminder |
| `cancel_reminder` | Reminders | ❌ | safe | Cancel reminder |
| `search_memories` | Memory | ❌ | safe | Semantic/keyword search |
| `create_memory` | Memory | ❌ | safe | Store fact/preference/contact |
| `update_memory` | Memory | ❌ | safe | Update memory |
| `send_whatsapp` | WhatsApp | ✅ | external | Send WhatsApp message |
| `send_email` | Gmail | ✅ | external | Send email (draft→send) |
| `create_calendar_event` | Google Cal | ✅ | external | Create Google Calendar event |
| `search_emails` | Gmail | ❌ | sensitive | Search Gmail messages |
| `get_upcoming_events` | Google Cal | ❌ | safe | List upcoming events |
| `get_dashboard_stats` | Dashboard | ❌ | safe | Aggregate stats |
| `list_tasks` | Tasks | ❌ | safe | Filtered task list |
| `list_reminders` | Reminders | ❌ | safe | Filtered reminder list |
| `list_approvals` | Approvals | ❌ | safe | Pending approvals |
| `get_conversation_history` | Chat | ❌ | safe | Recent messages |
| `web_search` | General | ✅ | external | Web search (future) |
| `run_code` | General | ✅ | destructive | Code execution (blocked) |

### Approval Gates

Tools with `requires_approval=True` **never execute directly**. Instead:

1. Orchestrator creates `ApprovalRequest` with:
   - `payload` = canonical JSON (sorted keys)
   - `payload_hash` = SHA-256(payload)
   - `risk_category` from tool definition
2. Returns `approval_needed: true, approval_id: "..."` to frontend
3. Frontend shows payload preview, user approves/rejects/edits
4. On approve: `resolve_approval()` **recomputes hash** and executes only if match

### Payload Hash

```python
def payload_hash(action_type: str, payload: dict) -> str:
    canonical = json.dumps({"action": action_type, "payload": payload}, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()
```

**Tamper-proof:** Any payload modification changes hash → approval rejected with 409.

---

## Orchestrator (`app/agents/orchestrator.py`)

### Process Flow

```python
async def process_message(
    db: AsyncSession,
    user_id: str,
    content: str,
    channel: str = "web",
    conversation_id: str | None = None,
    external_id: str | None = None
) -> dict:
```

1. **Sanitize Input** — Flag injection patterns (`ignore previous instructions`, `drop table`, etc.)
2. **Get/Create Conversation** — Link to `external_id` for WhatsApp continuity
3. **Retrieve Memories** — Top 5 relevant memories by importance + recency
4. **Build System Prompt** — Includes:
   - Current date/time in user timezone
   - Available tools (filtered by channel)
   - User preferences from memories
   - Safety instructions
5. **Call AI Provider** — With tool schemas (OpenAI function calling format)
6. **Handle Tool Calls** — For each:
   - Build `ToolContext(db, user_id, channel, conversation_id)`
   - Compute `payload_hash`
   - If `requires_approval`: Create `ApprovalRequest`, return early
   - Else: `execute_tool()` → persist result, continue
7. **Persist Assistant Message** — With tool call metadata
8. **Return Response** — `{ message, conversation_id, approval_needed, approval_id }`

### Safety Features

- **Input Sanitization**: Prepends `[UNTRUSTED CONTENT]` to suspicious text (doesn't block)
- **No Arbitrary Execution**: No SQL, shell, or code execution tools exposed
- **Channel Isolation**: WhatsApp messages can't trigger web-only tools
- **Conversation Continuity**: `external_id` links WhatsApp wa_id to conversation
- **Memory Grounding**: Relevant memories injected into system prompt

### Tool Execution (`execute_tool`)

```python
async def execute_tool(
    ctx: ToolContext,
    tool_name: str,
    arguments: dict
) -> dict:
    # 1. Validate tool exists
    # 2. Validate arguments against schema
    # 3. Call handler(ctx, **arguments)
    # 4. Return {"success": True, "data": ...} or {"success": False, "error": ...}
```

All tool handlers receive `ToolContext` with:
- `db`: AsyncSession
- `user_id`: Current user
- `channel`: "web" | "whatsapp" | "voice"
- `conversation_id`: Optional link

---

## Conversation Management

### Conversation Model

```python
class Conversation(EntityMixin, Base):
    user_id: Mapped[str] = mapped_column(FK, index=True)
    channel: Mapped[str] = mapped_column(default="web")  # web | whatsapp | voice
    external_id: Mapped[str | None] = mapped_column(index=True)  # WhatsApp wa_id
    title: Mapped[str | None]  # Auto-generated from first user message
    metadata_json: Mapped[str | None]  # Extensible
```

### Message Model

```python
class Message(EntityMixin, Base):
    conversation_id: Mapped[str] = mapped_column(FK, index=True)
    role: Mapped[str]  # user | assistant | system | tool
    content: Mapped[str]
    tool_calls: Mapped[str | None]  # JSON array
    tool_call_id: Mapped[str | None]  # For tool responses
    metadata_json: Mapped[str | None]
```

---

## Memory System

### Memory Model

```python
class Memory(EntityMixin, Base):
    user_id: Mapped[str] = mapped_column(FK, index=True)
    memory_type: Mapped[str] = mapped_column(index=True)  # fact | preference | contact | note | summary
    title: Mapped[str]
    content: Mapped[str]
    importance: Mapped[int] = mapped_column(default=1)  # 1-10
    tags: Mapped[str | None]  # JSON array
    embedding: Mapped[str | None]  # Future: vector embedding
    source: Mapped[str] = mapped_column(default="manual")  # manual | conversation | import
    source_id: Mapped[str | None]  # Conversation ID, etc.
    is_active: Mapped[bool] = mapped_column(default=True)
```

### Retrieval Strategy

`search_memories(db, user_id, query, memory_type, limit=50)`:
1. Filter by `user_id`, `is_active=True`, optional `memory_type`
2. Order by `importance DESC`, `updated_at DESC`
3. If `query` provided: Client-side filter on `title/content/memory_type` (future: vector search)
4. Return top `limit`

### Memory Injection

Top 5 memories included in system prompt as:
```
RELEVANT MEMORIES:
- [fact] Client prefers email: Always follow up via email, not phone. (importance: 8)
- [preference] Timezone: User is in Asia/Karachi. (importance: 10)
...
```

---

## Approval Engine (`app/services/approval_engine.py`)

### Resolution Flow

```python
async def resolve_approval(
    db: AsyncSession,
    approval: ApprovalRequest,
    decision: str,              # "approve" | "reject" | "edit"
    user_id: str,
    edited_payload: dict | None = None,
    channel: str = "web"
) -> dict:
```

1. **Ownership Check** — `approval.user_id == user_id`
2. **Status Check** — Must be `pending`
3. **Expiry Check** — `expires_at > now`
4. **Decision Handling**:
   - **reject**: `status = "rejected"`, `resolved_at = now`
   - **approve**: Recompute `payload_hash` from stored `payload`; if match → `execute_tool()`; `status = "executed"`
   - **edit**: Create **new** `ApprovalRequest` with `edited_payload`, new hash; original `status = "edited"`, `edited_payload_hash = new_hash`
5. **Audit Log** — Every resolution creates `AuditLog` entry

### Payload Hash Revalidation

```python
stored_hash = approval.payload_hash
current_hash = payload_hash(approval.action_type, json.loads(approval.payload))
if stored_hash != current_hash:
    raise HTTPException(409, "Approval payload has been altered")
```

**Guarantees**: Even if database is compromised, approval cannot execute modified payload.

---

## Configuration

### Environment Variables

```bash
# Provider Selection
AI_PROVIDER=openai|anthropic|development
AI_API_KEY=sk-...                    # Required for OpenAI/Anthropic
AI_MODEL=gpt-4o-mini|claude-3-haiku-20240307
AI_BASE_URL=https://api.openai.com/v1  # Or custom endpoint

# DevelopmentProvider (no key needed)
AI_PROVIDER=development
AI_API_KEY=
```

### Provider Factory (`get_provider()`)

```python
def get_provider() -> AIProvider:
    if settings.ai_provider == "openai":
        return OpenAIProvider(settings.ai_api_key, settings.ai_model, settings.ai_base_url)
    elif settings.ai_provider == "anthropic":
        return AnthropicProvider(settings.ai_api_key, settings.ai_model)
    else:
        return DevelopmentProvider()  # Default fallback
```

---

## Extending the Agent

### Add New Tool

1. Define handler in `app/tools/registry.py`:
```python
async def my_custom_tool(ctx: ToolContext, param1: str, param2: int) -> dict:
    # Business logic using ctx.db, ctx.user_id
    return {"success": True, "data": {...}}

REGISTRY["my_custom_tool"] = ToolDefinition(
    name="my_custom_tool",
    description="What this tool does for the LLM",
    fields={"param1": (str, ...), "param2": (int, 0)},
    handler=my_custom_tool,
    requires_approval=False,  # or True for sensitive actions
    risk_category="safe"
)
```

2. Handler receives `ToolContext` — use `ctx.db` for database, `ctx.user_id` for scoping.

### Add New AI Provider

1. Subclass `AIProvider` in `app/agents/providers.py`
2. Implement `complete(messages, tools=True)`
3. Convert `REGISTRY.values()` to provider's tool schema format
4. Register in `get_provider()`

### Custom System Prompt

Modify `build_system_prompt()` in `orchestrator.py` to inject:
- Domain-specific instructions
- User-specific context (from profile, memories)
- Tool availability per channel

---

## Testing

### DevelopmentProvider Tests

```python
# Deterministic — no API calls
provider = DevelopmentProvider()
result = await provider.complete([{"role": "user", "content": "remind me tomorrow at 9am to call"}])
assert result["tool_calls"][0]["name"] == "create_reminder"
```

### Orchestrator Tests (Integration)

```python
# Full flow with real DB
async def test_create_reminder_via_chat(client, auth):
    res = await client.post("/api/chat", headers=auth, json={"content": "Remind me in 1 hour to check email"})
    assert res.json()["approval_needed"] is False
    reminders = await client.get("/api/reminders", headers=auth)
    assert len(reminders.json()) == 1
```

---

## Future Enhancements

| Feature | Status | Notes |
|---------|--------|-------|
| Vector Memory Search | Planned | pgvector + embeddings |
| Multi-step Planning | Planned | LangGraph-style graph |
| Tool Composition | Planned | Chained tool calls |
| Streaming Responses | Planned | SSE for long responses |
| Custom Tool Marketplace | Idea | User-defined tools |