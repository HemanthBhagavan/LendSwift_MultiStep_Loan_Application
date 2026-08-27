import { useEffect, useRef, useState } from "react";
import { Loader2, Pause, Volume2 } from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export function ReadAloudButton({ text, label = "Read aloud", testid = "read-aloud-button" }) {
  const [state, setState] = useState("idle"); // idle | loading | playing | error
  const audioRef = useRef(null);
  const urlRef = useRef(null);

  useEffect(() => () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = "";
    }
    if (urlRef.current) URL.revokeObjectURL(urlRef.current);
  }, []);

  const stop = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setState("idle");
  };

  const play = async () => {
    if (state === "playing") { stop(); return; }
    const clean = (text || "").trim();
    if (!clean) return;
    setState("loading");
    try {
      const response = await fetch(`${API}/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: clean, voice: "nova" }),
      });
      if (!response.ok) throw new Error("tts-failed");
      const blob = await response.blob();
      if (urlRef.current) URL.revokeObjectURL(urlRef.current);
      const url = URL.createObjectURL(blob);
      urlRef.current = url;
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => setState("idle");
      audio.onerror = () => setState("error");
      await audio.play();
      setState("playing");
    } catch {
      setState("error");
      setTimeout(() => setState("idle"), 2500);
    }
  };

  const Icon = state === "loading" ? Loader2 : state === "playing" ? Pause : Volume2;
  const copy = state === "loading" ? "Loading…" : state === "playing" ? "Stop" : state === "error" ? "Try again" : label;

  return (
    <button
      type="button"
      className={`read-aloud-btn ${state}`}
      onClick={play}
      disabled={state === "loading"}
      aria-label={copy}
      data-testid={testid}
    >
      <Icon size={15} className={state === "loading" ? "spin" : ""} />
      <span>{copy}</span>
    </button>
  );
}
