"use client";

/**
 * useSpeechSynthesis
 *
 * Wraps the browser Web Speech Synthesis API.
 *
 * Behaviours:
 *   - Strips markdown/emoji before speaking (they produce odd TTS output).
 *   - Picks the best available voice for the chosen locale, falling back to
 *     any voice if no locale-specific one exists.
 *   - Calls onEnd when the utterance completes or is cancelled.
 *   - cancel() stops mid-sentence immediately (used for user interrupt).
 *
 * Voice availability varies by OS/browser:
 *   - macOS: Lekha (hi-IN), Meera or Samantha as fallback
 *   - Android Chrome: typically has hi-IN and mr-IN voices
 *   - iOS Safari: has en-IN; hi-IN/mr-IN may need locale download in Settings
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { Language } from "@/types";

export interface SpeechSynthesisHook {
  speak: (text: string, onEnd?: () => void) => void;
  cancel: () => void;
  isSpeaking: boolean;
  isSupported: boolean;
}

// Characters/patterns to strip before speaking
const STRIP_RE = /[\u{1F300}-\u{1FFFF}]|[\u2600-\u27FF]|[*_`#>|]/gu;

function cleanForSpeech(text: string): string {
  return text
    .replace(STRIP_RE, "")
    .replace(/₹(\d+)/g, "$1 rupees")
    .replace(/\n{2,}/g, ". ")
    .replace(/\n/g, ", ")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function pickVoice(voices: SpeechSynthesisVoice[], lang: Language): SpeechSynthesisVoice | null {
  // Exact locale match first (e.g. "hi-IN")
  const exact = voices.find((v) => v.lang === lang);
  if (exact) return exact;

  // Language prefix match (e.g. "hi" for "hi-IN")
  const prefix = lang.split("-")[0];
  const prefixMatch = voices.find((v) => v.lang.startsWith(prefix));
  if (prefixMatch) return prefixMatch;

  // en-IN as universal fallback
  const enIN = voices.find((v) => v.lang === "en-IN");
  if (enIN) return enIN;

  // Any English voice
  const anyEn = voices.find((v) => v.lang.startsWith("en"));
  return anyEn ?? null;
}

export function useSpeechSynthesis(language: Language): SpeechSynthesisHook {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const onEndRef = useRef<(() => void) | undefined>(undefined);

  const isSupported =
    typeof window !== "undefined" && "speechSynthesis" in window;

  // Voices load asynchronously on first access — pre-warm them
  useEffect(() => {
    if (!isSupported) return;
    // Calling getVoices() triggers the voiceschanged event on some browsers
    window.speechSynthesis.getVoices();
  }, [isSupported]);

  const cancel = useCallback(() => {
    if (!isSupported) return;
    window.speechSynthesis.cancel();
    setIsSpeaking(false);
    utteranceRef.current = null;
  }, [isSupported]);

  const speak = useCallback(
    (text: string, onEnd?: () => void) => {
      if (!isSupported || !text.trim()) return;

      // Cancel anything currently playing (user interrupt)
      window.speechSynthesis.cancel();

      const cleaned = cleanForSpeech(text);
      if (!cleaned) return;

      const utterance = new SpeechSynthesisUtterance(cleaned);
      utterance.lang = language;
      utterance.rate = 0.95;
      utterance.pitch = 1.0;

      // Pick a voice — voices may not be loaded yet on first call
      const voices = window.speechSynthesis.getVoices();
      const voice = pickVoice(voices, language);
      if (voice) utterance.voice = voice;

      onEndRef.current = onEnd;

      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => {
        setIsSpeaking(false);
        utteranceRef.current = null;
        onEndRef.current?.();
      };
      utterance.onerror = (e) => {
        // "interrupted" is expected when cancel() is called
        if (e.error !== "interrupted" && e.error !== "canceled") {
          console.warn("SpeechSynthesis error:", e.error);
        }
        setIsSpeaking(false);
        utteranceRef.current = null;
      };

      utteranceRef.current = utterance;
      window.speechSynthesis.speak(utterance);
    },
    [isSupported, language]
  );

  // Cancel on unmount
  useEffect(() => {
    return () => {
      if (isSupported) window.speechSynthesis.cancel();
    };
  }, [isSupported]);

  return { speak, cancel, isSpeaking, isSupported };
}
