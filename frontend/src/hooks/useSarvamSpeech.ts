"use client";

/**
 * useSarvamSpeech
 *
 * Replaces browser SpeechRecognition + SpeechSynthesis with Sarvam APIs:
 *   STT  — POST /sarvam/transcribe  (Saaras v4)
 *   TTS  — POST /sarvam/speak       (Bulbul v4 Flash)
 *
 * Recognition: records via MediaRecorder (WebM/Opus or fallback to WAV),
 * sends to backend, returns final transcript. No interim results (Sarvam
 * REST STT is batch-per-utterance, not streaming).
 *
 * To use: swap useSpeechRecognition / useSpeechSynthesis for this hook in page.tsx.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { Language } from "@/types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const SILENCE_MS = 8_000;

// ── Types matching the existing hook interfaces ────────────────────────────────

export interface SarvamSpeechHook {
  // Recognition
  transcript: string;
  interimTranscript: string;   // always "" — Sarvam REST has no interim results
  isListening: boolean;
  isRecognitionSupported: boolean;
  startListening: () => void;
  stopListening: () => void;
  resetTranscript: () => void;

  // Synthesis
  isSpeaking: boolean;
  isSynthesisSupported: boolean;
  speak: (text: string, onEnd?: () => void) => void;
  cancelSpeech: () => void;

  // Shared
  setLanguage: (lang: Language) => void;
}

// ── Helpers ────────────────────────────────────────────────────────────────────

function cleanForSpeech(text: string): string {
  return text
    .replace(/[\u{1F300}-\u{1FFFF}]|[\u2600-\u27FF]|[*_`#>|]/gu, "")
    .replace(/₹(\d+)/g, "$1 rupees")
    .replace(/\n{2,}/g, ". ")
    .replace(/\n/g, ", ")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function getMimeType(): string {
  const types = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
  return types.find((t) => MediaRecorder.isTypeSupported(t)) ?? "audio/webm";
}

function mimeToExt(mime: string): string {
  if (mime.includes("ogg")) return "ogg";
  if (mime.includes("mp4")) return "mp4";
  return "webm";
}

// ── Hook ───────────────────────────────────────────────────────────────────────

export function useSarvamSpeech(
  initialLanguage: Language,
  options: {
    onResult?: (transcript: string) => void;
    onSilence?: () => void;
    onError?: (msg: string) => void;
  } = {}
): SarvamSpeechHook {
  const [transcript, setTranscript] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const languageRef = useRef<Language>(initialLanguage);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const onEndRef = useRef<(() => void) | undefined>(undefined);
  const optionsRef = useRef(options);
  useEffect(() => { optionsRef.current = options; });

  const isRecognitionSupported =
    typeof window !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
  const isSynthesisSupported = true; // always true — we use the Audio element

  // ── Silence timer ────────────────────────────────────────────────────────────
  function clearSilenceTimer() {
    if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
  }

  function startSilenceTimer() {
    clearSilenceTimer();
    silenceTimerRef.current = setTimeout(() => {
      optionsRef.current.onSilence?.();
      stopListening();
    }, SILENCE_MS);
  }

  // ── Send audio to Sarvam STT ─────────────────────────────────────────────────
  async function sendAudio(blob: Blob, mimeType: string) {
    const ext = mimeToExt(mimeType);
    const form = new FormData();
    form.append("file", blob, `recording.${ext}`);
    form.append("language_code", languageRef.current);

    try {
      const res = await fetch(`${API}/sarvam/transcribe`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        const err = await res.text();
        optionsRef.current.onError?.(`STT error ${res.status}: ${err}`);
        return;
      }
      const data = await res.json();
      const text: string = data.transcript ?? "";
      if (text.trim()) {
        setTranscript(text);
        optionsRef.current.onResult?.(text);
      }
    } catch (e) {
      optionsRef.current.onError?.(`STT network error: ${e}`);
    }
  }

  // ── Start listening ──────────────────────────────────────────────────────────
  const startListening = useCallback(async () => {
    if (!isRecognitionSupported || isListening) return;

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      optionsRef.current.onError?.("Microphone permission denied.");
      return;
    }

    const mimeType = getMimeType();
    const recorder = new MediaRecorder(stream, { mimeType });
    chunksRef.current = [];

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };

    recorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      setIsListening(false);
      clearSilenceTimer();
      if (chunksRef.current.length) {
        const blob = new Blob(chunksRef.current, { type: mimeType });
        await sendAudio(blob, mimeType);
      }
    };

    recorderRef.current = recorder;
    recorder.start(250); // collect chunks every 250ms
    setIsListening(true);
    setTranscript("");
    startSilenceTimer();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isListening, isRecognitionSupported]);

  // ── Stop listening ───────────────────────────────────────────────────────────
  const stopListening = useCallback(() => {
    clearSilenceTimer();
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  }, []);

  const resetTranscript = useCallback(() => setTranscript(""), []);

  // ── TTS via Sarvam ───────────────────────────────────────────────────────────
  const speak = useCallback(
    async (text: string, onEnd?: () => void) => {
      // Cancel any current speech first
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }

      const cleaned = cleanForSpeech(text);
      if (!cleaned) { onEnd?.(); return; }

      onEndRef.current = onEnd;
      setIsSpeaking(true);

      try {
        const res = await fetch(`${API}/sarvam/speak`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: cleaned,
            language_code: languageRef.current,
          }),
        });

        if (!res.ok) {
          setIsSpeaking(false);
          onEndRef.current?.();
          return;
        }

        const arrayBuffer = await res.arrayBuffer();
        const blob = new Blob([arrayBuffer], { type: "audio/wav" });
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audioRef.current = audio;

        audio.onended = () => {
          URL.revokeObjectURL(url);
          setIsSpeaking(false);
          audioRef.current = null;
          onEndRef.current?.();
        };

        audio.onerror = () => {
          URL.revokeObjectURL(url);
          setIsSpeaking(false);
          audioRef.current = null;
          onEndRef.current?.();
        };

        await audio.play();
      } catch {
        setIsSpeaking(false);
        onEndRef.current?.();
      }
    },
    [] // language read from ref, no dep needed
  );

  const cancelSpeech = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setIsSpeaking(false);
  }, []);

  const setLanguage = useCallback((lang: Language) => {
    languageRef.current = lang;
    // Stop recording so the next session uses the new locale
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearSilenceTimer();
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
      if (audioRef.current) audioRef.current.pause();
    };
  }, []);

  return {
    transcript,
    interimTranscript: "",
    isListening,
    isRecognitionSupported,
    startListening,
    stopListening,
    resetTranscript,
    isSpeaking,
    isSynthesisSupported,
    speak,
    cancelSpeech,
    setLanguage,
  };
}
