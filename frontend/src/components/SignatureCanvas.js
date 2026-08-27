import { useEffect, useRef, useState } from "react";

export function SignatureCanvas({ value, onChange, onClear }) {
  const canvasRef = useRef(null);
  const drawing = useRef(false);
  const [hasInk, setHasInk] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ratio = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * ratio;
    canvas.height = rect.height * ratio;
    const context = canvas.getContext("2d");
    context.scale(ratio, ratio);
    context.lineWidth = 2.2;
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = "#087f7a";
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !value || hasInk) return;
    if (typeof value === "string" && value.startsWith("data:image")) return;
    const context = canvas.getContext("2d");
    context.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
    context.font = "italic 28px cursive";
    context.fillStyle = "#087f7a";
    context.fillText(value, 22, 62);
  }, [value, hasInk]);

  const point = (event) => {
    const rect = canvasRef.current.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  };

  const emit = () => {
    try {
      const dataUrl = canvasRef.current.toDataURL("image/png");
      onChange(dataUrl);
    } catch {
      onChange("Drawn signature");
    }
  };

  const start = (event) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    const p = point(event);
    const context = canvasRef.current.getContext("2d");
    context.beginPath();
    context.moveTo(p.x, p.y);
    drawing.current = true;
    setHasInk(true);
  };
  const move = (event) => {
    if (!drawing.current) return;
    const p = point(event);
    const context = canvasRef.current.getContext("2d");
    context.lineTo(p.x, p.y);
    context.stroke();
  };
  const stop = () => {
    if (drawing.current) {
      drawing.current = false;
      emit();
    }
  };
  const clear = () => {
    const canvas = canvasRef.current;
    const context = canvas.getContext("2d");
    context.clearRect(0, 0, canvas.width, canvas.height);
    setHasInk(false);
    onClear();
  };

  return (
    <div className="signature-canvas-wrap">
      <canvas
        ref={canvasRef}
        className="signature-canvas"
        onPointerDown={start}
        onPointerMove={move}
        onPointerUp={stop}
        onPointerCancel={stop}
        data-testid="signature-canvas"
        aria-label="Draw signature"
      />
      <button className="text-btn" onClick={clear} data-testid="clear-canvas-signature-button">Clear drawing</button>
    </div>
  );
}
