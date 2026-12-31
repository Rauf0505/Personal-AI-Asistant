"use client";
import React, { useEffect, useRef, useState } from "react";
import { API_URL, formatLocal, get } from "@/lib/api";
import { ErrorBanner, PageHeader } from "@/components/UI";

export default function VoicePage() {
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [reply, setReply] = useState("");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [config, setConfig] = useState<{ transcription: string; speech: string } | null>(null);
  const [supported, setSupported] = useState(true);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recognitionRef = useRef<any>(null);
  const transcriptRef = useRef("");

  useEffect(() => { get("/api/voice/config").then(setConfig).catch(() => {}); if (typeof window !== "undefined") setSupported(typeof navigator.mediaDevices?.getUserMedia === "function" && typeof (window as any).MediaRecorder === "function"); }, []);

  const start = async () => {
    setError(null); setReply(""); setTranscript(""); transcriptRef.current = "";
    if (!supported) { setError("Audio recording is not supported in this browser."); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => { if (e.data.size) chunksRef.current.push(e.data); };
      rec.onstop = () => { stream.getTracks().forEach((t) => t.stop()); processAudio(new Blob(chunksRef.current, { type: rec.mimeType || "audio/webm" })); };
      rec.start();
      recorderRef.current = rec;
      setRecording(true);
      const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SR && config?.transcription === "browser") {
        const r = new SR(); r.lang = "en-US"; r.interimResults = true;
        r.onresult = (ev: any) => { const text = Array.from(ev.results).map((x: any) => x[0].transcript).join(""); transcriptRef.current = text; setTranscript(text); };
        r.start(); recognitionRef.current = r;
      }
    } catch (e: any) { setError("Microphone permission denied or unavailable: " + e.message); }
  };

  const stop = () => {
    recognitionRef.current?.stop();
    recorderRef.current?.stop();
    setRecording(false);
  };

  const speakBrowser = (text: string) => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      const u = new SpeechSynthesisUtterance(text);
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    }
  };

  const processAudio = async (blob: Blob) => {
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", blob, "voice.webm");
      fd.append("provide_audio", "true");
      const res = await fetch(`${API_URL}/api/voice/converse`, {
        method: "POST", headers: { Authorization: `Bearer ${localStorage.getItem("kanso_token")}` }, body: fd,
      });
      const data = await res.json();
      if (!res.ok) {
        // Fallback: if browser captured a transcript, send it through normal chat orchestration
        const browserTranscript = transcriptRef.current;
        if (res.status === 503 && browserTranscript.trim()) {
          const chatResponse = await fetch(`${API_URL}/api/chat`, {
            method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${localStorage.getItem("kanso_token")}` },
            body: JSON.stringify({ content: browserTranscript, channel: "voice" }),
          });
          const chat = await chatResponse.json();
          if (!chatResponse.ok) throw new Error(chat.detail || "Voice request failed");
          setTranscript(browserTranscript);
          setReply(chat.message?.content || "");
          speakBrowser(chat.message?.content || "");
          return;
        }
        throw new Error(data.detail || "Voice processing failed");
      }
      setTranscript(data.transcript);
      setReply(data.reply?.content || "");
      if (data.audio_base64) {
        const url = `data:audio/mp3;base64,${data.audio_base64}`;
        setAudioUrl(url);
        new Audio(url).play().catch(() => speakBrowser(data.reply?.content || ""));
      } else {
        speakBrowser(data.reply?.content || "");
        if (data.audio_error) setError(`Spoken playback used browser speech: ${data.audio_error}`);
      }
    } catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  };

  return (
    <div className="max-w-2xl">
      <PageHeader title="Voice assistant" subtitle="Speak a request, see the transcript, hear the confirmation." />
      <ErrorBanner error={error} />
      <div className="k-card flex flex-col items-center p-gutter-xl text-center">
        <button onClick={recording ? stop : start} disabled={busy}
          className={`flex h-24 w-24 items-center justify-center rounded-full transition-colors ${recording ? "bg-light-error text-white" : "bg-light-primary text-light-on-primary dark:bg-dark-primary dark:text-dark-on-primary"}`}
          aria-label={recording ? "Stop recording" : "Start recording"}>
          <span className="material-symbols-outlined text-[40px]">{recording ? "stop" : "mic"}</span>
        </button>
        <p className="mt-4 text-title-lg">{busy ? "Processing your voice…" : recording ? "Listening… tap to stop" : "Tap to speak"}</p>
        <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Transcription: {config?.transcription || "…"} · Speech: {config?.speech || "…"}</p>
        {transcript && <div className="mt-6 w-full rounded border border-light-outline-variant dark:border-dark-outline-variant p-4 text-left"><div className="text-label-md uppercase text-light-on-surface-variant">Transcript</div><p className="mt-1 text-body-md">{transcript}</p></div>}
        {reply && <div className="mt-4 w-full rounded bg-light-primary-container p-4 text-left text-body-md text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container"><div className="text-label-md uppercase opacity-70">Assistant</div><p className="mt-1">{reply}</p></div>}
        {audioUrl && <audio controls src={audioUrl} className="mt-4 w-full" />}
        {!supported && <p className="mt-4 text-body-sm text-light-error">This browser does not support microphone recording.</p>}
      </div>
    </div>
  );
}
