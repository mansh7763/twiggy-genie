"use client";

import { useEffect, useRef, useState } from "react";

/** Speech in and out with the browser's own APIs. `canListen` is false where unsupported. */
export function useVoice(onHeard: (text: string) => void) {
  const [canListen, setCanListen] = useState(false);
  const [listening, setListening] = useState(false);
  const heard = useRef(onHeard);
  heard.current = onHeard;
  const recognition = useRef<any>(null);

  useEffect(() => {
    const Recognition = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition;
    if (!Recognition) return;
    const r = new Recognition();
    r.lang = "en-IN"; // handles English and Hinglish
    r.onresult = (event: any) => heard.current(event.results[0][0].transcript);
    r.onend = () => setListening(false);
    r.onerror = () => setListening(false);
    recognition.current = r;
    setCanListen(true);
    return () => r.abort();
  }, []);

  function listen() {
    if (!recognition.current || listening) return;
    window.speechSynthesis?.cancel();
    recognition.current.start();
    setListening(true);
  }

  return { canListen, listening, listen };
}

export function speak(text: string) {
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text.replace(/[*_#`|]/g, " "));
  utterance.lang = /[ऀ-ॿ]/.test(text) ? "hi-IN" : "en-IN";
  window.speechSynthesis.speak(utterance);
}
