# Kanso AI — Voice Integration

## Overview

Kanso AI provides a **full-duplex voice assistant** with:
- **Browser-native** Speech Recognition + Speech Synthesis (Web Speech API) — works offline, no API keys
- **Server-side** STT/TTS providers (OpenAI Whisper, OpenAI TTS, ElevenLabs) — higher quality, requires keys
- **Conversation continuity** — Maintains context across turns
- **Approval integration** — Voice actions follow same approval-first flow

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Frontend (Voice Page)                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ Microphone   │  │  Transcript  │  │  Orchestrator│  │   TTS Playback│  │
│  │  Capture     │─►│  Preview     │─►│  (Backend)   │─►│  (Audio)      │   │
│  │  (MediaRecorder)               │  │  process_    │  │  (browser    │   │
│  └──────────────┘  └──────────────┘  │  _message)   │  │   or server) │   │
│         │                ▲           └──────┬───────┘  └──────┬───────┘   │
│         │                │                  │                 │           │
│         ▼                │                  ▼                 ▼           │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │                    Conversation State (React)                       │  │
│  │  messages: [{role, content, audio_url?, approval_needed?}]         │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
            ┌───────────────┐               ┌───────────────┐
            │ Browser STT   │               │ Server STT    │
            │ (Web Speech)  │               │ (OpenAI/other)│
            └───────────────┘               └───────────────┘
                    │                               │
                    └───────────────┬───────────────┘
                                    ▼
                         ┌─────────────────────┐
                         │  Backend API        │
                         │  /api/voice/*       │
                         └─────────────────────┘
```

---

## Frontend Components (`src/app/voice/page.tsx`)

### Microphone Capture

```typescript
// MediaRecorder with fallback
const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
const recorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });

recorder.ondataavailable = (e) => { chunks.push(e.data); };
recorder.onstop = async () => {
  const blob = new Blob(chunks, { type: "audio/webm" });
  // Send to backend or use browser STT
};
```

**Browser Support Detection:**
```typescript
const hasMediaDevices = typeof navigator.mediaDevices?.getUserMedia === "function";
const hasMediaRecorder = typeof MediaRecorder === "function";
const hasSpeechRecognition = "webkitSpeechRecognition" in window || "SpeechRecognition" in window;
const hasSpeechSynthesis = "speechSynthesis" in window;
```

### Transcript Preview & Edit

- User sees real-time transcript (browser STT) or server result
- Can **edit** before sending to orchestrator
- "Send" button submits corrected text

### Conversation Continuity

```typescript
// Maintains conversation_id across turns
const [conversationId, setConversationId] = useState<string | null>(null);

// On each turn:
const result = await converse(audioBlob, conversationId);
setConversationId(result.conversation_id);
// Append to message history
```

### TTS Playback

**Browser (Default):**
```typescript
const utterance = new SpeechSynthesisUtterance(text);
utterance.lang = "en-US";
utterance.rate = 1.0;
speechSynthesis.speak(utterance);
```

**Server (When Configured):**
```typescript
// Backend returns audio_url or base64
const audio = new Audio(audio_url);
await audio.play();
```

---

## Backend API (`app/api/voice.py`)

### GET `/api/voice/config`

Returns available providers:
```json
{
  "transcription": "browser|server",
  "speech": "browser|server"
}
```
- `browser` = Web Speech API available
- `server` = `STT_API_KEY` / `TTS_API_KEY` configured

### POST `/api/voice/transcribe`

**Request:** `multipart/form-data` with `file` (audio/webm, audio/mp4, audio/wav)

**Response 200:**
```json
{
  "text": "Transcribed text",
  "language": "en"
}
```

**Response 503:** `{"detail": "Server STT not configured. Set STT_API_KEY."}`

**Implementation:**
```python
@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    if not settings.stt_api_key:
        raise HTTPException(503, "Server STT not configured")
    
    audio_bytes = await file.read()
    
    if settings.stt_provider == "openai":
        return await openai_stt(audio_bytes, file.content_type)
    # ... other providers
```

### POST `/api/voice/converse`

**Full Pipeline:** STT → Orchestrator → TTS

**Request:** `multipart/form-data`
- `file`: Audio blob
- `conversation_id`: Optional existing conversation

**Response 200:**
```json
{
  "transcript": "User speech text",
  "response": "Assistant response text",
  "audio_url": "/api/voice/tts/...",  // Future: direct audio return
  "conversation_id": "...",
  "approval_needed": false,
  "approval_id": null
}
```

**Implementation:**
```python
@router.post("/converse")
async def converse(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # 1. Transcribe (server or return error for browser fallback)
    transcript = await transcribe_audio(file)
    
    # 2. Process through orchestrator (same as text chat)
    result = await process_message(
        db, user.id, transcript, 
        channel="voice", 
        conversation_id=conversation_id
    )
    
    # 3. Generate TTS if server provider configured
    audio_url = None
    if settings.tts_api_key:
        audio_url = await synthesize_speech(result["message"]["content"])
    
    return {
        "transcript": transcript,
        "response": result["message"]["content"],
        "audio_url": audio_url,
        "conversation_id": result["conversation_id"],
        "approval_needed": result["approval_needed"],
        "approval_id": result["approval_id"]
    }
```

---

## Server STT/TTS Providers

### OpenAI (Whisper + TTS)

**Environment:**
```bash
STT_PROVIDER=openai
STT_API_KEY=sk-...
TTS_PROVIDER=openai
TTS_API_KEY=sk-...
```

**STT Implementation:**
```python
async def openai_stt(audio_bytes: bytes, content_type: str) -> dict:
    # Convert to supported format if needed
    files = {"file": ("audio.webm", audio_bytes, content_type)}
    data = {"model": "whisper-1", "language": "en"}
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.ai_base_url}/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.stt_api_key}"},
            files=files,
            data=data
        )
        resp.raise_for_status()
        return {"text": resp.json()["text"], "language": "en"}
```

**TTS Implementation:**
```python
async def openai_tts(text: str) -> str:
    # Returns URL to streamed audio (or base64)
    data = {
        "model": "tts-1",
        "input": text,
        "voice": "alloy",  # alloy, echo, fable, onyx, nova, shimmer
        "response_format": "mp3"
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.ai_base_url}/audio/speech",
            headers={"Authorization": f"Bearer {settings.tts_api_key}"},
            json=data
        )
        resp.raise_for_status()
        # Save to temp file or return streaming response
        return save_and_return_url(resp.content)
```

### ElevenLabs (TTS Only)

```bash
TTS_PROVIDER=elevenlabs
TTS_API_KEY=sk-...
TTS_VOICE_ID=21m00Tcm4TlvDq8ikWAM  # Rachel
```

```python
async def elevenlabs_tts(text: str) -> str:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.tts_voice_id}"
    headers = {"xi-api-key": settings.tts_api_key, "Accept": "audio/mpeg"}
    data = {"text": text, "model_id": "eleven_monolingual_v1"}
    # ... similar to OpenAI
```

---

## Browser Fallback Behavior

| Feature | Browser API | Server Required? | Fallback |
|---------|-------------|------------------|----------|
| Microphone Capture | `MediaRecorder` | No | Shows "Unsupported browser" message |
| Speech Recognition | `webkitSpeechRecognition` | No | Text input fallback |
| Speech Synthesis | `speechSynthesis` | No | Text-only response |
| Server STT | N/A | `STT_API_KEY` | 503 → use browser STT |
| Server TTS | N/A | `TTS_API_KEY` | Use browser TTS |

**Graceful Degradation:**
1. Check `navigator.mediaDevices?.getUserMedia` → if missing, disable recording button
2. Check `SpeechRecognition` → if missing, show text input for transcript
3. Check `speechSynthesis` → if missing, don't auto-play responses
4. Server endpoints return 503 with clear message if keys not configured

---

## Conversation Flow (Voice)

```
User presses 🎤
    │
    ▼
MediaRecorder starts (audio/webm)
    │
    ▼
User speaks → presses 🛑
    │
    ▼
Blob created → Send to /api/voice/converse
    │
    ├── Backend: STT (server) → transcript
    │
    ├── Backend: process_message(transcript, channel="voice")
    │       ├── Retrieves memories
    │       ├── Calls AI provider with tools
    │       ├── If tool needs approval → creates ApprovalRequest
    │       │       └── Returns approval_needed=true
    │       └── Else executes tools, returns response
    │
    ├── Backend: TTS (server) → audio_url (if configured)
    │
    ▼
Frontend receives: { transcript, response, audio_url, conversation_id, approval_needed }
    │
    ├── Displays transcript (user can confirm/edit)
    ├── Displays assistant response
    ├── Plays audio_url OR uses speechSynthesis
    ├── If approval_needed: Shows approval UI (same as text chat)
    └── Stores conversation_id for next turn
```

---

## Approval Integration

Voice actions follow **identical approval flow** as text:

1. AI proposes `send_whatsapp` via voice
2. Backend creates `ApprovalRequest(channel="voice")`
3. Frontend shows approval card with payload preview
4. User taps "Approve" → `POST /api/approvals/{id}/approve`
5. Backend revalidates `payload_hash` → executes tool
6. Result spoken back via TTS

**No voice-specific bypass** — same security guarantees.

---

## Configuration

### Environment Variables

```bash
# Server STT (Optional - browser fallback exists)
STT_PROVIDER=openai|elevenlabs|google
STT_API_KEY=sk-...

# Server TTS (Optional - browser fallback exists)
TTS_PROVIDER=openai|elevenlabs|google
TTS_API_KEY=sk-...
TTS_VOICE_ID=...  # For ElevenLabs
```

### Frontend Detection

```typescript
// In voice/page.tsx - checks browser capabilities on mount
const [capabilities, setCapabilities] = useState({
  canRecord: false,
  canRecognize: false,
  canSpeak: false,
  serverStt: false,
  serverTts: false
});

useEffect(() => {
  setCapabilities({
    canRecord: typeof navigator.mediaDevices?.getUserMedia === "function",
    canRecognize: "webkitSpeechRecognition" in window || "SpeechRecognition" in window,
    canSpeak: "speechSynthesis" in window,
    serverStt: false,  // Filled from /api/voice/config
    serverTts: false
  });
  
  // Fetch server config
  fetch("/api/voice/config").then(r => r.json()).then(cfg => {
    setCapabilities(c => ({ ...c, serverStt: cfg.transcription === "server", serverTts: cfg.speech === "server" }));
  });
}, []);
```

---

## Testing

### Browser STT/TTS (No Keys Required)

```bash
# Start frontend
cd frontend && npm run dev

# Open http://localhost:3000/voice
# Click microphone, speak, see transcript, hear response
```

### Server STT/TTS (Requires Keys)

```bash
# Backend .env
STT_PROVIDER=openai
STT_API_KEY=sk-your-key
TTS_PROVIDER=openai
TTS_API_KEY=sk-your-key

# Restart backend
python -m uv run uvicorn app.main:app --reload
```

### Unit Tests

```python
# backend/tests/test_integrations.py
async def test_voice_config_and_transcription_unconfigured(client, auth):
    # Config endpoint works without keys
    res = await client.get("/api/voice/config")
    assert res.json() == {"transcription": "browser", "speech": "browser"}
    
    # Transcribe returns 503 without STT_API_KEY
    upload = await client.post(
        "/api/voice/transcribe", 
        headers=auth, 
        files={"file": ("a.webm", b"fake", "audio/webm")}
    )
    assert upload.status_code == 503
    assert "not configured" in upload.json()["detail"]
```

### Conversation Continuity Test

```python
async def test_conversation_continuity(client, auth):
    # First message creates conversation
    r1 = await client.post("/api/chat", headers=auth, json={"content": "My name is Alice"})
    conv_id = r1.json()["conversation_id"]
    
    # Second message uses same conversation
    r2 = await client.post(f"/api/conversations/{conv_id}/messages", headers=auth, json={"content": "What's my name?"})
    assert r2.json()["conversation_id"] == conv_id
    
    # Verify context retained
    convo = await client.get(f"/api/conversations/{conv_id}", headers=auth)
    assert "Alice" in convo.json()["messages"][-1]["content"]
```

---

## Browser Compatibility

| Browser | MediaRecorder | SpeechRecognition | SpeechSynthesis |
|---------|---------------|-------------------|-----------------|
| Chrome  | ✅ | ✅ (webkit) | ✅ |
| Firefox | ✅ | ❌ | ✅ |
| Safari  | ✅ | ✅ (webkit) | ✅ |
| Edge    | ✅ | ✅ (webkit) | ✅ |
| Mobile Chrome | ✅ | ✅ | ✅ |
| Mobile Safari | ✅ | ✅ | ✅ |

**Firefox Note:** No SpeechRecognition → text input fallback shown automatically.

---

## Future Enhancements

| Feature | Status |
|---------|--------|
| Streaming STT (real-time) | Planned |
| Voice Activity Detection (VAD) | Planned |
| Wake Word Detection | Planned |
| Multi-language STT/TTS | Planned |
| Voice Cloning (ElevenLabs) | Planned |
| Offline-First (IndexedDB queue) | Planned |
| Push-to-Talk Hardware Button | Idea |