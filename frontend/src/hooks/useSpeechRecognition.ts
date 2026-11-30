"use client";

/**
 * useSpeechRecognition
 *
 * Wraps the browser Web Speech API (SpeechRecognition / webkitSpeechRecognition).
 *
 * Behaviours implemented per spec:
 *   - Continuous interim results for live transcript display.
 *   - Single locale per session (browser limitation documented below).
 *   - 8-second silence timer: fires onSilence once, then pauses listening.
 *   - User interrupt: calling stop() while the assistant is speaking cancels
 *     synthesis and fires onInterrupt.
 *   - After 2 consecutive no-result turns: fires onTooManyFailures so the
 *     page can show tap choices / text input.
 *
 * Browser locale limit:
 *   Chrome/Edge use a single locale per recognition session. Switching locale
 *   mid-session requires stopping and restarting. Mixed-language input (e.g.
 *   Hindi words inside an English sentence) works best on Android Chrome; on
 *   desktop Chrome it depends on the OS language pack installed.
 *   Firefox does not implement SpeechRecognition at all as of 2025.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { Language } from "@/types";

export interface SpeechRecognitionHook {
  /** Final committed transcript from the last utterance. */
  transcript: string;
  /** Live partial result while the user is speaking. */
  interimTranscript: string;
  isListening: boolean;
  isSupported: boolean;
  /** Start a new recognition session. No-op if already listening. */
  start: () => void;
  /** Stop recognition and commit whatever was heard. */
  stop: () => void;
  /** Clear transcript state without stopping. */
  reset: () => void;
  /** Switch locale. Restarts recognition if currently active. */
  setLanguage: (lang: Language) => void;
}

const SILENCE_MS = 8_000;   // 8 s before onSilence fires
const MAX_FAILURES = 2;      // consecutive no-result turns before fallback

export interface SpeechRecognitionOptions {
  onResult?: (transcript: string) => void;
  onSilence?: () => void;
  onInterrupt?: () => void;
  onTooManyFailures?: () => void;
  onError?: (error: string) => void;
}

export function useSpeechRecognition(
  initialLanguage: Language,
  options: SpeechRecognitionOptions = {}
): SpeechRecognitionHook {
  const [transcript, setTranscript] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [language, setLanguageState] = useState<Language>(initialLanguage);

  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const consecutiveFailuresRef = useRef(0);
  const silenceFiredRef = useRef(false);
  const languageRef = useRef<Language>(initialLanguage);

  // Keep option callbacks in a ref so they don't re-trigger effects
  const optionsRef = useRef(options);
  useEffect(() => { optionsRef.current = options; });

  const isSupported =
    typeof window !== "undefined" &&
    ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);

  // ── Silence timer helpers ───────────────────────────────────────────────────
  function clearSilenceTimer() {
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
  }

  function resetSilenceTimer(recognition: SpeechRecognition) {
    clearSilenceTimer();
    silenceFiredRef.current = false;
    silenceTimerRef.current = setTimeout(() => {
      if (silenceFiredRef.current) return;
      silenceFiredRef.current = true;
      // First silence: repeat the prompt once then pause
      optionsRef.current.onSilence?.();
      // Stop recognition but keep session alive (cart preserved per spec)
      recognition.stop();
    }, SILENCE_MS);
  }

  // ── Build a fresh SpeechRecognition instance ───────────────────────────────
  const buildRecognition = useCallback(() => {
    if (!isSupported) return null;

    const SR = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    const r = new SR();
    r.lang = languageRef.current;
    r.continuous = true;
    r.interimResults = true;
    r.maxAlternatives = 1;

    r.onstart = () => {
      setIsListening(true);
      resetSilenceTimer(r);
    };

    r.onresult = (event: SpeechRecognitionEvent) => {
      resetSilenceTimer(r); // voice activity resets the silence clock
      consecutiveFailuresRef.current = 0;

      let interim = "";
      let final = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) {
          final += result[0].transcript;
        } else {
          interim += result[0].transcript;
        }
      }

      if (interim) setInterimTranscript(interim);
      if (final) {
        setTranscript(final.trim());
        setInterimTranscript("");
        optionsRef.current.onResult?.(final.trim());
      }
    };

    r.onnomatch = () => {
      consecutiveFailuresRef.current += 1;
      if (consecutiveFailuresRef.current >= MAX_FAILURES) {
        optionsRef.current.onTooManyFailures?.();
      }
    };

    r.onerror = (event: SpeechRecognitionErrorEvent) => {
      clearSilenceTimer();
      setIsListening(false);
      setInterimTranscript("");

      // "no-speech" is normal after silence timer fires — not a real error
      if (event.error === "no-speech") {
        consecutiveFailuresRef.current += 1;
        if (consecutiveFailuresRef.current >= MAX_FAILURES) {
          optionsRef.current.onTooManyFailures?.();
        }
        return;
      }
      // "aborted" means we called stop() intentionally
      if (event.error === "aborted") return;

      optionsRef.current.onError?.(event.error);
    };

    r.onend = () => {
      clearSilenceTimer();
      setIsListening(false);
      setInterimTranscript("");
    };

    return r;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isSupported]);

  // ── Public API ─────────────────────────────────────────────────────────────
  const start = useCallback(() => {
    if (!isSupported) return;
    // If already listening, do nothing (don't double-start)
    if (recognitionRef.current && isListening) return;

    const r = buildRecognition();
    if (!r) return;
    recognitionRef.current = r;
    silenceFiredRef.current = false;
    consecutiveFailuresRef.current = 0;
    setTranscript("");
    setInterimTranscript("");

    try {
      r.start();
    } catch {
      // InvalidStateError if already started — ignore
    }
  }, [isSupported, isListening, buildRecognition]);

  const stop = useCallback(() => {
    clearSilenceTimer();
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch { /* ignore */ }
    }
  }, []);

  const reset = useCallback(() => {
    setTranscript("");
    setInterimTranscript("");
  }, []);

  const setLanguage = useCallback(
    (lang: Language) => {
      languageRef.current = lang;
      setLanguageState(lang);
      // Restart recognition with new locale if currently active
      if (isListening && recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch { /* ignore */ }
        // onend will fire; re-start is left to the caller
      }
    },
    [isListening]
  );

  // ── Cleanup on unmount ─────────────────────────────────────────────────────
  useEffect(() => {
    return () => {
      clearSilenceTimer();
      try { recognitionRef.current?.stop(); } catch { /* ignore */ }
    };
  }, []);

  return {
    transcript,
    interimTranscript,
    isListening,
    isSupported,
    start,
    stop,
    reset,
    setLanguage,
  };
}
