import { useRef, useState } from "react";
import { Loader2, Mic, Square } from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const MAX_MS = 30_000;

export function VoiceInput({ onTranscript, language, testid = "voice-input-button", label = "Speak" }) {
  const [state, setState] = useState("idle"); // idle | recording | transcribing | error
  const [errorText, setErrorText] = useState("");
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const timerRef = useRef(null);

  const stop = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    clearTimeout(timerRef.current);
  };

  const start = async () => {
    if (state === "recording") { stop(); return; }
    setErrorText("");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setErrorText("Voice input isn't supported in this browser.");
      setState("error");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
      const recorder = new MediaRecorder(stream, { mimeType: mime });
      chunksRef.current = [];
      recorder.ondataavailable = (event) => { if (event.data && event.data.size) chunksRef.current.push(event.data); };
      recorder.onstop = async () => {
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        const blob = new Blob(chunksRef.current, { type: mime });
        chunksRef.current = [];
        if (!blob.size) { setState("idle"); return; }
        setState("transcribing");
        try {
          const form = new FormData();
          form.append("file", blob, "clip.webm");
          if (language) form.append("language", language);
          const response = await fetch(`${API}/stt`, { method: "POST", body: form });
          if (!response.ok) throw new Error("stt-failed");
          const json = await response.json();
          const text = (json.text || "").trim();
          if (text) onTranscript(text);
          setState("idle");
        } catch {
          setErrorText("Could not transcribe. Try again.");
          setState("error");
          setTimeout(() => setState("idle"), 2500);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setState("recording");
      timerRef.current = setTimeout(stop, MAX_MS);
    } catch {
      setErrorText("Microphone permission was blocked.");
      setState("error");
      setTimeout(() => setState("idle"), 2500);
    }
  };

  const Icon = state === "transcribing" ? Loader2 : state === "recording" ? Square : Mic;
  const copy = state === "transcribing" ? "Transcribing…" : state === "recording" ? "Stop" : state === "error" ? "Retry voice" : label;

  return (
    <span className="voice-input-wrap">
      <button
        type="button"
        className={`voice-input-btn ${state}`}
        onClick={start}
        disabled={state === "transcribing"}
        aria-label={copy}
        data-testid={testid}
        title="Speak to fill this field"
      >
        <Icon size={13} className={state === "transcribing" ? "spin" : ""} />
        <span>{copy}</span>
      </button>
      {errorText && <span className="voice-input-error">{errorText}</span>}
    </span>
  );
}
