import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  MapPin,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { createSession, getHealth, sendChatTurn, speakWithSarvam } from '../api';
import type {
  AppLanguage,
  CartItem,
  ChatMessage,
  SearchResultItem,
} from '../types';

// Explicit single-active voice state machine:
//   idle -> listening -> thinking -> speaking -> idle
type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking';

const SUGGESTION_CHIPS = [
  'मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under 200',
  'I want masala dosa',
];

const ADDRESS_CHIPS = ['Hostel', 'Home', 'Office'] as const;

const LANGUAGES: { code: AppLanguage; label: string }[] = [
  { code: 'en-IN', label: 'English' },
  { code: 'hi-IN', label: 'हिन्दी' },
  { code: 'mr-IN', label: 'मराठी' },
];

const WELCOME_BY_LANG: Record<AppLanguage, string> = {
  'en-IN':
    'Tell me what you are hungry for, your budget, and your delivery area (e.g. Hostel, Home, or Office).',
  'hi-IN':
    'बताइए आप क्या खाना चाहेंगे, आपका बजट क्या है, और डिलीवरी का पता (जैसे हॉस्टल, घर या ऑफिस)।',
  'mr-IN':
    'तुम्हाला काय खायचे आहे, तुमचे बजेट आणि डिलिव्हरीचा पत्ता (उदा. होस्टेल, घर किंवा ऑफिस) सांगा.',
};

const PLACEHOLDER_BY_LANG: Record<AppLanguage, string> = {
  'en-IN': 'Type your food request...',
  'hi-IN': 'अपना ऑर्डर लिखें...',
  'mr-IN': 'तुमची ऑर्डर टाइप करा...',
};

const getSpeechRecognitionCtor = () =>
  window.SpeechRecognition ?? window.webkitSpeechRecognition;

/**
 * Pick the best available SpeechSynthesisVoice for the selected language.
 * For Marathi (mr-IN), falls back to hi-IN if no mr voice is installed.
 */
export function pickSpeechVoice(
  voices: SpeechSynthesisVoice[],
  language: AppLanguage
): SpeechSynthesisVoice | null {
  if (!voices.length) return null;
  const norm = (lang: string) => lang.toLowerCase().replace('_', '-');
  const target = norm(language);
  const prefix = target.split('-')[0];

  const exact = voices.find((v) => norm(v.lang) === target);
  if (exact) return exact;

  const sameLang = voices.find((v) => norm(v.lang).startsWith(prefix));
  if (sameLang) return sameLang;

  // Marathi falls back to Hindi voice when no mr-IN voice exists on the device
  if (language === 'mr-IN') {
    const hiExact = voices.find((v) => norm(v.lang) === 'hi-in');
    if (hiExact) return hiExact;
    const hiPrefix = voices.find((v) => norm(v.lang).startsWith('hi'));
    if (hiPrefix) return hiPrefix;
  }

  return null;
}

export default function AssistantPage() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const chatAbortRef = useRef<AbortController | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);
  const ttsSessionRef = useRef<number>(0);
  const lastSpokenTextRef = useRef<string>('');
  const ttsStartedAtRef = useRef<number>(0);
  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);

  const [language, setLanguage] = useState<AppLanguage>('en-IN');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>('none');
  const [backendOnline, setBackendOnline] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [inputValue, setInputValue] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const voiceStateRef = useRef<VoiceState>('idle');
  const [muted, setMuted] = useState(false);
  const mutedRef = useRef(false);
  const [downPlatform, setDownPlatform] = useState<'swiggy' | null>(null);

  const [userCoords, setUserCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [locationStatus, setLocationStatus] = useState<'unsent' | 'pending' | 'granted' | 'denied'>('unsent');

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [pendingConfirm, setPendingConfirm] = useState(false);
  const [orderId, setOrderId] = useState<number | null>(null);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(0);

  const updateVoiceState = useCallback((next: VoiceState) => {
    voiceStateRef.current = next;
    setVoiceState(next);
  }, []);

  useEffect(() => {
    mutedRef.current = muted;
  }, [muted]);

  // Cache speech synthesis voices when ready (Chrome populates asynchronously)
  useEffect(() => {
    if (!('speechSynthesis' in window)) return;
    const loadVoices = () => {
      voicesRef.current = window.speechSynthesis.getVoices();
    };
    loadVoices();
    window.speechSynthesis.addEventListener('voiceschanged', loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener('voiceschanged', loadVoices);
    };
  }, []);

  const stopTTS = useCallback(() => {
    ttsSessionRef.current += 1;
    ttsAbortRef.current?.abort();
    ttsAbortRef.current = null;
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  }, []);

  const stopRecognition = useCallback(() => {
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    const r = recognitionRef.current;
    if (r) {
      r.onresult = null;
      r.onerror = null;
      r.onend = null;
      try {
        r.abort();
      } catch {
        // Ignore if already stopped
      }
      recognitionRef.current = null;
    }
    setInterimTranscript('');
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      chatAbortRef.current?.abort();
      stopTTS();
      stopRecognition();
    };
  }, [stopTTS, stopRecognition]);

  // Initialize health check + session on mount or language change
  useEffect(() => {
    let cancelled = false;
    stopTTS();
    stopRecognition();
    chatAbortRef.current?.abort();
    updateVoiceState('idle');

    async function init() {
      setErrorMsg(null);
      try {
        const health = await getHealth();
        if (!cancelled) {
          setBackendOnline(health.status === 'ok');
          setLlmProvider(health.llm_provider);
        }
      } catch {
        if (!cancelled) {
          setBackendOnline(false);
          setLlmProvider('offline');
        }
      }
      try {
        const session = await createSession(language);
        if (!cancelled) {
          setSessionId(session.session_id);
          setMessages([{ role: 'assistant', text: WELCOME_BY_LANG[language] }]);
          setResults([]);
          setCart([]);
          setPendingConfirm(false);
          setOrderId(null);
        }
      } catch (err) {
        if (!cancelled) {
          setErrorMsg(
            err instanceof Error
              ? `Could not connect to backend: ${err.message}`
              : 'Could not connect to backend.'
          );
        }
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [language, stopTTS, stopRecognition, updateVoiceState]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, interimTranscript, voiceState]);

  // ── Text-to-speech ────────────────────────────────────────────────────────
  const speakReply = useCallback(
    async (text: string) => {
      if (mutedRef.current || !text.trim()) {
        updateVoiceState('idle');
        return;
      }

      stopTTS();
      const mySession = ttsSessionRef.current;
      const ttsCtrl = new AbortController();
      ttsAbortRef.current = ttsCtrl;

      updateVoiceState('speaking');
      lastSpokenTextRef.current = text;
      ttsStartedAtRef.current = Date.now();

      const finish = () => {
        // Guard against stale callbacks firing after a barge-in transition
        if (ttsSessionRef.current === mySession && voiceStateRef.current === 'speaking') {
          updateVoiceState('idle');
        }
      };

      const blob = await speakWithSarvam(text, language, ttsCtrl.signal);
      if (ttsCtrl.signal.aborted || ttsSessionRef.current !== mySession) return;

      if (blob) {
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audioRef.current = audio;
        audio.onended = () => {
          URL.revokeObjectURL(url);
          finish();
        };
        audio.onerror = () => {
          URL.revokeObjectURL(url);
          finish();
        };
        audio.play().catch(finish);
        return;
      }

      if ('speechSynthesis' in window) {
        const voices =
          voicesRef.current.length > 0
            ? voicesRef.current
            : window.speechSynthesis.getVoices();
        const chosen = pickSpeechVoice(voices, language);
        const utt = new SpeechSynthesisUtterance(text);
        if (chosen) {
          utt.voice = chosen;
          utt.lang = chosen.lang;
        } else {
          utt.lang = language;
        }
        utt.onend = finish;
        utt.onerror = finish;
        window.speechSynthesis.speak(utt);
      } else {
        finish();
      }
    },
    [language, stopTTS, updateVoiceState]
  );

  // ── Submit utterance / typed message to backend ───────────────────────────
  const submitMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) return;

      // Cancel any in-flight request so the newest utterance always wins
      chatAbortRef.current?.abort();
      const ctrl = new AbortController();
      chatAbortRef.current = ctrl;

      stopTTS();
      setErrorMsg(null);
      setInputValue('');
      setInterimTranscript('');
      updateVoiceState('thinking');
      setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);

      try {
        let sid = sessionId;
        if (!sid) {
          const s = await createSession(language);
          if (ctrl.signal.aborted) return;
          sid = s.session_id;
          setSessionId(sid);
        }

        const res = await sendChatTurn(
          sid,
          trimmed,
          downPlatform,
          userCoords,
          ctrl.signal,
          language
        );
        if (ctrl.signal.aborted) return;

        setMessages((prev) => [...prev, { role: 'assistant', text: res.response_text }]);
        setResults(res.search_results ?? []);
        setCart(res.cart ?? []);
        setPendingConfirm(Boolean(res.pending_confirmation));
        if (res.order_placed && res.order_id) {
          setOrderId(res.order_id);
        }

        void speakReply(res.response_text);
      } catch (err) {
        if ((err as Error)?.name === 'AbortError') return;
        updateVoiceState('idle');
        setErrorMsg(err instanceof Error ? err.message : 'Request failed');
      }
    },
    [sessionId, language, downPlatform, userCoords, speakReply, stopTTS, updateVoiceState]
  );

  // ── Start speech recognition (can start even while TTS is playing) ────────
  const startListening = useCallback(() => {
    const SR = getSpeechRecognitionCtor();
    if (!SR) {
      setErrorMsg(
        'Voice recognition is unsupported in this browser. Please type your request below.'
      );
      updateVoiceState('idle');
      return;
    }

    stopRecognition();

    const r = new SR();
    r.lang = language;
    r.interimResults = true;
    r.continuous = false;
    recognitionRef.current = r;

    let handled = false;
    setErrorMsg(null);
    setInterimTranscript('');
    updateVoiceState('listening');

    const commitTranscript = (raw: string) => {
      if (handled) return;
      const cleaned = raw.trim();
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }
      if (cleaned.length < 2) {
        setInterimTranscript('');
        return;
      }
      handled = true;
      r.onresult = null;
      r.onerror = null;
      r.onend = null;
      try {
        r.stop();
      } catch {
        // Ignore if already stopping
      }
      recognitionRef.current = null;
      setInterimTranscript('');
      setInputValue('');
      void submitMessage(cleaned);
    };

    r.onresult = (e: SpeechRecognitionEvent) => {
      if (handled) return;

      const interim = Array.from(e.results)
        .map((res) => res[0].transcript)
        .join('');
      const normInterim = interim.trim().toLowerCase();
      const normSpoken = lastSpokenTextRef.current.trim().toLowerCase();

      // Echo guard: ignore recognition results arriving within 300 ms of TTS starting
      // or matching the text being spoken.
      // Headphones give the best barge-in result because speaker output can re-enter the mic.
      const sinceTtsStart = Date.now() - ttsStartedAtRef.current;
      const matchesSpoken =
        Boolean(normSpoken) &&
        (normInterim === normSpoken ||
          (normInterim.length >= 12 && normSpoken.includes(normInterim)));
      if (sinceTtsStart < 300 || matchesSpoken) {
        return;
      }

      // If TTS happened to still be playing and user spoke real words, cut off TTS immediately
      if (voiceStateRef.current === 'speaking') {
        stopTTS();
        updateVoiceState('listening');
      }

      setInterimTranscript(interim);

      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
      }

      const lastResult = e.results[e.results.length - 1];
      if (lastResult.isFinal) {
        commitTranscript(interim);
        return;
      }

      // Auto-send after ~1.2 s of silence
      silenceTimerRef.current = setTimeout(() => {
        if (interim.trim().length >= 2) {
          commitTranscript(interim);
        } else {
          setInterimTranscript('');
          stopRecognition();
          updateVoiceState('idle');
        }
      }, 1200);
    };

    r.onerror = (e: SpeechRecognitionErrorEvent) => {
      if (handled) return;
      handled = true;
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }
      recognitionRef.current = null;
      setInterimTranscript('');
      updateVoiceState('idle');

      if (e.error === 'aborted') return;

      const friendlyErrors: Record<string, string> = {
        'not-allowed':
          'Microphone permission was denied. Please allow mic access or type below.',
        'no-speech': 'No speech was detected. Tap the mic and try speaking again.',
        network:
          'Voice recognition could not reach the speech service. Check your network or type below.',
        'audio-capture':
          'No microphone was detected on this device. Please connect a mic or type below.',
        'service-not-allowed':
          'Voice recognition is blocked by browser settings. Please type your request.',
      };
      setErrorMsg(
        friendlyErrors[e.error] ??
          `Voice recognition error (${e.error}). Please type your request below.`
      );
    };

    r.onend = () => {
      if (recognitionRef.current === r) {
        recognitionRef.current = null;
        setInterimTranscript('');
        if (!handled && voiceStateRef.current === 'listening') {
          updateVoiceState('idle');
        }
      }
    };

    try {
      r.start();
    } catch {
      recognitionRef.current = null;
      updateVoiceState('idle');
      setErrorMsg('Could not start voice recognition. Please type your request below.');
    }
  }, [language, stopRecognition, stopTTS, submitMessage, updateVoiceState]);

  // ── Mic button & Stop control handlers ────────────────────────────────────
  const handleMicPress = useCallback(() => {
    const current = voiceStateRef.current;
    if (current === 'listening') {
      stopRecognition();
      updateVoiceState('idle');
      return;
    }
    if (current === 'speaking' || current === 'thinking') {
      // Barge-in: immediately discard TTS / abort in-flight chat and listen
      chatAbortRef.current?.abort();
      stopTTS();
      startListening();
      return;
    }
    startListening();
  }, [startListening, stopRecognition, stopTTS, updateVoiceState]);

  const handleStopControl = useCallback(() => {
    chatAbortRef.current?.abort();
    stopTTS();
    stopRecognition();
    updateVoiceState('idle');
  }, [stopRecognition, stopTTS, updateVoiceState]);

  const handleToggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      mutedRef.current = next;
      if (next && voiceStateRef.current === 'speaking') {
        stopTTS();
        updateVoiceState('idle');
      }
      return next;
    });
  }, [stopTTS, updateVoiceState]);

  // ── Browser Geolocation (8 s timeout, triggered only on button tap) ───────
  const requestLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setLocationStatus('denied');
      setErrorMsg(
        'Location is unavailable in this browser. Pick Hostel, Home, or Office below.'
      );
      return;
    }
    setErrorMsg(null);
    setLocationStatus('pending');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setUserCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setLocationStatus('granted');
      },
      () => {
        setLocationStatus('denied');
        setErrorMsg(
          'Location permission denied or timed out. Pick Hostel, Home, or Office below.'
        );
      },
      { timeout: 8000 }
    );
  }, []);

  async function handleToggleDownPlatform(platform: 'swiggy') {
    const next = downPlatform === platform ? null : platform;
    setDownPlatform(next);
    if (next && sessionId) {
      try {
        const res = await sendChatTurn(sessionId, '_noop_', next, userCoords);
        setResults(res.search_results ?? []);
      } catch {
        // Ignore if session not ready
      }
    }
  }

  async function handleResetSession() {
    setErrorMsg(null);
    handleStopControl();
    try {
      const s = await createSession(language);
      setSessionId(s.session_id);
      setMessages([{ role: 'assistant', text: WELCOME_BY_LANG[language] }]);
      setResults([]);
      setCart([]);
      setPendingConfirm(false);
      setOrderId(null);
      setDownPlatform(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to reset session');
    }
  }

  const micLabel = {
    idle: 'Start voice input',
    listening: 'Stop listening',
    thinking: 'Interrupt and speak',
    speaking: 'Interrupt and speak',
  }[voiceState];

  const micIcon =
    voiceState === 'listening' ? (
      <MicOff size={20} />
    ) : voiceState === 'speaking' || voiceState === 'thinking' ? (
      <Mic size={20} />
    ) : (
      <Mic size={20} />
    );

  const micClass =
    voiceState === 'listening'
      ? 'bg-cream text-terracotta'
      : voiceState === 'speaking' || voiceState === 'thinking'
      ? 'bg-butter text-charcoal'
      : 'bg-cream/15 text-cream border border-cream/35 hover:bg-cream/25';

  return (
    <div className="min-h-screen bg-terracotta text-cream flex flex-col">
      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <header className="border-b border-cream/15">
        <div className="page-content flex flex-wrap items-center justify-between gap-4 py-4">
          <div className="flex items-center gap-4">
            <a
              href="/"
              onClick={(e) => {
                e.preventDefault();
                navigate('/');
              }}
              className="flex items-baseline gap-0 text-cream"
            >
              <span className="font-serif text-2xl font-bold leading-none">Meal</span>
              <span className="font-serif text-2xl font-normal italic leading-none">mate</span>
            </a>
            <span className="text-[10px] font-sans uppercase tracking-widest px-3 py-1 rounded-full bg-cream/15 text-cream/90">
              {backendOnline
                ? llmProvider === 'none'
                  ? 'Key not set · offline mode'
                  : `AI mode: ${llmProvider}`
                : 'Backend disconnected'}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* Language switcher */}
            <div className="flex items-center bg-cream/10 rounded-full p-1">
              {LANGUAGES.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => setLanguage(l.code)}
                  className={`px-3 py-1 rounded-full text-xs font-sans transition-colors ${
                    language === l.code
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'text-cream/80 hover:text-cream'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={handleToggleMute}
              aria-label={muted ? 'Unmute assistant voice' : 'Mute assistant voice'}
              className="w-9 h-9 rounded-full bg-cream/10 hover:bg-cream/20 flex items-center justify-center transition-colors"
            >
              {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>

            <button
              type="button"
              onClick={handleResetSession}
              aria-label="Start new session"
              className="w-9 h-9 rounded-full bg-cream/10 hover:bg-cream/20 flex items-center justify-center transition-colors"
            >
              <RotateCcw size={16} />
            </button>

            <button
              type="button"
              onClick={() => navigate('/')}
              className="flex items-center gap-1.5 text-xs font-sans uppercase tracking-widest text-cream/80 hover:text-cream transition-colors ml-2"
            >
              <ArrowLeft size={14} />
              BACK TO MEALMATE
            </button>
          </div>
        </div>
      </header>

      {/* ── Main two-column workspace ──────────────────────────────────────── */}
      <main className="flex-1 page-content py-8 grid lg:grid-cols-2 gap-10 items-start">
        {/* Left: Conversation + Input */}
        <section className="flex flex-col gap-5">
          <div>
            <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/65 mb-2">
              YOUR FOOD ASSISTANT
            </p>
            <h1 className="font-serif text-3xl sm:text-4xl font-bold uppercase leading-tight">
              TELL US WHAT YOU&apos;RE HUNGRY FOR.
            </h1>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="bg-chocolate/80 border border-butter/50 text-cream rounded-xl px-4 py-3 text-xs font-sans"
            >
              {errorMsg}
            </div>
          )}

          {/* Voice state bar + visible Stop control */}
          {voiceState !== 'idle' && (
            <div
              role="status"
              className="flex items-center justify-between gap-3 bg-butter/20 border border-butter/40 rounded-xl px-4 py-2.5 text-xs font-sans text-cream"
            >
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-butter animate-pulse" />
                <span>
                  {voiceState === 'speaking'
                    ? 'Speaking... (tap mic or speak to interrupt)'
                    : voiceState === 'thinking'
                    ? 'Thinking...'
                    : 'Listening...'}
                </span>
              </div>
              <button
                type="button"
                onClick={handleStopControl}
                aria-label="Stop"
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cream text-terracotta font-semibold uppercase tracking-wider text-[10px] hover:bg-butter transition-colors"
              >
                <Square size={10} fill="currentColor" />
                Stop
              </button>
            </div>
          )}

          {/* Conversation log */}
          <div
            aria-live="polite"
            className="bg-chocolate/35 border border-cream/15 rounded-2xl p-4 h-72 overflow-y-auto flex flex-col gap-3"
          >
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm font-sans whitespace-pre-line ${
                  m.role === 'user'
                    ? 'self-end bg-cream text-charcoal font-medium'
                    : 'self-start bg-cream/15 text-cream'
                }`}
              >
                {m.text}
              </div>
            ))}
            {interimTranscript && (
              <div className="self-end bg-cream/65 text-charcoal/80 rounded-2xl px-4 py-2 text-sm font-sans italic max-w-[85%]">
                {interimTranscript}▌
              </div>
            )}
            {voiceState === 'thinking' && (
              <div
                aria-label="Assistant is typing"
                className="self-start bg-cream/15 text-cream/80 rounded-2xl px-4 py-2.5 text-xs font-sans flex items-center gap-1.5"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-cream/70 animate-bounce" />
                <span className="w-1.5 h-1.5 rounded-full bg-cream/70 animate-bounce [animation-delay:120ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-cream/70 animate-bounce [animation-delay:240ms]" />
                <span className="ml-1 italic">Thinking...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input form */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitMessage(inputValue);
            }}
            className="flex flex-col gap-2"
          >
            <div className="flex items-center gap-3">
              <div className="relative flex-shrink-0">
                {voiceState === 'listening' && (
                  <span
                    className="absolute inset-0 rounded-full bg-cream/35 animate-pulse-ring"
                    aria-hidden="true"
                  />
                )}
                <button
                  type="button"
                  onClick={handleMicPress}
                  aria-label={micLabel}
                  aria-pressed={voiceState === 'listening'}
                  className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-colors ${micClass}`}
                >
                  {micIcon}
                </button>
              </div>

              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder={PLACEHOLDER_BY_LANG[language]}
                aria-label="Food request"
                className="flex-1 bg-cream/10 border border-cream/30 text-cream placeholder-cream/45 rounded-full px-5 py-3 text-sm font-sans focus:outline-none focus:ring-2 focus:ring-butter"
              />

              <button
                type="submit"
                disabled={voiceState === 'thinking' || !inputValue.trim()}
                className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-5 py-3.5 rounded-full hover:bg-butter disabled:opacity-45 transition-colors flex items-center gap-2 flex-shrink-0"
              >
                <span>SEND</span>
                <Send size={14} />
              </button>
            </div>

            <div className="text-xs font-sans text-cream/75 italic min-h-4 pl-2">
              {voiceState === 'listening'
                ? interimTranscript
                  ? `Hearing: "${interimTranscript}"`
                  : 'Listening... speak naturally (auto-sends after pause)'
                : voiceState === 'speaking'
                ? 'Speaking... tap mic to interrupt'
                : ''}
            </div>
          </form>

          {/* Suggestion chips */}
          <div className="flex flex-wrap gap-2" role="list" aria-label="Suggestion chips">
            {SUGGESTION_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                role="listitem"
                onClick={() => {
                  setInputValue(chip);
                  inputRef.current?.focus();
                }}
                className="px-3.5 py-2 rounded-full border border-cream/30 bg-cream/10 text-xs font-sans text-cream/90 hover:bg-cream/20 transition-colors text-left"
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Location + quick address chips (no geolocation prompt on page load) */}
          <div className="flex flex-wrap items-center gap-2 text-[11px] font-sans text-cream/80">
            {locationStatus !== 'granted' ? (
              <button
                type="button"
                onClick={requestLocation}
                disabled={locationStatus === 'pending'}
                className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-full border transition-colors ${
                  locationStatus === 'denied'
                    ? 'border-butter/40 text-butter hover:bg-cream/10'
                    : 'border-cream/40 text-cream/90 hover:bg-cream/10'
                }`}
              >
                <MapPin size={12} />
                {locationStatus === 'pending'
                  ? 'Locating...'
                  : locationStatus === 'denied'
                  ? 'Retry location'
                  : 'Use my location'}
              </button>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cream/15 text-cream/90">
                <MapPin size={11} />
                Location active (Pune area)
              </span>
            )}

            <span className="text-cream/55">or area:</span>
            {ADDRESS_CHIPS.map((area) => (
              <button
                key={area}
                type="button"
                onClick={() => void submitMessage(`deliver to ${area}`)}
                className="px-3 py-1 rounded-full border border-cream/30 bg-cream/10 hover:bg-cream/20 transition-colors text-cream"
              >
                {area}
              </button>
            ))}
          </div>

          {/* Demo platform outage toggle */}
          <div className="flex items-center gap-2 text-[11px] font-sans text-cream/70 pt-1">
            <span className="uppercase tracking-wider">Demo outage:</span>
            <button
              type="button"
              onClick={() => handleToggleDownPlatform('swiggy')}
              className={`px-3 py-1 rounded-full border uppercase tracking-wider transition-colors ${
                downPlatform === 'swiggy'
                  ? 'bg-butter text-charcoal border-butter font-semibold'
                  : 'border-cream/30 text-cream/80 hover:bg-cream/10'
              }`}
            >
              Swiggy {downPlatform === 'swiggy' ? 'down' : 'up'}
            </button>
          </div>
        </section>

        {/* Right: Ranked options, Cart, Demo Order Confirmation */}
        <section className="flex flex-col gap-5" aria-live="polite">
          {orderId !== null && (
            <div className="bg-cream text-charcoal rounded-2xl p-6 shadow-xl border-2 border-lettuce">
              <p className="text-xs font-sans font-semibold uppercase tracking-widest text-lettuce mb-1">
                DEMO ORDER PLACED
              </p>
              <h2 className="font-serif text-3xl font-bold mb-2">Order #{orderId}</h2>
              <p className="text-sm font-sans text-charcoal/75">
                No real order or payment takes place. Simulated confirmation only.
              </p>
            </div>
          )}

          {/* Ranked search results */}
          {results.length > 0 ? (
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-sans uppercase tracking-[0.2em] text-cream/75">
                  SWIGGY OPTIONS (SIMULATED)
                </p>
                <span className="text-[10px] font-sans uppercase tracking-wider bg-cream/15 px-2.5 py-1 rounded-full">
                  {results.length} found
                </span>
              </div>

              {results.slice(0, 3).map((item, idx) => {
                const isExpanded = expandedIdx === idx;
                return (
                  <div
                    key={`${item.listing_id}-${idx}`}
                    className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-[10px] font-sans uppercase tracking-widest px-2 py-0.5 rounded-full bg-charcoal/10 text-charcoal font-semibold">
                            {item.platform}
                          </span>
                          {idx === 0 && (
                            <span className="text-[10px] font-sans uppercase tracking-widest px-2 py-0.5 rounded-full bg-lettuce text-cream font-semibold">
                              CHEAPEST
                            </span>
                          )}
                          <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/50">
                            SIMULATED
                          </span>
                        </div>
                        <h3 className="font-serif text-xl font-bold">{item.dish}</h3>
                        <p className="text-xs font-sans text-charcoal/70">
                          {item.restaurant} · {item.delivery_time_minutes} min · ★ {item.rating}
                          {typeof item.distance_km === 'number' && (
                            <span className="ml-2 text-terracotta font-medium">
                              · {item.distance_km.toFixed(1)} km away
                            </span>
                          )}
                        </p>
                      </div>

                      <div className="text-right flex-shrink-0">
                        <p className="font-serif text-2xl font-bold">₹{item.grand_total}</p>
                        <button
                          type="button"
                          onClick={() => setExpandedIdx(isExpanded ? null : idx)}
                          className="inline-flex items-center gap-1 text-[11px] font-sans text-terracotta hover:underline mt-1"
                        >
                          Breakdown
                          {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="mt-4 pt-3 border-t border-charcoal/10 grid grid-cols-2 gap-y-1 text-xs font-sans text-charcoal/75">
                        <span>Food ({item.quantity}×)</span>
                        <span className="text-right">₹{item.items_total}</span>
                        <span>Delivery</span>
                        <span className="text-right">₹{item.delivery_fee}</span>
                        <span>Platform fee</span>
                        <span className="text-right">₹{item.platform_fee}</span>
                        <span>Packaging</span>
                        <span className="text-right">₹{item.packaging_fee}</span>
                        <span>Tax (GST)</span>
                        <span className="text-right">₹{item.tax}</span>
                        <span>Discount</span>
                        <span className="text-right text-lettuce">-₹{item.coupon_discount}</span>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={() => void submitMessage(['first', 'second', 'third'][idx] ?? 'first')}
                      className="mt-4 w-full bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate transition-colors"
                    >
                      SELECT OPTION {idx + 1} →
                    </button>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-8 text-center">
              <p className="text-xs font-sans uppercase tracking-widest text-cream/60 mb-2">
                SIMULATED SWIGGY RESULTS
              </p>
              <p className="text-sm font-sans text-cream/80">
                Ask for a dish (and your delivery area like Hostel or Home) to see
                ranked Swiggy options with final prices here.
              </p>
            </div>
          )}

          {/* Cart + Confirm */}
          {cart.length > 0 && (
            <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg">
              <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta mb-3">
                YOUR CART
              </p>
              <div className="flex flex-col gap-2">
                {cart.map((c, i) => (
                  <div
                    key={`${c.listing_id}-${i}`}
                    className="flex items-center justify-between text-sm font-sans py-1.5 border-b border-charcoal/10 last:border-none"
                  >
                    <div>
                      <p className="font-semibold">
                        {c.quantity}× {c.dish_name}
                      </p>
                      <p className="text-xs text-charcoal/65">
                        {c.restaurant_name} · {c.platform}
                      </p>
                    </div>
                    <span className="font-serif font-bold text-base">
                      ₹{c.grand_total_rupees}
                    </span>
                  </div>
                ))}
              </div>

              {pendingConfirm && (
                <div className="mt-4 flex gap-3">
                  <button
                    type="button"
                    onClick={() => void submitMessage('yes, confirm')}
                    className="flex-1 bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:opacity-90 transition-opacity"
                  >
                    CONFIRM DEMO ORDER
                  </button>
                  <button
                    type="button"
                    onClick={() => void submitMessage('cancel')}
                    className="px-5 border border-charcoal/25 text-charcoal font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-charcoal/5 transition-colors"
                  >
                    CANCEL
                  </button>
                </div>
              )}
            </div>
          )}
        </section>
      </main>

      <footer className="px-6 py-4 text-center border-t border-cream/10">
        <p className="text-xs font-sans text-cream/55">
          All restaurants, dishes and prices are simulated. Not real Swiggy data.
        </p>
      </footer>
    </div>
  );
}
