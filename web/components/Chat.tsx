"use client";

import { useChat } from "@ai-sdk/react";
import { useCallback, useEffect, useRef, useState } from "react";
import TrackingCard from "./TrackingCard";
import { speak, useVoice } from "./voice";

function Trace({ part }: { part: any }) {
  const out = part.output;
  const outcome = part.state !== "output-available" ? "running…" : out?.ok ? "ok" : out?.error?.code ?? "error";
  return (
    <details className={`trace ${out && !out.ok ? "refused" : ""}`}>
      <summary><code>{part.toolName}</code> {JSON.stringify(part.input ?? {})} → <b>{outcome}</b></summary>
      <pre>{JSON.stringify(out, null, 2)}</pre>
    </details>
  );
}

// Models like **bold**; render just that rather than pulling in a Markdown library.
const withBold = (text: string) =>
  text.split(/\*\*(.+?)\*\*/g).map((piece, i) => (i % 2 ? <b key={i}>{piece}</b> : piece));

function CartPanel({ version }: { version: number }) {
  const [cart, setCart] = useState<any>(null);
  useEffect(() => {
    fetch("/api/cart").then((r) => r.json()).then((body) => setCart(body.data ?? null)).catch(() => setCart(null));
  }, [version]);
  return (
    <aside>
      <h2>Your cart</h2>
      {!cart?.lines?.length ? <p>The cart is empty.</p> : (
        <>
          <p><b>{cart.restaurant_name}</b></p>
          <ul>{cart.lines.map((l: any) => <li key={l.dish_id}>{l.quantity} × {l.name}<span>₹{l.line_total}</span></li>)}</ul>
          <p className="total">Total <span>₹{cart.total}</span></p>
          <p>Arrives in about {cart.eta_minutes} min</p>
        </>
      )}
    </aside>
  );
}

export default function Chat() {
  const [input, setInput] = useState("");
  const { messages, sendMessage, status, error } = useChat();
  const busy = status === "submitted" || status === "streaming";
  const [spoken, setSpoken] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  // Refresh the cart each time a tool finishes.
  const version = messages.reduce(
    (n, m) => n + m.parts.filter((p: any) => p.state === "output-available").length, 0);
  // Braces matter: newer browsers return a value from scrollIntoView, which React would treat as a cleanup.
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages]);

  const send = useCallback((text: string) => {
    if (!text.trim() || busy) return;
    sendMessage({ text });
    setInput("");
  }, [busy, sendMessage]);
  const { canListen, listening, listen } = useVoice(send);

  // Read each finished reply aloud when the toggle is on.
  const said = useRef("");
  useEffect(() => {
    const last = messages[messages.length - 1];
    if (!spoken || busy || last?.role !== "assistant" || said.current === last.id) return;
    said.current = last.id;
    speak(last.parts.map((p: any) => (p.type === "text" ? p.text : "")).join(" "));
  }, [messages, busy, spoken]);

  return (
    <div className="layout">
      <section>
        <div className="messages">
          {!messages.length && <p>Try: “something spicy under ₹300 in 30 minutes, no peanuts”.</p>}
          {messages.map((m) => (
            <div key={m.id} className={`message ${m.role}`}>
              {m.parts.map((part: any, i) =>
                part.type === "text" ? <p key={i}>{withBold(part.text)}</p>
                  : part.type === "dynamic-tool" ? <Trace key={i} part={part} /> : null)}
              {m.parts.map((part: any) =>
                part.toolName === "place_order" && part.output?.ok
                  ? <TrackingCard key={part.output.data.order_id} orderId={part.output.data.order_id} /> : null)}
            </div>
          ))}
          {error && <p className="error">{error.message}</p>}
          <div ref={end} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(input); }}>
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="What would you like to eat?" />
          {canListen && (
            <button type="button" onClick={listen} disabled={busy} aria-label="Speak your order">
              {listening ? "Listening…" : "🎤"}
            </button>
          )}
          <button disabled={busy}>{busy ? "…" : "Send"}</button>
        </form>
        <label className="speak"><input type="checkbox" checked={spoken} onChange={(e) => setSpoken(e.target.checked)} /> Read replies aloud</label>
      </section>
      <CartPanel version={version} />
    </div>
  );
}
