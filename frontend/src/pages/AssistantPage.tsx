import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Volume2,
  VolumeX,
} from 'lucide-react';
import {
  addSwiggyMcpCartItem,
  createSession,
  flushSwiggyMcpCart,
  getHealth,
  getSwiggyMcpAddresses,
  getSwiggyMcpCart,
  getSwiggyMcpStatus,
  logoutSwiggyMcp,
  searchSwiggyMcpMenu,
  sendChatTurn,
  speakWithSarvam,
  startSwiggyMcpAuth,
} from '../api';
import type {
  AppLanguage,
  CartItem,
  ChatMessage,
  SearchResultItem,
  SwiggyMcpAddress,
  SwiggyMcpCartResponse,
  SwiggyMcpMenuItem,
} from '../types';

const SUGGESTION_CHIPS = [
  'मला ₹२०० रुपयांमध्ये व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under ₹200',
  'Dinner for two, vegetarian, under ₹400',
];

const LANGUAGES: { code: AppLanguage; label: string }[] = [
  { code: 'en-IN', label: 'English' },
  { code: 'hi-IN', label: 'हिन्दी' },
  { code: 'mr-IN', label: 'मराठी' },
];

export default function AssistantPage() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const [language, setLanguage] = useState<AppLanguage>('en-IN');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>('none');
  const [backendOnline, setBackendOnline] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [inputValue, setInputValue] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [muted, setMuted] = useState(false);
  const [downPlatform, setDownPlatform] = useState<'swiggy' | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [pendingConfirm, setPendingConfirm] = useState(false);
  const [orderId, setOrderId] = useState<number | null>(null);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(0);
  const [recognition, setRecognition] = useState<SpeechRecognition | null>(null);

  // Live Swiggy MCP mode (search & cart only; checkout remains simulated)
  const [liveMcpMode, setLiveMcpMode] = useState(false);
  const [mcpConnected, setMcpConnected] = useState(false);
  const [mcpAddresses, setMcpAddresses] = useState<SwiggyMcpAddress[]>([]);
  const [selectedAddressId, setSelectedAddressId] = useState<string>('');
  const [liveResults, setLiveResults] = useState<SwiggyMcpMenuItem[]>([]);
  const [liveCart, setLiveCart] = useState<SwiggyMcpCartResponse['data'] | null>(null);

  // Initialize health check + session on mount or language change
  useEffect(() => {
    let cancelled = false;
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
          setMessages([
            {
              role: 'assistant',
              text: 'Tell me what you are hungry for, your budget, and your delivery area (e.g. Hostel, Home, or Office).',
            },
          ]);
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
    init();
    return () => {
      cancelled = true;
    };
  }, [language]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  async function loadMcpAddresses() {
    try {
      const res = await getSwiggyMcpAddresses();
      setMcpAddresses(res.addresses ?? []);
      const defaultId =
        res.resolution?.defaultAddressId ?? res.addresses?.[0]?.id ?? '';
      setSelectedAddressId(defaultId);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Failed to load Swiggy addresses'
      );
    }
  }

  // Check Live Swiggy MCP status & listen for OAuth popup completion
  useEffect(() => {
    getSwiggyMcpStatus()
      .then((s) => {
        setMcpConnected(s.connected);
        if (s.connected) void loadMcpAddresses();
      })
      .catch(() => {});

    function onMessage(e: MessageEvent) {
      if (e.data?.type === 'swiggy-mcp-connected') {
        setMcpConnected(true);
        void loadMcpAddresses();
      }
    }
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, []);

  async function handleConnectSwiggyMcp() {
    setErrorMsg(null);
    try {
      const { authorize_url } = await startSwiggyMcpAuth();
      window.open(authorize_url, 'swiggy-mcp-auth', 'width=520,height=720');
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Failed to start Swiggy OAuth'
      );
    }
  }

  async function handleDisconnectSwiggyMcp() {
    await logoutSwiggyMcp().catch(() => {});
    setMcpConnected(false);
    setMcpAddresses([]);
    setSelectedAddressId('');
    setLiveResults([]);
    setLiveCart(null);
  }

  // Load existing live Swiggy cart when address is ready
  useEffect(() => {
    if (!liveMcpMode || !mcpConnected || !selectedAddressId) return;
    getSwiggyMcpCart(selectedAddressId)
      .then((res) => setLiveCart(res.data ?? null))
      .catch(() => {});
  }, [liveMcpMode, mcpConnected, selectedAddressId]);

  async function handleClearLiveCart() {
    setErrorMsg(null);
    try {
      await flushSwiggyMcpCart();
      setLiveCart(null);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Cleared your live Swiggy cart.' },
      ]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to clear Swiggy cart');
    }
  }

  async function handleAddLiveItem(item: SwiggyMcpMenuItem, quantity = 1) {
    if (!selectedAddressId || !item.restaurant_id || !item.menu_item_id) {
      setErrorMsg('Missing Swiggy address, restaurant ID, or menu item ID.');
      return;
    }
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      const cartRes = await addSwiggyMcpCartItem({
        restaurantId: item.restaurant_id,
        restaurantName: item.restaurant_name ?? 'Swiggy Restaurant',
        addressId: selectedAddressId,
        menuItemId: item.menu_item_id,
        quantity,
      });
      const updated = cartRes.data ?? null;
      setLiveCart(updated);
      const priceText = item.price !== undefined ? ` (₹${item.price})` : '';
      const totalText =
        updated?.pricing?.to_pay !== undefined
          ? ` Cart total: ₹${updated.pricing.to_pay}.`
          : '';
      const reply = `Added ${quantity}× ${item.name}${priceText} from ${
        item.restaurant_name ?? 'Swiggy'
      } to your cart.${totalText} Checkout remains simulated.`;
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      void speakReply(reply);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update Swiggy cart');
    } finally {
      setIsSubmitting(false);
    }
  }

  async function speakReply(text: string) {
    if (muted || !text.trim()) return;
    const blob = await speakWithSarvam(text, language);
    if (blob) {
      const url = URL.createObjectURL(blob);
      audioRef.current?.pause();
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => URL.revokeObjectURL(url);
      audio.play().catch(() => {});
      return;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(text);
      utt.lang = language;
      window.speechSynthesis.speak(utt);
    }
  }

  function toggleMic() {
    if (isListening) {
      recognition?.stop();
      setIsListening(false);
      return;
    }

    const SR = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    if (!SR) {
      setErrorMsg('Browser voice recognition is unavailable here. Please type your request.');
      return;
    }

    const r = new SR();
    r.lang = language;
    r.interimResults = true;
    r.continuous = false;

    r.onresult = (e: SpeechRecognitionEvent) => {
      const transcript = Array.from(e.results)
        .map((res) => res[0].transcript)
        .join('');
      setInputValue(transcript);
    };
    r.onend = () => setIsListening(false);
    r.onerror = () => setIsListening(false);

    r.start();
    setRecognition(r);
    setIsListening(true);
  }

  async function submitMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || isSubmitting) return;

    setErrorMsg(null);
    setIsSubmitting(true);
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInputValue('');

    try {
      if (liveMcpMode) {
        if (!mcpConnected) {
          setErrorMsg('Please connect Swiggy MCP first using the OAuth button.');
          return;
        }
        if (!selectedAddressId) {
          setErrorMsg('Select a Swiggy delivery address first.');
          return;
        }

        const lower = trimmed.toLowerCase();

        // 1. Check clear cart command
        if (/\b(clear|empty|flush)\b.*\bcart\b/.test(lower)) {
          await handleClearLiveCart();
          return;
        }

        // 2. Check ordinal selection from current results (e.g. "first", "option 2", "add 1st")
        const ordinalPatterns: [RegExp, number][] = [
          [/\b(first|1st|one|option\s*1)\b/, 0],
          [/\b(second|2nd|two|option\s*2)\b/, 1],
          [/\b(third|3rd|three|option\s*3)\b/, 2],
          [/\b(fourth|4th|four|option\s*4)\b/, 3],
          [/\b(fifth|5th|five|option\s*5)\b/, 4],
        ];
        for (const [pat, idx] of ordinalPatterns) {
          if (pat.test(lower) && liveResults[idx]) {
            await handleAddLiveItem(liveResults[idx], 1);
            return;
          }
        }

        // 3. Detect explicit "add <dish> to/in cart" intent
        const isAddIntent = /\b(add|order|put|get me)\b/i.test(lower);
        const cleanedQuery = trimmed
          .replace(/\b(please|can you|i want to|i'd like to|add|order|put|get me)\b/gi, '')
          .replace(/\b(in|to|into)\s+(my\s+)?cart\b/gi, '')
          .replace(/^(a|an|the|some)\s+/i, '')
          .replace(/\s+/g, ' ')
          .trim();

        const queryToSearch = cleanedQuery || trimmed;

        // If user named a dish already in liveResults with "add ...", add that match directly
        if (isAddIntent && liveResults.length > 0 && cleanedQuery) {
          const directMatch = liveResults.find(
            (r) =>
              r.name.toLowerCase().includes(cleanedQuery.toLowerCase()) &&
              r.menu_item_id &&
              r.restaurant_id
          );
          if (directMatch) {
            await handleAddLiveItem(directMatch, 1);
            return;
          }
        }

        // 4. Search live Swiggy menu
        const liveRes = await searchSwiggyMcpMenu(queryToSearch, selectedAddressId);
        const items = liveRes.items ?? [];
        setLiveResults(items);

        if (items.length === 0) {
          const reply = `No live Swiggy menu items found for "${queryToSearch}".`;
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          void speakReply(reply);
          return;
        }

        // If explicit add intent, auto-add the top valid item to live Swiggy cart
        if (isAddIntent) {
          const topItem = items.find((i) => i.menu_item_id && i.restaurant_id) ?? items[0];
          if (topItem.menu_item_id && topItem.restaurant_id) {
            await handleAddLiveItem(topItem, 1);
            return;
          }
        }

        // Otherwise list top options with product names and prices
        const summaryLines = items.slice(0, 3).map((item, idx) => {
          const price = item.price !== undefined ? ` — ₹${item.price}` : '';
          const rest = item.restaurant_name ? ` (${item.restaurant_name})` : '';
          return `${idx + 1}. ${item.name}${rest}${price}`;
        });
        const reply = `Found ${items.length} Swiggy options for "${queryToSearch}":\n${summaryLines.join(
          '\n'
        )}\nSay "first", "second", or click Add to Cart.`;
        setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
        void speakReply(`Found ${items.length} options for ${queryToSearch}.`);
        return;
      }

      let sid = sessionId;
      if (!sid) {
        const s = await createSession(language);
        sid = s.session_id;
        setSessionId(sid);
      }

      const res = await sendChatTurn(sid, trimmed, downPlatform);
      setMessages((prev) => [...prev, { role: 'assistant', text: res.response_text }]);
      setResults(res.search_results ?? []);
      setCart(res.cart ?? []);
      setPendingConfirm(Boolean(res.pending_confirmation));
      if (res.order_placed && res.order_id) {
        setOrderId(res.order_id);
      }
      void speakReply(res.response_text);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Request failed';
      setErrorMsg(msg);
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleToggleDownPlatform(platform: 'swiggy') {
    const next = downPlatform === platform ? null : platform;
    setDownPlatform(next);
    if (next && sessionId) {
      try {
        const res = await sendChatTurn(sessionId, '_noop_', next);
        setResults(res.search_results ?? []);
      } catch {
        // Ignore if session not ready
      }
    }
  }

  async function handleResetSession() {
    setErrorMsg(null);
    try {
      const s = await createSession(language);
      setSessionId(s.session_id);
      setMessages([
        {
          role: 'assistant',
          text: 'New session started. What are you hungry for?',
        },
      ]);
      setResults([]);
      setCart([]);
      setPendingConfirm(false);
      setOrderId(null);
      setDownPlatform(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to reset session');
    }
  }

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
                  ? 'Offline rule-based mode'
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
              onClick={() => setMuted((m) => !m)}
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
            {isSubmitting && (
              <div className="self-start bg-cream/10 text-cream/70 rounded-2xl px-4 py-2 text-xs font-sans italic">
                Thinking...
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
                {isListening && (
                  <span
                    className="absolute inset-0 rounded-full bg-cream/35 animate-pulse-ring"
                    aria-hidden="true"
                  />
                )}
                <button
                  type="button"
                  onClick={toggleMic}
                  aria-label={isListening ? 'Stop listening' : 'Start voice input'}
                  aria-pressed={isListening}
                  className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-colors ${
                    isListening
                      ? 'bg-cream text-terracotta'
                      : 'bg-cream/15 text-cream border border-cream/35 hover:bg-cream/25'
                  }`}
                >
                  {isListening ? <MicOff size={20} /> : <Mic size={20} />}
                </button>
              </div>

              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Type your food request..."
                aria-label="Food request"
                className="flex-1 bg-cream/10 border border-cream/30 text-cream placeholder-cream/45 rounded-full px-5 py-3 text-sm font-sans focus:outline-none focus:ring-2 focus:ring-butter"
              />

              <button
                type="submit"
                disabled={isSubmitting || !inputValue.trim()}
                className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-5 py-3.5 rounded-full hover:bg-butter disabled:opacity-45 transition-colors flex items-center gap-2 flex-shrink-0"
              >
                <span>SEND</span>
                <Send size={14} />
              </button>
            </div>
            <div className="text-xs font-sans text-cream/75 italic min-h-4 pl-2">
              {isListening ? 'Listening...' : ''}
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

          {/* Data source mode: Simulated (default) vs Live Swiggy MCP (search & cart only) */}
          <div className="bg-chocolate/35 border border-cream/15 rounded-2xl p-3.5 flex flex-col gap-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-sans uppercase tracking-wider text-cream/75">
                Data source:
              </span>
              <div className="flex items-center bg-cream/10 rounded-full p-0.5 text-[11px] font-sans">
                <button
                  type="button"
                  onClick={() => setLiveMcpMode(false)}
                  className={`px-3 py-1 rounded-full transition-colors ${
                    !liveMcpMode
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'text-cream/80 hover:text-cream'
                  }`}
                >
                  Simulated
                </button>
                <button
                  type="button"
                  onClick={() => setLiveMcpMode(true)}
                  className={`px-3 py-1 rounded-full transition-colors ${
                    liveMcpMode
                      ? 'bg-butter text-charcoal font-semibold'
                      : 'text-cream/80 hover:text-cream'
                  }`}
                >
                  Live Swiggy MCP
                </button>
              </div>
            </div>

            {liveMcpMode && (
              <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-cream/10 text-xs font-sans">
                {mcpConnected ? (
                  <>
                    <span className="text-[10px] uppercase tracking-wider px-2.5 py-1 rounded-full bg-lettuce/90 text-cream font-semibold">
                      Swiggy Connected
                    </span>
                    {mcpAddresses.length > 0 && (
                      <select
                        aria-label="Swiggy delivery address"
                        value={selectedAddressId}
                        onChange={(e) => setSelectedAddressId(e.target.value)}
                        className="flex-1 min-w-[180px] bg-cream/10 border border-cream/25 text-cream rounded-full px-3 py-1 text-xs focus:outline-none"
                      >
                        {mcpAddresses.map((addr) => (
                          <option
                            key={addr.id}
                            value={addr.id}
                            className="bg-chocolate text-cream"
                          >
                            {addr.addressCategory ? `[${addr.addressCategory}] ` : ''}
                            {addr.addressLine}
                          </option>
                        ))}
                      </select>
                    )}
                    <button
                      type="button"
                      onClick={() => void handleDisconnectSwiggyMcp()}
                      className="text-[11px] underline text-cream/75 hover:text-cream"
                    >
                      Disconnect
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => void handleConnectSwiggyMcp()}
                    className="bg-butter text-charcoal font-semibold text-xs uppercase tracking-wider px-4 py-1.5 rounded-full hover:opacity-90 transition-opacity"
                  >
                    Connect Swiggy (OAuth)
                  </button>
                )}
                <span className="w-full text-[10px] text-cream/60">
                  Search &amp; cart preview only — checkout stays simulated.
                </span>
              </div>
            )}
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

          {/* Ranked search results (Live MCP vs Simulated) */}
          {liveMcpMode ? (
            <>
              {/* Dedicated Live Swiggy Cart Tile */}
              <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 border-butter">
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div>
                    <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta">
                      YOUR SWIGGY CART (LIVE)
                    </p>
                    {liveCart?.restaurant?.name && (
                      <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                        {liveCart.restaurant.name}
                      </p>
                    )}
                  </div>
                  {(liveCart?.items?.length ?? 0) > 0 && (
                    <button
                      type="button"
                      onClick={() => void handleClearLiveCart()}
                      className="text-[11px] font-sans uppercase tracking-wider text-terracotta hover:underline"
                    >
                      Clear cart
                    </button>
                  )}
                </div>

                {liveCart && (liveCart.items?.length ?? 0) > 0 ? (
                  <>
                    <div className="flex flex-col gap-2">
                      {liveCart.items?.map((c, i) => (
                        <div
                          key={`${c.menu_item_id}-${i}`}
                          className="flex items-center justify-between text-sm font-sans py-1.5 border-b border-charcoal/10 last:border-none"
                        >
                          <span className="font-medium">
                            {c.quantity}× {c.name}
                          </span>
                          <span className="font-serif font-bold">₹{c.final_price}</span>
                        </div>
                      ))}
                    </div>
                    {liveCart.pricing && (
                      <div className="mt-3 pt-3 border-t border-charcoal/15 grid grid-cols-2 gap-y-1 text-xs font-sans text-charcoal/75">
                        <span>Item total</span>
                        <span className="text-right">₹{liveCart.pricing.item_total}</span>
                        <span>Delivery</span>
                        <span className="text-right">₹{liveCart.pricing.delivery_charge}</span>
                        <span>Taxes &amp; charges</span>
                        <span className="text-right">₹{liveCart.pricing.taxes_and_charges}</span>
                        <span className="font-bold text-charcoal pt-1">To pay</span>
                        <span className="text-right font-serif font-bold text-base text-charcoal pt-1">
                          ₹{liveCart.pricing.to_pay}
                        </span>
                      </div>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        const demoNum = Math.floor(100000 + Math.random() * 900000);
                        setOrderId(demoNum);
                        setMessages((prev) => [
                          ...prev,
                          {
                            role: 'assistant',
                            text: `Simulated Demo Order #${demoNum} created from your live Swiggy cart preview. No real order was placed.`,
                          },
                        ]);
                      }}
                      className="mt-4 w-full bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:opacity-90 transition-opacity"
                    >
                      SIMULATE DEMO CHECKOUT (NO REAL ORDER)
                    </button>
                  </>
                ) : (
                  <p className="text-xs font-sans text-charcoal/65">
                    Your Swiggy cart is empty. Search for a dish or say &ldquo;add veg
                    biryani in my cart&rdquo;.
                  </p>
                )}
              </div>

              {liveResults.length > 0 ? (
                <div className="flex flex-col gap-3">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-sans uppercase tracking-[0.2em] text-cream/75">
                      LIVE SWIGGY MCP RESULTS
                    </p>
                    <span className="text-[10px] font-sans uppercase tracking-wider bg-butter text-charcoal font-semibold px-2.5 py-1 rounded-full">
                      {liveResults.length} found
                    </span>
                  </div>

                  {liveResults.slice(0, 5).map((item, idx) => (
                    <div
                      key={`${item.menu_item_id ?? item.name}-${idx}`}
                      className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-[10px] font-sans uppercase tracking-widest px-2 py-0.5 rounded-full bg-butter/40 text-charcoal font-semibold">
                              LIVE SWIGGY #{idx + 1}
                            </span>
                            {item.isVeg !== undefined && (
                              <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/70">
                                {item.isVeg ? 'VEG' : 'NON-VEG'}
                              </span>
                            )}
                          </div>
                          <h3 className="font-serif text-xl font-bold">{item.name}</h3>
                          <p className="text-xs font-sans text-charcoal/70">
                            {item.restaurant_name ?? 'Swiggy Restaurant'}
                            {item.rating ? ` · ★ ${item.rating}` : ''}
                          </p>
                        </div>
                        {item.price !== undefined && (
                          <p className="font-serif text-2xl font-bold flex-shrink-0">
                            ₹{item.price}
                          </p>
                        )}
                      </div>

                      <button
                        type="button"
                        disabled={isSubmitting || !item.menu_item_id || !item.restaurant_id}
                        onClick={() => void handleAddLiveItem(item)}
                        className="mt-4 w-full bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate disabled:opacity-45 transition-colors"
                      >
                        ADD TO LIVE CART →
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-8 text-center">
                  <p className="text-xs font-sans uppercase tracking-widest text-cream/60 mb-2">
                    LIVE SWIGGY MCP (SEARCH &amp; CART)
                  </p>
                  <p className="text-sm font-sans text-cream/80">
                    Connect your Swiggy account via OAuth, pick a saved address, and search
                    for a dish or say &ldquo;add veg biryani in my cart&rdquo;. Checkout
                    remains simulated.
                  </p>
                </div>
              )}
            </>
          ) : results.length > 0 ? (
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
