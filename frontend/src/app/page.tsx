"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import Cart from "@/components/Cart";
import ConfirmView from "@/components/ConfirmView";
import DemoControls from "@/components/DemoControls";
import MicButton from "@/components/MicButton";
import OrderSuccess from "@/components/OrderSuccess";
import ResultCards from "@/components/ResultCards";
import TextInput from "@/components/TextInput";
import Transcript from "@/components/Transcript";
import { useSpeechRecognition } from "@/hooks/useSpeechRecognition";
import { useSpeechSynthesis } from "@/hooks/useSpeechSynthesis";
import { api } from "@/lib/api";
import type { CartItem, ChatResponse, Language, MicState, PriceBreakdown } from "@/types";
import { LANGUAGE_LABELS } from "@/types";

interface Message {
  role: "user" | "assistant";
  content: string;
}

// How long to wait after the agent reads back before auto-listening again
const LISTEN_DELAY_MS = 600;

export default function Home() {
  // ── Session ────────────────────────────────────────────────────────────────
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [language, setLanguage] = useState<Language>("en-IN");
  const sessionStarted = useRef(false);

  // ── Conversation state ─────────────────────────────────────────────────────
  const [messages, setMessages] = useState<Message[]>([]);
  const [searchResults, setSearchResults] = useState<PriceBreakdown[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [pendingConfirmation, setPendingConfirmation] = useState(false);
  const [address, setAddress] = useState("");

  // ── Order ──────────────────────────────────────────────────────────────────
  const [orderPlaced, setOrderPlaced] = useState(false);
  const [orderId, setOrderId] = useState<number | null>(null);
  const [orderTotal, setOrderTotal] = useState(0);
  const [orderPlatform, setOrderPlatform] = useState("");

  // ── UI ─────────────────────────────────────────────────────────────────────
  const [micState, setMicState] = useState<MicState>("idle");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [downPlatforms, setDownPlatforms] = useState<string[]>([]);
  // Show text fallback after 2 recognition failures
  const [showTextFallback, setShowTextFallback] = useState(true);

  // Refs for voice flow control
  const sessionIdRef = useRef<string | null>(null);
  const loadingRef = useRef(false);

  // ── Speech hooks ───────────────────────────────────────────────────────────
  const speech = useSpeechRecognition(language, {
    onResult: (text) => handleVoiceResult(text),
    onSilence: () => handleSilence(),
    onTooManyFailures: () => {
      setShowTextFallback(true);
      speakAndThen(
        "I'm having trouble hearing you. You can type your order below.",
        () => {}
      );
    },
    onError: (err) => {
      console.warn("Speech recognition error:", err);
      setMicState("idle");
    },
  });

  const synth = useSpeechSynthesis(language);

  // Keep refs in sync for use inside callbacks
  useEffect(() => { sessionIdRef.current = sessionId; }, [sessionId]);
  useEffect(() => { loadingRef.current = loading; }, [loading]);

  // ── Helpers ────────────────────────────────────────────────────────────────
  function addAssistantMessage(text: string) {
    setMessages((m) => [...m, { role: "assistant", content: text }]);
  }

  function addUserMessage(text: string) {
    setMessages((m) => [...m, { role: "user", content: text }]);
  }

  /**
   * Speak text, then call onEnd. Tracks micState through the speaking phase.
   * If the user starts speaking while the assistant is talking, cancel() is
   * called by the mic button's onPress handler (interrupt).
   */
  function speakAndThen(text: string, onEnd: () => void) {
    setMicState("speaking");
    synth.speak(text, () => {
      setMicState("idle");
      onEnd();
    });
  }

  function applyResponse(r: ChatResponse, autoListen = false) {
    if (r.response_text) addAssistantMessage(r.response_text);
    setSearchResults(r.search_results ?? []);
    setCart(r.cart ?? []);
    setPendingConfirmation(r.pending_confirmation ?? false);

    const snap = r.state_snapshot as Record<string, unknown>;
    if (typeof snap?.current_address === "string") setAddress(snap.current_address);

    if (r.order_placed && r.order_id != null) {
      setOrderPlaced(true);
      setOrderId(r.order_id);
      const total = (r.cart ?? []).reduce((s, i) => s + i.grand_total_rupees, 0);
      setOrderTotal(total);
      setOrderPlatform((r.cart?.[0]?.platform as string) ?? "");
      setCart([]);
    }

    // After the response text is spoken, optionally restart listening
    if (synth.isSupported && r.response_text && !r.order_placed) {
      speakAndThen(r.response_text, () => {
        if (autoListen && speech.isSupported) {
          setTimeout(() => speech.start(), LISTEN_DELAY_MS);
        }
      });
    } else {
      setMicState("idle");
    }
  }

  // ── Core send ──────────────────────────────────────────────────────────────
  const sendMessage = useCallback(
    async (text: string, simulatePlatformDown?: string, autoListen = false) => {
      const sid = sessionIdRef.current;
      if (!sid || !text.trim() || loadingRef.current) return;

      addUserMessage(text);
      setLoading(true);
      setMicState("thinking");
      setError(null);

      try {
        const r = await api.chat(sid, text, simulatePlatformDown);
        applyResponse(r, autoListen);
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : "Unknown error";
        setError(msg);
        addAssistantMessage("Sorry, something went wrong. Please try again.");
        setMicState("idle");
      } finally {
        setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  // ── Voice result handler ───────────────────────────────────────────────────
  function handleVoiceResult(text: string) {
    speech.stop();
    sendMessage(text, undefined, true);  // autoListen = true: resume after reply
  }

  // ── Silence handler ────────────────────────────────────────────────────────
  const silenceCountRef = useRef(0);

  function handleSilence() {
    silenceCountRef.current += 1;
    if (silenceCountRef.current === 1) {
      // First silence: repeat the last assistant message once
      const lastAssistant = [...messages].reverse().find((m) => m.role === "assistant");
      const repeatText = lastAssistant?.content ?? "Are you still there?";
      speakAndThen(repeatText, () => {
        // After repeat, pause and keep cart — don't restart automatically
        setMicState("idle");
      });
    } else {
      // Second silence: pause and keep cart per spec
      setMicState("idle");
      silenceCountRef.current = 0;
    }
  }

  // ── Mic button handlers ────────────────────────────────────────────────────
  function handleMicPress() {
    if (synth.isSpeaking) {
      // User interrupted — stop speaking immediately and start listening
      synth.cancel();
      setMicState("listening");
      speech.reset();
      speech.start();
      return;
    }
    if (micState === "listening") {
      // Second press stops recognition and commits
      speech.stop();
      return;
    }
    // Start fresh
    silenceCountRef.current = 0;
    speech.reset();
    speech.start();
    setMicState("listening");
    setShowTextFallback(false);
  }

  // Sync micState with actual recognition state
  useEffect(() => {
    if (speech.isListening) {
      setMicState("listening");
    } else if (micState === "listening") {
      setMicState("idle");
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [speech.isListening]);

  // ── Init session ───────────────────────────────────────────────────────────
  const initGreeting = "Namaste! 👋 I'm MealMate AI. Tell me what you'd like to eat and I'll compare prices across Swiggy (demo) and Zomato (demo). What are you hungry for?";

  useEffect(() => {
    if (sessionStarted.current) return;
    sessionStarted.current = true;

    api.createSession(language)
      .then((s) => {
        setSessionId(s.session_id);
        sessionIdRef.current = s.session_id;
        addAssistantMessage(initGreeting);
        // Speak the greeting, then start listening
        if (synth.isSupported) {
          speakAndThen(initGreeting, () => {
            if (speech.isSupported) {
              setTimeout(() => speech.start(), LISTEN_DELAY_MS);
            }
          });
        }
      })
      .catch((e) => setError(`Failed to start session: ${e.message}`));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── UI action handlers ─────────────────────────────────────────────────────
  function handleSelectResult(index: number) {
    const ordinals = ["first one", "second one", "third one"];
    sendMessage(ordinals[index] ?? "first one", undefined, true);
  }

  function handleConfirm() {
    sendMessage("confirm order", undefined, true);
  }

  function handleYes() {
    sendMessage("yes", undefined, false);
  }

  function handleCancel() {
    sendMessage("cancel", undefined, true);
    setPendingConfirmation(false);
  }

  function handleClearCart() {
    sendMessage("cancel", undefined, true);
  }

  function handleReset() {
    synth.cancel();
    speech.stop();
    setOrderPlaced(false);
    setOrderId(null);
    setCart([]);
    setSearchResults([]);
    setPendingConfirmation(false);
    setAddress("");
    setDownPlatforms([]);
    setMessages([]);
    setMicState("idle");
    setError(null);
    silenceCountRef.current = 0;
    sessionStarted.current = false;
    setSessionId(null);
    sessionIdRef.current = null;

    api.createSession(language)
      .then((s) => {
        const greeting = "Welcome back! What would you like to order?";
        setSessionId(s.session_id);
        sessionIdRef.current = s.session_id;
        addAssistantMessage(greeting);
        if (synth.isSupported) {
          speakAndThen(greeting, () => {
            if (speech.isSupported) setTimeout(() => speech.start(), LISTEN_DELAY_MS);
          });
        }
      })
      .catch((e) => setError(`Failed to start session: ${e.message}`));
  }

  // ── Demo controls ──────────────────────────────────────────────────────────
  function handleSimulateNoise() {
    sendMessage("asdfjkl random noise here", undefined, true);
  }

  function handleSimulateLowConfidence() {
    sendMessage("um er uh maybe something", undefined, true);
  }

  function handleSimulatePlatformDown(platform: "swiggy" | "zomato") {
    setDownPlatforms((p) => [...new Set([...p, platform])]);
    const sid = sessionIdRef.current;
    if (sid) {
      api.chat(sid, "_noop_", platform)
        .then((r) => applyResponse(r, false))
        .catch(() => {});
    }
  }

  function handleRestorePlatforms() {
    setDownPlatforms([]);
    sendMessage("restore platforms", undefined, true);
  }

  // ── Language change ────────────────────────────────────────────────────────
  function handleLanguageChange(lang: Language) {
    setLanguage(lang);
    speech.setLanguage(lang);
    // Note: browser resets to new locale only after next start() call.
    // This is documented in the hook.
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  const busy = loading || micState === "thinking";
  const voiceActive = micState === "listening" || micState === "speaking";

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-slate-100 flex flex-col">

      {/* ── Header ── */}
      <header className="sticky top-0 z-10 bg-white border-b border-slate-200 shadow-sm">
        <div className="max-w-lg mx-auto px-4 py-3 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-indigo-700 leading-none">MealMate AI</h1>
            <p className="text-[10px] text-slate-400 font-medium tracking-wide mt-0.5">
              DEMO · no real orders
            </p>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value as Language)}
              className="text-xs bg-slate-100 border border-slate-200 rounded-lg px-2 py-1.5
                text-slate-600 focus:outline-none focus:ring-1 focus:ring-indigo-400"
            >
              {(Object.entries(LANGUAGE_LABELS) as [Language, string][]).map(([code, label]) => (
                <option key={code} value={code}>{label}</option>
              ))}
            </select>

            {address && (
              <div className="hidden sm:flex items-center gap-1 text-xs text-slate-500 max-w-[160px]">
                <span>📍</span>
                <span className="truncate">{address}</span>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* ── Main scroll area ── */}
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-lg mx-auto px-4 py-4 flex flex-col gap-4">

          {orderPlaced && orderId ? (
            <OrderSuccess
              orderId={orderId}
              total={orderTotal}
              platform={orderPlatform}
              address={address}
              onReset={handleReset}
            />
          ) : (
            <>
              {/* Conversation transcript */}
              <div className="min-h-[200px]">
                <Transcript
                  messages={messages}
                  liveTranscript={speech.interimTranscript}
                  isListening={speech.isListening}
                />
              </div>

              {/* Voice capability notice */}
              {!speech.isSupported && (
                <div className="bg-amber-50 border border-amber-200 rounded-xl px-4 py-2 text-xs text-amber-700">
                  Voice input is not supported in this browser. Use the text box below.
                  Chrome or Edge on desktop/Android works best.
                </div>
              )}

              {/* Error banner */}
              {error && (
                <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}

              {/* Search results (hide during confirmation) */}
              {searchResults.length > 0 && !pendingConfirmation && !cart.length && (
                <ResultCards
                  results={searchResults}
                  onSelect={handleSelectResult}
                  disabled={busy}
                />
              )}

              {/* Cart */}
              {cart.length > 0 && !pendingConfirmation && (
                <Cart
                  items={cart}
                  onConfirm={handleConfirm}
                  onClear={handleClearCart}
                  disabled={busy}
                />
              )}

              {/* Confirmation view */}
              {pendingConfirmation && cart.length > 0 && (
                <ConfirmView
                  items={cart}
                  address={address}
                  onYes={handleYes}
                  onCancel={handleCancel}
                  disabled={busy}
                />
              )}
            </>
          )}
        </div>
      </main>

      {/* ── Bottom bar ── */}
      {!orderPlaced && (
        <div className="sticky bottom-0 bg-white border-t border-slate-200 shadow-[0_-2px_8px_rgba(0,0,0,0.06)]">
          <div className="max-w-lg mx-auto px-4 py-4 flex flex-col gap-3">

            {/* Text input — always visible, prominent when voice fails */}
            {(showTextFallback || !speech.isSupported) && (
              <TextInput
                onSend={(t) => sendMessage(t, undefined, speech.isSupported)}
                disabled={busy}
                placeholder={
                  pendingConfirmation
                    ? 'Type "yes" to confirm or "cancel" to stop…'
                    : "Type your order…"
                }
              />
            )}

            {/* Mic + demo controls */}
            <div className="flex items-end justify-between gap-4">
              <div className="flex-1">
                <DemoControls
                  onSimulateNoise={handleSimulateNoise}
                  onSimulateLowConfidence={handleSimulateLowConfidence}
                  onSimulatePlatformDown={handleSimulatePlatformDown}
                  onRestorePlatforms={handleRestorePlatforms}
                  downPlatforms={downPlatforms}
                  disabled={busy}
                />
              </div>
              <MicButton
                state={micState}
                onPress={handleMicPress}
                disabled={busy && !voiceActive}
              />
            </div>

            {/* Text fallback toggle when voice is supported */}
            {speech.isSupported && !showTextFallback && (
              <button
                onClick={() => setShowTextFallback(true)}
                className="text-xs text-slate-400 hover:text-slate-600 self-center"
              >
                Switch to typing
              </button>
            )}

          </div>
        </div>
      )}
    </div>
  );
}
