import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Eye,
  HelpCircle,
  Loader2,
  MapPin,
  Mic,
  RotateCcw,
  Send,
  Volume2,
  VolumeX,
  Zap,
} from 'lucide-react';
import SpotlightTour from '../components/SpotlightTour';
import { UI_STRINGS } from '../i18n';
import { useCartStore, usePrefsStore } from '../store/useMealMateStore';
import { isDebugUiEnabled, logFrontendAction } from '../utils/actionLogger';
import {
  detectLiveLanguage,
  extractLiveBudget,
  extractLiveDishQuery,
  extractLiveOrdinal,
  filterAndSortLiveItems,
} from '../utils/liveMcpHelper';
import {
  addSwiggyMcpCartItem,
  createDabbaSquad,
  createSession,
  fetchMenuCatalog,
  flushSwiggyMcpCart,
  getDabbaAvailability,
  getDabbaCredits,
  getDabbaDropPoints,
  getDabbaMenu,
  getDabbaPlans,
  getDabbaSquad,
  getAuthMe,
  getDabbaSubscription,
  getHealth,
  getSession,
  getSwiggyMcpAddresses,
  getSwiggyMcpCart,
  getSwiggyMcpStatus,
  joinDabbaSquad,
  logDevAudioSample,
  logFoodEvent,
  logoutSwiggyMcp,
  matchSwiggyMcpAddress,
  pauseDabbaSubscription,
  postMenuCartAction,
  searchSwiggyMcpMenu,
  selectDabbaDropPoint,
  selectSwiggyMcpAddress,
  sendChatTurn,
  speakWithSarvam,
  startSwiggyMcpAuth,
  subscribeDabba,
  topupDabbaCredits,
  transcribeServerAsr,
  updateAuthPreferences,
  updateSessionLanguage,
  voteDabbaMenu,
} from '../api';
import DabbaModeToggle from '../components/dabba/DabbaModeToggle';
import DabbaPlanCards from '../components/dabba/DabbaPlanCards';
import DabbaCheckoutSheet from '../components/dabba/DabbaCheckoutSheet';
import DabbaMenuWeek from '../components/dabba/DabbaMenuWeek';
import DabbaCreditsWidget from '../components/dabba/DabbaCreditsWidget';
import DabbaDropPointPicker from '../components/dabba/DabbaDropPointPicker';
import DabbaSquadPanel from '../components/dabba/DabbaSquadPanel';
import DabbaSubscriptionCard from '../components/dabba/DabbaSubscriptionCard';
import IdentityModal from '../components/dabba/IdentityModal';
import UserBadge from '../components/UserBadge';
import StorefrontMenuGrid from '../components/menu/StorefrontMenuGrid';
import GhostCursorLayer, {
  findAgentTarget,
  prefersReducedMotion,
  pulseTargetElement,
  sleep,
  type ChoreographyAction,
  type GhostCursorState,
} from '../components/assistant/GhostCursorLayer';
import MorphingAssistantBubble from '../components/assistant/MorphingAssistantBubble';
import JudgeTraceDrawer from '../components/assistant/JudgeTraceDrawer';
import VoiceOrb from '../components/assistant/VoiceOrb';
import type {
  AgentActionStep,
  AppLanguage,
  CatalogMenuItem,
  ChatMessage,
  DabbaDropPoint,
  DabbaPlan,
  DabbaSquad,
  DabbaSubscription,
  MenuCartConflict,
  SearchResultItem,
  SwiggyMcpAddress,
  SwiggyMcpCartResponse,
  SwiggyMcpMenuItem,
  TurnTrace,
} from '../types';

// Explicit single-active voice state machine:
//   idle -> listening -> thinking -> speaking -> idle
type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking';

const LANGUAGES: { code: AppLanguage; label: string }[] = [
  { code: 'en-IN', label: 'English' },
  { code: 'hi-IN', label: 'हिन्दी' },
  { code: 'mr-IN', label: 'मराठी' },
];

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

function getTimeGreetingHint(lang: AppLanguage): string {
  const hr = new Date().getHours();
  // Between 11 pm and 5 am: no time-based food suggestions
  if (hr >= 23 || hr < 5) return '';
  if (lang === 'hi-IN') {
    return hr < 11
      ? 'सुबह का नाश्ता: इडली या मसाला डोसा?'
      : hr < 16
      ? 'दोपहर का खाना: बिरयानी या थाली?'
      : 'रात का खाना: पनीर या बिरयानी?';
  }
  if (lang === 'mr-IN') {
    return hr < 11
      ? 'सकाळचा नाश्ता: इडली किंवा मसाला डोसा?'
      : hr < 16
      ? 'दुपारचे जेवण: बिर्याणी किंवा थाळी?'
      : 'रात्रीचे जेवण: पनीर किंवा बिर्याणी?';
  }
  return hr < 11
    ? 'Good morning — idli sambar or masala dosa?'
    : hr < 16
    ? 'Lunchtime — veg biryani or thali?'
    : 'Dinner time — paneer tikka, biryani or noodles?';
}

/** Strip emoji and markdown, and keep spoken TTS replies to 1-2 short sentences. */
function stripForTTS(raw: string): string {
  const noEmoji = raw
    .replace(/[\p{Emoji_Presentation}\p{Extended_Pictographic}]/gu, '')
    .replace(/[*_`#>•]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  const sentences = noEmoji.split(/(?<=[.!?।])\s+/).filter(Boolean);
  return sentences.slice(0, 2).join(' ').trim();
}

const VAD_BARGE_IN_RMS_THRESHOLD = 0.20;
const VAD_BARGE_IN_SUSTAINED_FRAMES = 10; // ~600ms at 60ms/frame
const VAD_BARGE_IN_START_GUARD_MS = 1000;
const ASR_POST_SPEECH_COOLDOWN_MS = 800;

export default function AssistantPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const inputRef = useRef<HTMLInputElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const chatAbortRef = useRef<AbortController | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);
  const ttsSessionRef = useRef<number>(0);
  const lastSpokenTextRef = useRef<string>('');
  const ttsStartedAtRef = useRef<number>(0);
  const ttsEndedAtRef = useRef<number>(0);
  const startRecognitionRef = useRef<() => void>(() => {});
  const submitMessageRef = useRef<
    (
      text: string,
      source: 'agent' | 'manual',
      alternatives?: string[],
      altConfidences?: number[],
      skipAsrCorrection?: boolean
    ) => Promise<void>
  >(async () => {});
  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);
  const alwaysOnMicRef = useRef<boolean>(false);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const vadIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const restartTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const {
    language,
    setLanguage,
    speechRate,
    setSpeechRate,
    asrMode,
    setAsrMode,
    vegOnly,
    toggleVegOnly,
    jain,
    toggleJain,
    noOnionGarlic,
    toggleNoOnionGarlic,
    defaultBudget,
    spiceLevel,
    setSpiceLevel,
    favoriteCuisines,
    toggleFavoriteCuisine,
    usualAddress,
    setUsualAddress,
    savedAddresses,
    addSavedAddress,
    showActionFlow,
    toggleShowActionFlow,
    liveMcpMode,
    setLiveMcpMode,
    selectedAddressId,
    setSelectedAddressId,
    user,
    mode,
    setMode,
    dabbaState,
    setDabbaState,
  } = usePrefsStore();
  const [confirmedAddress, setConfirmedAddress] = useState<string | null>(null);
  const [showMyAddresses, setShowMyAddresses] = useState(false);
  const [newAddrLabel, setNewAddrLabel] = useState('');
  const [newAddrNote, setNewAddrNote] = useState('');
  const [checkoutModalOpen, setCheckoutModalOpen] = useState(false);
  const [pendingQuestionType, setPendingQuestionType] = useState<string | null>(null);

  const { cart, results, pendingConfirm, setCartState, clearCartState } = useCartStore();
  const t = UI_STRINGS[language];
  const setResults = useCallback(
    (next: SearchResultItem[]) => setCartState(useCartStore.getState().cart, next),
    [setCartState]
  );

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>('none');
  const [backendOnline, setBackendOnline] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [inputValue, setInputValue] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const voiceStateRef = useRef<VoiceState>('idle');
  const [alwaysOnMic, setAlwaysOnMic] = useState(false);
  const [muted, setMuted] = useState(false);
  const mutedRef = useRef(false);
  const [downPlatform, setDownPlatform] = useState<'swiggy' | null>(null);

  const [userCoords, setUserCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [locationStatus, setLocationStatus] = useState<'unsent' | 'pending' | 'granted' | 'denied'>('unsent');

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [orderId, setOrderId] = useState<number | null>(null);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(0);
  const [tourStep, setTourStep] = useState<number | null>(() =>
    searchParams.get('tour') === '1' ? 0 : null
  );

  // Sync ?tour=1 query param if navigated from landing page while mounted
  useEffect(() => {
    if (searchParams.get('tour') === '1') {
      setTourStep(0);
    }
  }, [searchParams]);

  // Escape closes tour; auto-open the relevant assistant/settings pane for each step
  useEffect(() => {
    if (tourStep === null) return;
    const step = t.tourSteps[tourStep];
    if (step) {
      if (step.target === 'language' || step.target === 'ai-dock') {
        setAssistantExpanded(false);
        setAssistantSettingsOpen(false);
      } else if (step.target === 'mic' || step.target === 'ai-settings') {
        setAssistantExpanded(true);
        setAssistantSettingsOpen(false);
      } else if (step.target === 'location' || step.target === 'datasource') {
        setAssistantExpanded(true);
        setAssistantSettingsOpen(true);
      }
      window.setTimeout(() => {
        document
          .querySelector(`[data-tour="${step.target}"]`)
          ?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 60);
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeTour();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [tourStep]);

  function closeTour() {
    setTourStep(null);
    setAssistantExpanded(false);
    setAssistantSettingsOpen(false);
    if (searchParams.has('tour')) {
      searchParams.delete('tour');
      setSearchParams(searchParams, { replace: true });
    }
  }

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

  const ttsSafetyTimerRef = useRef<number | null>(null);

  const stopTTS = useCallback(() => {
    if (ttsSafetyTimerRef.current) {
      clearTimeout(ttsSafetyTimerRef.current);
      ttsSafetyTimerRef.current = null;
    }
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

  const stopVadMonitor = useCallback(() => {
    if (vadIntervalRef.current) {
      clearInterval(vadIntervalRef.current);
      vadIntervalRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
  }, []);

  const stopRecognition = useCallback(() => {
    if (restartTimerRef.current) {
      clearTimeout(restartTimerRef.current);
      restartTimerRef.current = null;
    }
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
      alwaysOnMicRef.current = false;
      chatAbortRef.current?.abort();
      stopTTS();
      stopRecognition();
      stopVadMonitor();
    };
  }, [stopTTS, stopRecognition, stopVadMonitor]);

  // Live Swiggy MCP mode (search & cart preview; explicit read-back before live confirmation)
  const [mcpConnected, setMcpConnected] = useState(false);
  const [mcpAddresses, setMcpAddresses] = useState<SwiggyMcpAddress[]>([]);
  const [mcpAddressConfirmed, setMcpAddressConfirmed] = useState(false);
  const [showMcpAddressPicker, setShowMcpAddressPicker] = useState(false);
  const [lastLiveQuery, setLastLiveQuery] = useState<string>('');
  const [liveCheckoutReadBack, setLiveCheckoutReadBack] = useState(false);
  const [liveResults, setLiveResults] = useState<SwiggyMcpMenuItem[]>([]);
  const [liveCart, setLiveCart] = useState<SwiggyMcpCartResponse['data'] | null>(null);

  // Campus Dabba state (mode === 'dabba')
  const [dabbaLiveMcpSupported, setDabbaLiveMcpSupported] = useState(false);
  const [dabbaPlans, setDabbaPlans] = useState<DabbaPlan[]>([]);
  const [dabbaDropPoints, setDabbaDropPoints] = useState<DabbaDropPoint[]>([]);
  const [dabbaSubscription, setDabbaSubscription] = useState<DabbaSubscription | null>(null);
  const [dabbaSquad, setDabbaSquad] = useState<DabbaSquad | null>(null);
  const [dabbaMenu, setDabbaMenu] = useState<Record<string, string[]>>({});
  const [dabbaTallies, setDabbaTallies] = useState<Record<string, number>>({});
  const [dabbaUserVotes, setDabbaUserVotes] = useState<string[]>([]);
  const [dabbaCheckoutOpen, setDabbaCheckoutOpen] = useState(false);
  const [dabbaBusy, setDabbaBusy] = useState(false);
  const [dabbaLoading, setDabbaLoading] = useState(false);
  const [dabbaLoadError, setDabbaLoadError] = useState<string | null>(null);
  const [dabbaTab, setDabbaTab] = useState<'plans' | 'menu' | 'logistics'>('plans');
  const [identityModalOpen, setIdentityModalOpen] = useState(false);
  const pendingDabbaActionRef = useRef<(() => void) | null>(null);
  const [identityToast, setIdentityToast] = useState<string | null>(null);

  // Swiggy-style browseable menu storefront + morphing AI bubble + action flow
  const [assistantExpanded, setAssistantExpanded] = useState(false);
  const [catalogItems, setCatalogItems] = useState<CatalogMenuItem[]>([]);
  const [pickedForYou, setPickedForYou] = useState<CatalogMenuItem[]>([]);
  const [mealSlot, setMealSlot] = useState<string | undefined>(undefined);
  const [catalogCuisines, setCatalogCuisines] = useState<string[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [menuSearchQuery, setMenuSearchQuery] = useState('');
  const [menuDietFilter, setMenuDietFilter] = useState<'all' | 'veg' | 'non_veg'>(() =>
    vegOnly ? 'veg' : 'all'
  );
  const [menuCuisineFilter, setMenuCuisineFilter] = useState('All');
  const [menuMaxBudgetFilter, setMenuMaxBudgetFilter] = useState<number | null>(
    defaultBudget ?? null
  );
  const [cartConflict, setCartConflict] = useState<MenuCartConflict | null>(null);
  const [flowSteps, setFlowSteps] = useState<AgentActionStep[]>([]);
  const [cornerMessage, setCornerMessage] = useState<string | null>(null);
  const [latestTrace, setLatestTrace] = useState<TurnTrace | null>(null);
  const [demoReplayMode, setDemoReplayMode] = useState(false);
  const [asrFallbackNotice, setAsrFallbackNotice] = useState<string | null>(null);
  const [assistantSettingsOpen, setAssistantSettingsOpen] = useState(false);
  const [devRecordMode, setDevRecordMode] = useState(false);
  const [devSpeakerId, setDevSpeakerId] = useState('spk_1');
  const [devNoiseEnv, setDevNoiseEnv] = useState<'quiet' | 'noisy' | 'speakerphone'>('quiet');
  const lastAudioCaptureRef = useRef<{
    blob: Blob | null;
    alternatives: string[];
    confidences: number[];
  } | null>(null);
  const [activeTargetId, setActiveTargetId] = useState<string | null>(null);
  const [ghostCursor, setGhostCursor] = useState<GhostCursorState>({
    visible: false,
    x: 0,
    y: 0,
    clicking: false,
    label: '',
  });
  const flowRunIdRef = useRef(0);
  const pendingFlowCommitRef = useRef<(() => Promise<void>) | null>(null);

  const requireIdentity = useCallback((action: () => void) => {
    if (usePrefsStore.getState().user !== null) {
      action();
      return;
    }
    pendingDabbaActionRef.current = action;
    setIdentityModalOpen(true);
  }, []);

  const loadDabbaData = useCallback(
    async (sid: string | null) => {
      setDabbaLoading(true);
      setDabbaLoadError(null);
      try {
        const [plansRes, dpRes] = await Promise.all([
          getDabbaPlans(),
          getDabbaDropPoints(),
        ]);
        setDabbaPlans(plansRes.plans);
        setDabbaDropPoints(dpRes.drop_points);

        const currentDabba = usePrefsStore.getState().dabbaState;
        const defaultPlanId =
          currentDabba.selectedPlanId || plansRes.plans[0]?.id || null;
        if (defaultPlanId) {
          const menuRes = await getDabbaMenu(
            defaultPlanId,
            undefined,
            sid ?? undefined
          );
          setDabbaMenu(menuRes.menu);
          setDabbaTallies(menuRes.tallies);
          setDabbaUserVotes(menuRes.user_votes ?? []);
        }

        if (sid) {
          const [subRes, credRes, sqRes] = await Promise.all([
            getDabbaSubscription(sid),
            getDabbaCredits(sid),
            getDabbaSquad(sid),
          ]);
          setDabbaSubscription(subRes.subscription);
          setDabbaSquad(sqRes.squad);
          const latestDabba = usePrefsStore.getState().dabbaState;
          setDabbaState({
            creditsBalancePaise: credRes.balance_paise,
            mealsRemaining: credRes.meals_remaining,
            subscriptionId: subRes.subscription?.subscription_id ?? null,
            dropPointId:
              latestDabba.dropPointId ??
              subRes.subscription?.drop_point_id ??
              dpRes.drop_points[0]?.id ??
              null,
            squadId: sqRes.squad?.squad_id ?? null,
          });
        }
      } catch (err) {
        setDabbaLoadError(
          err instanceof Error ? err.message : 'Could not load Campus Dabba plans.'
        );
      } finally {
        setDabbaLoading(false);
      }
    },
    [setDabbaState]
  );

  useEffect(() => {
    getDabbaAvailability()
      .then((a) => setDabbaLiveMcpSupported(Boolean(a.live_mcp)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (mode === 'dabba' && user === null) {
      setMode('food_order');
    }
  }, [mode, user, setMode]);

  useEffect(() => {
    if (mode === 'dabba' && user !== null) {
      void loadDabbaData(sessionId);
    }
  }, [mode, user, sessionId, loadDabbaData]);

  // Check Live Swiggy MCP status & listen for OAuth popup completion
  useEffect(() => {
    getSwiggyMcpStatus()
      .then((s) => {
        setMcpConnected(s.connected);
        setDemoReplayMode(Boolean((s as { replay?: boolean }).replay));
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

  // Load existing live Swiggy cart when address is ready
  useEffect(() => {
    if (!liveMcpMode || !mcpConnected || !selectedAddressId) return;
    getSwiggyMcpCart(selectedAddressId)
      .then((res) => setLiveCart(res.data ?? null))
      .catch(() => {});
  }, [liveMcpMode, mcpConnected, selectedAddressId]);

  const welcomeMessage = useCallback((langCode: AppLanguage) => {
    const hint = getTimeGreetingHint(langCode);
    const base = UI_STRINGS[langCode]?.welcome ?? UI_STRINGS['en-IN'].welcome;
    return hint ? `${base}\n${hint}` : base;
  }, []);

  const bootstrapNewSession = useCallback(
    async (langCode: AppLanguage) => {
      const session = await createSession(langCode);
      setSessionId(session.session_id);
      usePrefsStore.getState().setSessionId(session.session_id);
      setMessages([{ role: 'assistant', text: welcomeMessage(langCode) }]);
      clearCartState();
      setOrderId(null);
      return session.session_id;
    },
    [clearCartState, welcomeMessage]
  );

  // Initialize health check + validate persisted session on mount (runs once)
  useEffect(() => {
    let cancelled = false;
    alwaysOnMicRef.current = false;
    setAlwaysOnMic(false);
    stopTTS();
    stopRecognition();
    stopVadMonitor();
    chatAbortRef.current?.abort();
    updateVoiceState('idle');

    async function bootstrap() {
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

      const persistedAuth = usePrefsStore.getState();
      if (persistedAuth.authToken || persistedAuth.user) {
        try {
          const me = await getAuthMe(persistedAuth.authToken);
          if (!cancelled) {
            const store = usePrefsStore.getState();
            store.setUser({
              id: me.user.id,
              phone: me.user.phone,
              displayName: me.user.display_name,
            });
            if (me.preferences && typeof me.preferences === 'object') {
              store.hydratePreferences(me.preferences);
            }
          }
        } catch (err) {
          const msg = err instanceof Error ? err.message : '';
          if (msg.startsWith('API 401:')) {
            usePrefsStore.getState().clearUser();
          }
        }
      }

      const persisted = usePrefsStore.getState().sessionId;
      if (persisted) {
        try {
          const s = await getSession(persisted);
          if (!cancelled) {
            setSessionId(persisted);
            usePrefsStore.getState().setSessionId(persisted);
            if (Array.isArray(s.cart) && s.cart.length > 0) {
              setCartState(s.cart);
            }
            if (typeof s.current_address === 'string' && s.current_address.trim()) {
              setConfirmedAddress(s.current_address);
            }
            const sLang = (s.language === 'hi-IN' || s.language === 'mr-IN' ? s.language : 'en-IN') as AppLanguage;
            setMessages([{ role: 'assistant', text: welcomeMessage(sLang) }]);
          }
          return;
        } catch {
          // 404 = session genuinely gone; fall through to create new
        }
      }

      try {
        if (!cancelled) {
          await bootstrapNewSession(language);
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
    void bootstrap();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Language change: PATCH existing session without recreating it or resetting cart
  const didMountLangRef = useRef(false);
  useEffect(() => {
    if (!didMountLangRef.current) {
      didMountLangRef.current = true;
      return;
    }
    alwaysOnMicRef.current = false;
    setAlwaysOnMic(false);
    stopTTS();
    stopRecognition();
    stopVadMonitor();
    chatAbortRef.current?.abort();
    updateVoiceState('idle');

    const sid = usePrefsStore.getState().sessionId;
    if (!sid) return;
    updateSessionLanguage(sid, language).catch(() => {
      // if PATCH fails, session stays valid with old language
    });
    setMessages((prev) =>
      prev.length <= 1
        ? [{ role: 'assistant', text: welcomeMessage(language) }]
        : prev
    );
  }, [language, stopTTS, stopRecognition, stopVadMonitor, updateVoiceState, welcomeMessage]);

  // Sync preference changes to backend when user is authenticated
  const didMountPrefsRef = useRef(false);
  useEffect(() => {
    if (!didMountPrefsRef.current) {
      didMountPrefsRef.current = true;
      return;
    }
    if (!user) return;
    const token = usePrefsStore.getState().authToken;
    updateAuthPreferences(
      {
        vegOnly,
        jain,
        noOnionGarlic,
        defaultBudget,
        spiceLevel,
        favoriteCuisines,
        usualAddress,
        savedAddresses,
        showActionFlow,
      },
      token
    ).catch(() => {});
  }, [user, vegOnly, jain, noOnionGarlic, defaultBudget, spiceLevel, favoriteCuisines, usualAddress, savedAddresses, showActionFlow]);

  // Load browseable Swiggy menu catalog + dynamic personalized Picked for you rail
  const cartRefreshKey = `${cart.map((c) => `${c.listing_id}:${c.quantity}`).join(',')}|${orderId ?? ''}`;
  useEffect(() => {
    if (mode !== 'food_order' || liveMcpMode) return;
    let cancelled = false;
    setCatalogLoading(true);
    const token = usePrefsStore.getState().authToken;
    fetchMenuCatalog(
      {
        diet: menuDietFilter === 'all' ? undefined : menuDietFilter,
        cuisine: menuCuisineFilter,
        max_budget: menuMaxBudgetFilter ?? undefined,
        q: menuSearchQuery,
        session_id: sessionId ?? undefined,
        jain,
        no_onion_garlic: noOnionGarlic,
        max_spice: spiceLevel ?? undefined,
        favorite_cuisines: favoriteCuisines,
        lat: userCoords?.lat,
        lng: userCoords?.lng,
      },
      token
    )
      .then((res) => {
        if (cancelled) return;
        setCatalogItems(res.items);
        setPickedForYou(res.picked_for_you);
        setMealSlot(res.meal_slot);
        setCatalogCuisines(res.cuisines);
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setCatalogLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [
    mode,
    liveMcpMode,
    sessionId,
    user,
    vegOnly,
    jain,
    noOnionGarlic,
    spiceLevel,
    favoriteCuisines,
    menuDietFilter,
    menuCuisineFilter,
    menuMaxBudgetFilter,
    menuSearchQuery,
    userCoords,
    cartRefreshKey,
  ]);

  const flushAndStopActionFlow = useCallback(async () => {
    if (pendingFlowCommitRef.current) {
      logFrontendAction('flow', 'flow_flush_stop');
    }
    flowRunIdRef.current += 1;
    const flush = pendingFlowCommitRef.current;
    pendingFlowCommitRef.current = null;
    setActiveTargetId(null);
    setGhostCursor((prev) => ({ ...prev, visible: false, clicking: false }));
    setFlowSteps([]);
    setCornerMessage(null);
    if (flush) {
      await flush();
    }
  }, []);

  const runChoreography = useCallback(async (actions: ChoreographyAction[]) => {
    logFrontendAction('flow', 'flow_start', { steps: actions.map((a) => a.id) });
    const runId = ++flowRunIdRef.current;
    let committedCount = 0;
    const flushRemaining = async () => {
      for (let idx = committedCount; idx < actions.length; idx++) {
        committedCount = idx + 1;
        await actions[idx].onCommit?.();
      }
    };
    pendingFlowCommitRef.current = flushRemaining;

    const animateFlow =
      usePrefsStore.getState().showActionFlow && !prefersReducedMotion();

    if (!animateFlow) {
      await flushRemaining();
      if (pendingFlowCommitRef.current === flushRemaining) {
        pendingFlowCommitRef.current = null;
      }
      return;
    }

    const initial: AgentActionStep[] = actions.map((a) => ({
      id: a.id,
      label: a.label,
      targetSelector: a.targetId,
      status: 'pending',
    }));
    setCornerMessage(null);
    setFlowSteps(initial);

    // Start ghost cursor near corner AI dock
    setGhostCursor({
      visible: true,
      x: Math.max(24, window.innerWidth - 130),
      y: Math.max(24, window.innerHeight - 90),
      clicking: false,
      label: actions[0]?.label ?? '',
    });
    await sleep(160);

    for (let i = 0; i < actions.length; i++) {
      if (flowRunIdRef.current !== runId) return;
      const step = actions[i];
      setFlowSteps((prev) =>
        prev.map((s, idx) => ({
          ...s,
          status: idx < i ? 'done' : idx === i ? 'active' : 'pending',
        }))
      );

      const targetMatch = findAgentTarget(step.targetId, step.fallbackTargetId);
      if (targetMatch) {
        targetMatch.el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        await sleep(200);
        if (flowRunIdRef.current !== runId) return;
        const rect = targetMatch.el.getBoundingClientRect();
        setGhostCursor({
          visible: true,
          x: rect.left + rect.width * 0.5,
          y: rect.top + rect.height * 0.5,
          clicking: false,
          label: step.label,
        });
        await sleep(430);
        if (flowRunIdRef.current !== runId) return;
        setActiveTargetId(targetMatch.resolvedId);
        setGhostCursor((prev) => ({ ...prev, clicking: true }));
        pulseTargetElement(targetMatch.el);
        committedCount = Math.max(committedCount, i + 1);
        await step.onCommit?.();
        await sleep(280);
        if (flowRunIdRef.current !== runId) return;
        setGhostCursor((prev) => ({ ...prev, clicking: false }));
      } else {
        setGhostCursor((prev) => ({ ...prev, label: step.label }));
        committedCount = Math.max(committedCount, i + 1);
        await step.onCommit?.();
        await sleep(step.dwellMs ?? 240);
      }

      setFlowSteps((prev) =>
        prev.map((s, idx) => ({ ...s, status: idx <= i ? 'done' : 'pending' }))
      );
    }

    if (pendingFlowCommitRef.current === flushRemaining) {
      pendingFlowCommitRef.current = null;
    }
    setActiveTargetId(null);
    setGhostCursor((prev) => ({ ...prev, visible: false, clicking: false }));
    window.setTimeout(() => {
      if (flowRunIdRef.current === runId) setFlowSteps([]);
    }, 3800);
  }, []);

  const handleMenuCartAction = useCallback(
    async (
      action: 'add' | 'inc' | 'dec' | 'remove' | 'replace' | 'clear',
      listingId?: number
    ) => {
      await flushAndStopActionFlow();
      let sid = usePrefsStore.getState().sessionId ?? sessionId;
      if (!sid) {
        const s = await createSession(language);
        sid = s.session_id;
        setSessionId(sid);
        usePrefsStore.getState().setSessionId(sid);
      }
      try {
        const res = await postMenuCartAction(
          {
            session_id: sid,
            action,
            listing_id: listingId,
            quantity: 1,
          },
          usePrefsStore.getState().authToken
        );
        setCartState(res.cart, undefined, false);
        setCartConflict(res.conflict);
        setPendingQuestionType(res.pending_question_type);
        setOrderId(null);
        logFrontendAction('cart', `menu_${action}`, {
          listingId,
          conflict: Boolean(res.conflict),
          cartCount: res.cart.length,
          totalRupees: res.grand_total_rupees,
        });
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Unable to update cart');
      }
    },
    [flushAndStopActionFlow, language, sessionId, setCartState]
  );

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  // 15-second silence handling when hands-free mic is listening with no speech
  useEffect(() => {
    if (!alwaysOnMic || voiceState !== 'listening' || interimTranscript) return;
    let closeTimer: ReturnType<typeof setTimeout> | null = null;
    const promptTimer = setTimeout(() => {
      if (alwaysOnMicRef.current && voiceStateRef.current === 'listening') {
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', text: 'Are you still there? Tap the mic anytime.' },
        ]);
        void speakReply('Are you still there?');
        closeTimer = setTimeout(() => {
          if (alwaysOnMicRef.current && voiceStateRef.current !== 'thinking') {
            handleStopControl();
          }
        }, 8000);
      }
    }, 15000);
    return () => {
      clearTimeout(promptTimer);
      if (closeTimer) clearTimeout(closeTimer);
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alwaysOnMic, voiceState, interimTranscript]);

  async function speakReply(text: string, rateOverride?: number, langOverride?: AppLanguage) {
    const clean = stripForTTS(text);
    if (mutedRef.current || !clean) {
      if (voiceStateRef.current === 'thinking' || voiceStateRef.current === 'speaking') {
        updateVoiceState(alwaysOnMicRef.current ? 'listening' : 'idle');
      }
      return;
    }

    const rate = rateOverride ?? speechRate;
    const activeLang = langOverride ?? language;
    stopTTS();
    stopRecognition();
    setInterimTranscript('');
    const mySession = ttsSessionRef.current;
    const controller = new AbortController();
    ttsAbortRef.current = controller;
    lastSpokenTextRef.current = clean;
    ttsStartedAtRef.current = Date.now();
    ttsEndedAtRef.current = 0;
    updateVoiceState('speaking');
    logFrontendAction('voice', 'tts_start', { lang: activeLang, chars: clean.length });

    const finishSpeaking = () => {
      if (ttsSafetyTimerRef.current) {
        clearTimeout(ttsSafetyTimerRef.current);
        ttsSafetyTimerRef.current = null;
      }
      if (ttsSessionRef.current === mySession && voiceStateRef.current === 'speaking') {
        ttsEndedAtRef.current = Date.now();
        logFrontendAction('voice', 'tts_end', { alwaysOnMic: alwaysOnMicRef.current });
        stopRecognition();
        setInterimTranscript('');
        if (alwaysOnMicRef.current) {
          updateVoiceState('listening');
          if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
          restartTimerRef.current = setTimeout(() => {
            if (alwaysOnMicRef.current && voiceStateRef.current === 'listening') {
              startRecognitionRef.current();
            }
          }, ASR_POST_SPEECH_COOLDOWN_MS);
        } else {
          updateVoiceState('idle');
        }
      }
    };

    const safetyMs = Math.max(3000, clean.length * 90 + 3000);
    ttsSafetyTimerRef.current = window.setTimeout(finishSpeaking, safetyMs);

    const blob = await speakWithSarvam(clean, activeLang, controller.signal);
    if (ttsSessionRef.current !== mySession || controller.signal.aborted) return;

    if (blob) {
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.playbackRate = rate;
      audioRef.current = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        finishSpeaking();
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        finishSpeaking();
      };
      audio.play().catch(() => finishSpeaking());
      return;
    }

    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(clean);
      utt.rate = rate;
      const voice = pickSpeechVoice(voicesRef.current, activeLang);
      if (voice) {
        utt.voice = voice;
        utt.lang = voice.lang;
      } else {
        utt.lang = activeLang;
      }
      utt.onend = finishSpeaking;
      utt.onerror = finishSpeaking;
      window.speechSynthesis.speak(utt);
    } else {
      finishSpeaking();
    }
  }

  // ── Voice helpers (ChatGPT-style always-open mic + VAD + barge-in) ─────────

  const triggerVoiceBargeIn = useCallback(() => {
    // Note: headphones give the best barge-in result by preventing speaker-to-mic echo.
    if (voiceStateRef.current === 'speaking' || voiceStateRef.current === 'thinking') {
      logFrontendAction('voice', 'vad_barge_in', { prevState: voiceStateRef.current });
      chatAbortRef.current?.abort();
      chatAbortRef.current = null;
      ttsEndedAtRef.current = 0;
      stopTTS();
      stopRecognition();
      setInterimTranscript('');
      updateVoiceState('listening');
      if (alwaysOnMicRef.current) {
        startRecognitionRef.current();
      }
    }
  }, [stopRecognition, stopTTS, updateVoiceState]);

  function handleStopControl() {
    alwaysOnMicRef.current = false;
    setAlwaysOnMic(false);
    chatAbortRef.current?.abort();
    chatAbortRef.current = null;
    stopTTS();
    stopRecognition();
    stopVadMonitor();
    updateVoiceState('idle');
  }

  function handleToggleMute() {
    const next = !mutedRef.current;
    mutedRef.current = next;
    setMuted(next);
    if (next) {
      stopTTS();
      if (voiceStateRef.current === 'speaking') {
        updateVoiceState(alwaysOnMicRef.current ? 'listening' : 'idle');
      }
    }
  }

  function handleUseMyLocation() {
    if (!('geolocation' in navigator)) {
      setLocationStatus('denied');
      setErrorMsg('Geolocation is unavailable in this browser. Please tap Hostel, Home, or Office.');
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
        setErrorMsg('Location access was denied or timed out. Please tap Hostel, Home, or Office instead.');
      },
      { timeout: 8000, maximumAge: 60000 }
    );
  }

  const startVadMonitor = useCallback(async () => {
    if (mediaStreamRef.current || !navigator.mediaDevices?.getUserMedia) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      if (!alwaysOnMicRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      mediaStreamRef.current = stream;
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);

      const data = new Float32Array(analyser.fftSize);
      let hotFrames = 0;

      vadIntervalRef.current = setInterval(() => {
        if (!alwaysOnMicRef.current) return;
        // Only barge-in via VAD when assistant is speaking (outside start guard)
        if (voiceStateRef.current !== 'speaking') {
          hotFrames = 0;
          return;
        }
        if (Date.now() - ttsStartedAtRef.current < VAD_BARGE_IN_START_GUARD_MS) {
          hotFrames = 0;
          return;
        }
        analyser.getFloatTimeDomainData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) {
          sum += data[i] * data[i];
        }
        const rms = Math.sqrt(sum / data.length);
        // Require stronger, sustained speech so room noise or speaker bleed won't interrupt
        if (rms > VAD_BARGE_IN_RMS_THRESHOLD) {
          hotFrames += 1;
          if (hotFrames >= VAD_BARGE_IN_SUSTAINED_FRAMES) {
            hotFrames = 0;
            triggerVoiceBargeIn();
          }
        } else {
          hotFrames = 0;
        }
      }, 60);
    } catch {
      // Fall back silently to SpeechRecognition-only barge-in if getUserMedia fails
    }
  }, [triggerVoiceBargeIn]);

  const startContinuousRecognition = useCallback(() => {
    if (!alwaysOnMicRef.current || voiceStateRef.current === 'speaking') return;
    const SR = getSpeechRecognitionCtor();
    if (!SR) {
      alwaysOnMicRef.current = false;
      setAlwaysOnMic(false);
      setErrorMsg('Voice recognition is unsupported in this browser. Please type your request below.');
      updateVoiceState('idle');
      return;
    }

    stopRecognition();
    const r = new SR();
    r.lang = language;
    r.interimResults = true;
    r.continuous = false;
    r.maxAlternatives = 5;
    recognitionRef.current = r;

    let handled = false;

    const scheduleRestart = (delayMs = 150) => {
      if (!alwaysOnMicRef.current) return;
      if (restartTimerRef.current) clearTimeout(restartTimerRef.current);
      restartTimerRef.current = setTimeout(() => {
        if (alwaysOnMicRef.current) {
          startContinuousRecognition();
        }
      }, delayMs);
    };

    let activeMediaRecorder: MediaRecorder | null = null;
    let ownsTempStream = false;
    const recordedChunks: BlobPart[] = [];
    const existingVadStream = mediaStreamRef.current;
    const hasLiveVadStream = Boolean(
      existingVadStream && existingVadStream.getAudioTracks().some((t) => t.readyState === 'live')
    );

    const attachRecorder = (stream: MediaStream, isTempStream: boolean) => {
      if (handled || voiceStateRef.current === 'speaking') {
        if (isTempStream) stream.getTracks().forEach((t) => t.stop());
        return;
      }
      ownsTempStream = isTempStream;
      const mr = new MediaRecorder(stream);
      activeMediaRecorder = mr;
      mr.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) recordedChunks.push(ev.data);
      };
      mr.start();
    };

    if (typeof MediaRecorder !== 'undefined') {
      if (hasLiveVadStream && existingVadStream) {
        attachRecorder(existingVadStream, false);
      } else if (navigator.mediaDevices?.getUserMedia) {
        navigator.mediaDevices
          .getUserMedia({ audio: true })
          .then((stream) => attachRecorder(stream, true))
          .catch(() => {
            /* MediaRecorder optional; SpeechRecognition continues */
          });
      }
    }

    const stopMediaRecorder = (): Promise<Blob | null> =>
      new Promise((resolve) => {
        const mr = activeMediaRecorder;
        if (!mr || mr.state === 'inactive') {
          resolve(null);
          return;
        }
        mr.onstop = () => {
          const blob =
            recordedChunks.length > 0
              ? new Blob(recordedChunks, { type: mr.mimeType || 'audio/webm' })
              : null;
          if (ownsTempStream) {
            mr.stream.getTracks().forEach((t) => t.stop());
          }
          activeMediaRecorder = null;
          recordedChunks.length = 0;
          resolve(blob);
        };
        try {
          mr.stop();
        } catch {
          resolve(null);
        }
      });

    const commitTranscript = async (
      raw: string,
      alternatives?: string[],
      confidences?: number[]
    ) => {
      if (handled) return;
      let cleaned = raw.trim();
      let finalAlts = alternatives;
      if (silenceTimerRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = null;
      }
      if (cleaned.length < 2) {
        await stopMediaRecorder();
        setInterimTranscript('');
        if (alwaysOnMicRef.current && voiceStateRef.current === 'listening') {
          scheduleRestart(120);
        } else {
          updateVoiceState('idle');
        }
        return;
      }
      handled = true;
      r.onresult = null;
      r.onerror = null;
      r.onend = null;
      try { r.stop(); } catch { /* ignore */ }
      recognitionRef.current = null;
      setInterimTranscript('');
      setInputValue('');

      // In local_whisper mode, send every utterance; otherwise only on low Chrome confidence (< 0.60)
      const topConf = confidences?.[0];
      const useLocalWhisper = usePrefsStore.getState().asrMode === 'local_whisper';
      const audioBlob = await stopMediaRecorder();
      lastAudioCaptureRef.current = {
        blob: audioBlob,
        alternatives: finalAlts ?? [cleaned],
        confidences: confidences ?? [],
      };
      const shouldCallServerAsr =
        Boolean(audioBlob) &&
        (useLocalWhisper || (topConf !== undefined && topConf > 0 && topConf < 0.6));
      if (audioBlob && shouldCallServerAsr) {
        const asrController = new AbortController();
        const timeoutId = window.setTimeout(() => asrController.abort(), 8000);
        try {
          const srv = await transcribeServerAsr(audioBlob, usePrefsStore.getState().sessionId ?? sessionId, language, {
            provider: useLocalWhisper ? 'local_whisper' : undefined,
            signal: asrController.signal,
          });
          setAsrFallbackNotice(null);
          if (srv.transcript.trim()) {
            cleaned = srv.transcript.trim();
            finalAlts = srv.alternatives.length > 0 ? srv.alternatives : [cleaned, ...(alternatives ?? [])];
          }
        } catch (err) {
          const timedOut = err instanceof DOMException && err.name === 'AbortError';
          const msg = err instanceof Error ? err.message : '';
          setAsrFallbackNotice(
            timedOut
              ? 'Local Whisper timed out (>8s) — using browser speech'
              : msg.includes('503')
              ? 'Server ASR unavailable (503) — using browser speech'
              : 'Local Whisper unavailable — using browser speech'
          );
        } finally {
          window.clearTimeout(timeoutId);
        }
      }

      logFrontendAction('voice', 'asr_commit', {
        text: cleaned,
        topConf: confidences?.[0] ?? null,
        alts: finalAlts?.length ?? 0,
      });
      void submitMessageRef.current(cleaned, 'agent', finalAlts, confidences);
      if (voiceStateRef.current !== 'speaking') {
        scheduleRestart(250);
      }
    };

    r.onresult = (e: SpeechRecognitionEvent) => {
      if (handled) return;
      // Ignore all recognition results while assistant is speaking or during post-speech echo cooldown
      if (voiceStateRef.current === 'speaking') return;
      if (ttsEndedAtRef.current > 0 && Date.now() - ttsEndedAtRef.current < ASR_POST_SPEECH_COOLDOWN_MS) {
        return;
      }

      const interim = Array.from(e.results).map((res) => res[0].transcript).join('');
      const lastRes = e.results[e.results.length - 1];
      const nBestAlts: string[] = [];
      const nBestConfs: number[] = [];
      if (lastRes) {
        const prefix = Array.from(e.results)
          .slice(0, -1)
          .map((res) => res[0].transcript.trim())
          .filter(Boolean)
          .join(' ');
        for (let k = 0; k < lastRes.length; k++) {
          const altText = lastRes[k]?.transcript?.trim();
          if (!altText) continue;
          const combined = prefix ? `${prefix} ${altText}` : altText;
          if (!nBestAlts.includes(combined)) {
            nBestAlts.push(combined);
            nBestConfs.push(typeof lastRes[k]?.confidence === 'number' ? lastRes[k].confidence : 0);
          }
        }
      }
      const normInterim = interim.trim().toLowerCase();
      const normSpoken = lastSpokenTextRef.current.trim().toLowerCase();
      if (normInterim && normSpoken && (normSpoken === normInterim || (normInterim.length > 6 && normSpoken.includes(normInterim)))) {
        return;
      }

      setInterimTranscript(interim);
      // Auto-send after ~1.2s of silence or immediately on final result
      if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
      const isFinal = e.results[e.results.length - 1]?.isFinal;
      if (isFinal) {
        void commitTranscript(interim, nBestAlts, nBestConfs);
      } else {
        silenceTimerRef.current = setTimeout(() => void commitTranscript(interim, nBestAlts, nBestConfs), 1200);
      }
    };

    r.onerror = (e: SpeechRecognitionErrorEvent) => {
      if (handled) return;
      handled = true;
      void stopMediaRecorder();
      stopRecognition();
      // In always-on mode, no-speech and aborted are normal idle pauses — silently keep listening
      if (alwaysOnMicRef.current && (e.error === 'no-speech' || e.error === 'aborted')) {
        scheduleRestart(180);
        return;
      }
      alwaysOnMicRef.current = false;
      setAlwaysOnMic(false);
      stopVadMonitor();
      updateVoiceState('idle');
      const errMap: Record<string, string> = {
        'not-allowed': 'Microphone permission was denied. Please allow mic access or type your request.',
        'no-speech': 'No speech detected. Tap the mic and try again, or type below.',
        network: 'Speech recognition network error. Check your connection or type below.',
        'audio-capture': 'No microphone found. Please connect a mic or type your request.',
      };
      setErrorMsg(errMap[e.error] ?? `Voice input error (${e.error || 'unknown'}). Please type your request.`);
    };

    r.onend = () => {
      if (!handled) {
        recognitionRef.current = null;
        if (alwaysOnMicRef.current) {
          scheduleRestart(150);
        } else if (voiceStateRef.current === 'listening') {
          updateVoiceState('idle');
        }
      }
    };

    try {
      r.start();
    } catch {
      if (alwaysOnMicRef.current) {
        scheduleRestart(300);
      } else {
        stopRecognition();
        updateVoiceState('idle');
        setErrorMsg('Could not start microphone. Please try again or type below.');
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language, stopRecognition, stopVadMonitor, updateVoiceState]);

  startRecognitionRef.current = startContinuousRecognition;

  function handleMicPress() {
    if (alwaysOnMicRef.current) {
      // Turn off always-open voice mode
      handleStopControl();
      return;
    }

    const SR = getSpeechRecognitionCtor();
    if (!SR) {
      setErrorMsg('Voice recognition is unsupported in this browser. Please type your request below.');
      return;
    }

    // Turn on always-open hands-free voice mode (ChatGPT Voice style)
    setErrorMsg(null);
    alwaysOnMicRef.current = true;
    setAlwaysOnMic(true);
    updateVoiceState('listening');
    void startVadMonitor();
    startContinuousRecognition();
  }

  // ── Live MCP helpers ────────────────────────────────────────────────────────

  async function loadMcpAddresses() {
    try {
      const res = await getSwiggyMcpAddresses(usePrefsStore.getState().sessionId ?? sessionId ?? 'default');
      const list = res.addresses ?? [];
      setMcpAddresses(list);
      const persistedAddr = usePrefsStore.getState().selectedAddressId;
      const defaultId = res.resolution?.defaultAddressId ?? '';
      const validAddr =
        (persistedAddr && list.some((a) => a.id === persistedAddr) ? persistedAddr : '') ||
        (list.some((a) => a.id === defaultId) ? defaultId : '');
      setSelectedAddressId(validAddr);
      setMcpAddressConfirmed(false);
      setShowMcpAddressPicker(list.length > 0 && !validAddr);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to load Swiggy addresses';
      if (msg.includes('401')) {
        setMcpConnected(false);
        setLiveMcpMode(false);
        setErrorMsg('Swiggy session expired — switched to simulated mode.');
      } else {
        setErrorMsg(msg);
      }
    }
  }

  async function handleSelectMcpAddress(addrId: string) {
    setErrorMsg(null);
    try {
      await selectSwiggyMcpAddress(addrId, usePrefsStore.getState().sessionId ?? sessionId ?? 'default');
      setSelectedAddressId(addrId);
      setMcpAddressConfirmed(false);
      setShowMcpAddressPicker(false);
      setLiveCheckoutReadBack(false);
      const chosen = mcpAddresses.find((a) => a.id === addrId);
      const label = chosen?.addressCategory || chosen?.addressTag || 'Saved';
      const notes: string[] = [];
      if (lastLiveQuery) {
        const refreshedSearch = await searchSwiggyMcpMenu(lastLiveQuery, addrId);
        const { within } = filterAndSortLiveItems(refreshedSearch.items ?? [], [lastLiveQuery], null);
        setLiveResults(within.length > 0 ? within : refreshedSearch.items ?? []);
        if ((refreshedSearch.items ?? []).length === 0) {
          notes.push('No items matched at the new address.');
        }
      }
      if ((liveCart?.items?.length ?? 0) > 0) {
        const oldPay = liveCart?.pricing?.to_pay;
        const cartRes = await getSwiggyMcpCart(addrId);
        setLiveCart(cartRes.data ?? null);
        const newPay = cartRes.data?.pricing?.to_pay;
        if (oldPay !== undefined && newPay !== undefined && oldPay !== newPay) {
          notes.push(`Cart total updated from ₹${oldPay} to ₹${newPay}.`);
        }
      }
      const msg = `Delivery address set to ${label}${chosen?.addressLine ? ` (${chosen.addressLine.slice(0, 38)})` : ''}.${notes.length ? ' ' + notes.join(' ') : ''}`;
      setMessages((prev) => [...prev, { role: 'assistant', text: msg }]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to select Swiggy address');
    }
  }

  async function handleConnectSwiggyMcp() {
    setErrorMsg(null);
    try {
      const { authorize_url } = await startSwiggyMcpAuth();
      window.open(authorize_url, 'swiggy-mcp-auth', 'width=520,height=720');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start Swiggy OAuth');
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

  async function handleClearLiveCart() {
    setErrorMsg(null);
    try {
      await flushSwiggyMcpCart();
      setLiveCart(null);
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Cleared your live Swiggy cart.' }]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to clear Swiggy cart');
    }
  }

  async function handleAddLiveItem(
    item: SwiggyMcpMenuItem,
    quantity = 1,
    absolute = false,
    replyLang?: AppLanguage
  ) {
    if (!selectedAddressId || !item.restaurant_id || !item.menu_item_id) {
      setErrorMsg('Missing Swiggy address, restaurant ID, or menu item ID.');
      return;
    }
    setErrorMsg(null);
    updateVoiceState('thinking');

    const existing = liveCart?.items?.find((c) => c.menu_item_id === item.menu_item_id);
    const targetQty = Math.min(10, Math.max(1, absolute ? quantity : (existing?.quantity ?? 0) + quantity));
    const capNote = (!absolute && (existing?.quantity ?? 0) + quantity > 10) ? ' (max 10 per item)' : '';

    const priceText = item.price !== undefined ? ` (₹${item.price})` : '';
    let spoke = false;
    try {
      const cartRes = await addSwiggyMcpCartItem({
        restaurantId: item.restaurant_id,
        restaurantName: item.restaurant_name ?? 'Swiggy Restaurant',
        addressId: selectedAddressId,
        menuItemId: item.menu_item_id,
        quantity: targetQty,
      });
      const updated = cartRes.data ?? null;
      setLiveCart(updated);
      const totalText = updated?.pricing?.to_pay !== undefined
        ? ` Cart total: ₹${updated.pricing.to_pay}.` : '';
      const lang = replyLang ?? language;
      const reply =
        lang === 'hi-IN'
          ? `${targetQty}× ${item.name} कार्ट में अपडेट हो गया${capNote}।${totalText} चेकआउट सिमुलेटेड है।`
          : lang === 'mr-IN'
          ? `${targetQty}× ${item.name} कार्टमध्ये अपडेट झाले${capNote}.${totalText} चेकआउट सिम्युलेटेड आहे.`
          : `Added ${targetQty}× ${item.name}${priceText} from ${item.restaurant_name ?? 'Swiggy'} to your cart${capNote}.${totalText} Checkout remains simulated.`;
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      spoke = true;
      void speakReply(reply, undefined, lang);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update Swiggy cart');
    } finally {
      if (!spoke && voiceStateRef.current === 'thinking') {
        updateVoiceState(alwaysOnMicRef.current ? 'listening' : 'idle');
      }
    }
  }

  async function submitMessage(
    text: string,
    source: 'agent' | 'manual',
    alternatives?: string[],
    altConfidences?: number[],
    skipAsrCorrection = false
  ) {
    const trimmed = text.trim();
    if (!trimmed) return;

    const isAgent = source === 'agent';
    const flowEnabled = isAgent && usePrefsStore.getState().showActionFlow;
    logFrontendAction('chat', 'submit', {
      source,
      mode,
      flowEnabled,
      text: trimmed,
      skipAsrCorrection,
    });

    // Cancel any in-flight chat request so a new utterance/action replaces the old one
    chatAbortRef.current?.abort();
    const controller = new AbortController();
    chatAbortRef.current = controller;

    if (!isAgent) {
      await flushAndStopActionFlow();
    }

    setErrorMsg(null);
    if (isAgent) {
      updateVoiceState('thinking');
      setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
      setInputValue('');
    }

    if (isAgent && mode === 'food_order' && !liveMcpMode) {
      ++flowRunIdRef.current;
      pendingFlowCommitRef.current = null;
      setAssistantExpanded(false);
      setCornerMessage(null);
      if (flowEnabled) {
        setFlowSteps([
          { id: 'heard', label: `Heard "${trimmed}"`, status: 'done' },
          { id: 'thinking', label: 'Understanding & checking menu...', status: 'active' },
        ]);
      } else {
        setFlowSteps([]);
      }
    }

    let spoke = false;
    try {
      const lowerCmd = trimmed.toLowerCase();

      // Local voice UX commands: repeat, slower, show breakdown
      if (/\b(say\s+that\s+again|repeat|pardon)\b/.test(lowerCmd)) {
        const lastText =
          lastSpokenTextRef.current ||
          messages.filter((m) => m.role === 'assistant').slice(-1)[0]?.text ||
          UI_STRINGS[language].welcome;
        setMessages((prev) => [...prev, { role: 'assistant', text: lastText }]);
        spoke = true;
        void speakReply(lastText);
        return;
      }

      if (/\b(slower|speak\s+slowly|slow\s+down)\b/.test(lowerCmd)) {
        setSpeechRate(0.75);
        const lastText =
          lastSpokenTextRef.current ||
          messages.filter((m) => m.role === 'assistant').slice(-1)[0]?.text ||
          UI_STRINGS[language].welcome;
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', text: `Speaking slower (0.75x): ${lastText}` },
        ]);
        spoke = true;
        void speakReply(lastText, 0.75);
        return;
      }

      if (/\b(show\s+(?:the\s+)?breakdown|price\s+breakdown)\b/.test(lowerCmd)) {
        setExpandedIdx(0);
        const reply = results.length
          ? 'Opened the price breakdown on screen.'
          : 'Ask for a dish first so I can show the price breakdown.';
        setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
        spoke = true;
        void speakReply(reply);
        return;
      }

      if (liveMcpMode) {
        if (!mcpConnected) {
          setErrorMsg('Please connect Swiggy MCP first using the OAuth button.');
          return;
        }

        const lower = trimmed.toLowerCase();
        const replyLang = detectLiveLanguage(trimmed, language);

        // 0a. Live checkout confirmation after explicit read-back
        if (
          liveCheckoutReadBack &&
          /\b(yes|yeah|yep|confirm|ok|okay|haan|ha|ho|hoy)\b|हाँ|होय|हो|जी/.test(lower)
        ) {
          setMcpAddressConfirmed(true);
          setLiveCheckoutReadBack(false);
          const reply =
            'Simulated demo order confirmed for your Swiggy cart preview (no real order or payment takes place).';
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          spoke = true;
          void speakReply(reply, undefined, replyLang);
          return;
        }

        // 0b. Match account address switching ("change address", "office", "दुसरा पत्ता")
        const addrMatch = await matchSwiggyMcpAddress({
          query: trimmed,
          sessionId: usePrefsStore.getState().sessionId ?? sessionId ?? 'default',
          lang: replyLang,
          lastQuery: lastLiveQuery || undefined,
          previousCart: liveCart,
        });
        if (addrMatch.handled) {
          if (addrMatch.selected_address?.id) {
            setSelectedAddressId(addrMatch.selected_address.id);
            setMcpAddressConfirmed(false);
            setLiveCheckoutReadBack(false);
          }
          if (addrMatch.show_account_chips) {
            setShowMcpAddressPicker(true);
          } else {
            setShowMcpAddressPicker(false);
          }
          if (addrMatch.updated_search?.items) {
            setLiveResults(addrMatch.updated_search.items);
          }
          if (addrMatch.updated_cart?.data) {
            setLiveCart(addrMatch.updated_cart.data);
          }
          const reply = addrMatch.response_text ?? 'Updated Swiggy address.';
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          setLatestTrace({
            trace_id: `mcp-${Date.now().toString(36)}`,
            heard_text: trimmed,
            corrected_text: trimmed,
            nbest: [{ text: trimmed, confidence: null }],
            asr_edits: [],
            path: 'rule_based',
            routed_intent: 'set_address',
            plan: { tool: 'set_address', args: { address_id: addrMatch.selected_address?.id } },
            tool_calls: [{ tool: 'set_address', tier: 'T2', decision: 'execute' }],
            policy_decision: 'live_mcp_address_match',
            confirmation: null,
            fallback_reason: null,
          });
          if (flowEnabled) {
            void runChoreography([
              { id: 'mcp-addr', label: 'Updating Swiggy MCP address', dwellMs: 220 },
            ]);
          }
          spoke = true;
          void speakReply(reply, undefined, replyLang);
          return;
        }

        if (!selectedAddressId) {
          setShowMcpAddressPicker(true);
          const noAddrMsg =
            mcpAddresses.length === 0
              ? 'No saved addresses found in your Swiggy account. Please add one in the Swiggy app.'
              : 'Please select one of your saved Swiggy account addresses above.';
          setMessages((prev) => [...prev, { role: 'assistant', text: noAddrMsg }]);
          spoke = true;
          void speakReply(noAddrMsg, undefined, replyLang);
          return;
        }

        // 0c. Explicit read-back on "confirm order" / "place order"
        if (/\b(confirm|place|checkout)\b.*\b(order)?\b|ऑर्डर कन्फर्म|ऑर्डर करा/.test(lower) && (liveCart?.items?.length ?? 0) > 0) {
          const selAddr = mcpAddresses.find((a) => a.id === selectedAddressId);
          const addrLabel = selAddr?.addressCategory || selAddr?.addressTag || 'Saved';
          const addrShort = (selAddr?.addressLine || '').slice(0, 36);
          const restName = liveCart?.restaurant?.name || 'Swiggy Restaurant';
          const itemsSummary = (liveCart?.items || []).map((it) => `${it.quantity}x ${it.name}`).join(', ');
          const toPay = liveCart?.pricing?.to_pay ?? '?';
          setLiveCheckoutReadBack(true);
          const addrPart = !mcpAddressConfirmed
            ? ` Deliver to ${addrLabel}${addrShort ? ` (${addrShort})` : ''}? Say yes, or say change address.`
            : ` Delivering to ${addrLabel}. Say yes to confirm.`;
          const readback = `Simulated demo checkout (no real order or payment takes place). ${restName}: ${itemsSummary}. Final amount: ₹${toPay}.${addrPart}`;
          setMessages((prev) => [...prev, { role: 'assistant', text: readback }]);
          setLatestTrace({
            trace_id: `mcp-${Date.now().toString(36)}`,
            heard_text: trimmed,
            corrected_text: trimmed,
            nbest: [{ text: trimmed, confidence: null }],
            asr_edits: [],
            path: 'rule_based',
            routed_intent: 'confirm_order',
            plan: { tool: 'place_order', args: { confirm: false } },
            tool_calls: [{ tool: 'place_order', tier: 'T2', decision: 'require_confirmation' }],
            policy_decision: 't2_demo_checkout_readback',
            confirmation: { restaurant: restName, items: itemsSummary, total: toPay },
            fallback_reason: null,
          });
          if (flowEnabled) {
            setAssistantExpanded(false);
            setFlowSteps([{ id: 'mcp-confirm', label: 'Awaiting T2 demo confirmation', status: 'done' }]);
            setCornerMessage(readback);
          }
          spoke = true;
          void speakReply(readback, undefined, replyLang);
          return;
        }

        // 1. Check clear cart command
        if (/\b(clear|empty|flush)\b.*\bcart\b/.test(lower)) {
          await handleClearLiveCart();
          return;
        }

        // 2. Check "add one more" / "एक और" / "आणखी एक" on live cart
        if (
          /\b(?:add\s+)?(?:one\s+more|another)\b/.test(lower) ||
          trimmed.includes('एक और') ||
          trimmed.includes('आणखी एक')
        ) {
          const lastCartItem = liveCart?.items?.[liveCart.items.length - 1];
          const matchedRes =
            (lastCartItem &&
              liveResults.find((r) => r.menu_item_id === lastCartItem.menu_item_id)) ||
            (lastCartItem && liveCart?.restaurant
              ? {
                  name: lastCartItem.name,
                  menu_item_id: lastCartItem.menu_item_id,
                  restaurant_id: liveCart.restaurant.id,
                  restaurant_name: liveCart.restaurant.name,
                }
              : liveResults[0]);
          if (matchedRes) {
            await handleAddLiveItem(matchedRes, 1, false, replyLang);
            spoke = true;
            return;
          }
        }

        // 3. Check ordinal / position selection from current live results
        const { index: ordIdx, quantity: ordQty } = extractLiveOrdinal(trimmed);
        if (ordIdx !== null && liveResults.length > 0) {
          const resolvedIdx = ordIdx === -1 ? Math.min(4, liveResults.length - 1) : ordIdx;
          if (liveResults[resolvedIdx]) {
            await handleAddLiveItem(liveResults[resolvedIdx], ordQty, false, replyLang);
            spoke = true;
            return;
          }
        }

        // 3b. Check "lowest price" / "cheapest" selection from current live results
        if (
          liveResults.length > 0 &&
          /\b(lowest|cheapest|least\s+price|sabse\s+sasta)\b/i.test(lower)
        ) {
          const priced = liveResults.filter((r) => typeof r.price === 'number' && r.price > 0);
          const cheapest =
            (priced.length > 0
              ? [...priced].sort((a, b) => (a.price ?? 999999) - (b.price ?? 999999))[0]
              : liveResults[0]);
          if (cheapest) {
            await handleAddLiveItem(cheapest, 1, false, replyLang);
            spoke = true;
            return;
          }
        }

        // 3c. Check "add it" / "to the cart" (including ASR "to the card")
        if (
          liveResults.length > 0 &&
          /\b(add\s+(?:it|this|that)|(?:in|to|into)\s+(?:the\s+|my\s+)?(?:cart|card))\b/i.test(lower) &&
          !extractLiveDishQuery(trimmed).query
        ) {
          await handleAddLiveItem(liveResults[0], 1, false, replyLang);
          spoke = true;
          return;
        }

        // 4. Match by restaurant or dish name from already-shown liveResults
        if (liveResults.length > 0 && lower.length >= 3) {
          const byName = liveResults
            .slice(0, 5)
            .find(
              (r) =>
                (r.restaurant_name && lower.includes(r.restaurant_name.toLowerCase())) ||
                (r.name && lower === r.name.toLowerCase())
            );
          if (byName) {
            await handleAddLiveItem(byName, 1, false, replyLang);
            spoke = true;
            return;
          }
        }

        // 5. Extract canonical dish query + budget (no raw numbers or Hindi/Marathi filler sent to Swiggy)
        const budget = extractLiveBudget(trimmed);
        const { query: queryToSearch, canonicalTerms, isVague } = extractLiveDishQuery(trimmed);

        // 6. Context retention: vague/gibberish ("food food") keeps existing liveResults
        if (isVague && liveResults.length > 0) {
          const header =
            replyLang === 'hi-IN'
              ? 'अभी भी ये विकल्प दिखा रहा हूँ। इनमें से एक चुनें, या कुछ नया बताएं:\n'
              : replyLang === 'mr-IN'
              ? 'अजूनही हेच पर्याय दाखवत आहे. यातील एक निवडा किंवा काहीतरी नवीन सांगा:\n'
              : 'Still showing these options. Pick one, or tell me something new:\n';
          const brief = liveResults
            .slice(0, 3)
            .map((item, idx) => `${idx + 1}. ${item.name} (${item.restaurant_name ?? 'Swiggy'}) — ₹${item.price ?? '?'}`)
            .join('\n');
          const reply = header + brief;
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          spoke = true;
          void speakReply(header.trim(), undefined, replyLang);
          return;
        }

        if (!queryToSearch) {
          const askDish =
            replyLang === 'hi-IN'
              ? 'आप क्या खाना चाहेंगे?'
              : replyLang === 'mr-IN'
              ? 'तुम्हाला काय खायचे आहे?'
              : 'What would you like to eat?';
          setMessages((prev) => [...prev, { role: 'assistant', text: askDish }]);
          spoke = true;
          void speakReply(askDish, undefined, replyLang);
          return;
        }

        // 7. Search live Swiggy menu, then filter by relevance + hard budget + sort by price & rating
        setLastLiveQuery(queryToSearch);
        const liveRes = await searchSwiggyMcpMenu(queryToSearch, selectedAddressId);
        if (controller.signal.aborted) return;

        const { within, nearestOver } = filterAndSortLiveItems(
          liveRes.items ?? [],
          canonicalTerms,
          budget
        );

        if (within.length === 0 && nearestOver.length > 0 && budget !== null) {
          setLiveResults(nearestOver);
          const nearest = nearestOver[0];
          const reply =
            replyLang === 'hi-IN'
              ? `₹${budget} के अंदर कुछ नहीं मिला; सबसे पास ${nearest.name} (${nearest.restaurant_name ?? 'Swiggy'}) ₹${nearest.price} का है। क्या इसे दिखाऊँ?`
              : replyLang === 'mr-IN'
              ? `₹${budget} च्या आत काही मिळाले नाही; सर्वात जवळचा ${nearest.name} (${nearest.restaurant_name ?? 'Swiggy'}) ₹${nearest.price} चा आहे. दाखवू का?`
              : `Under ₹${budget} I found nothing; nearest is ${nearest.name} at ₹${nearest.price}. Show it?`;
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          spoke = true;
          void speakReply(reply, undefined, replyLang);
          return;
        }

        setLiveResults(within);
        setLatestTrace({
          trace_id: `mcp-${Date.now().toString(36)}`,
          heard_text: trimmed,
          corrected_text: queryToSearch,
          nbest: [{ text: trimmed, confidence: null }],
          asr_edits: [],
          path: 'rule_based',
          routed_intent: 'search',
          plan: { tool: 'search_menu', args: { query: queryToSearch, budget } },
          tool_calls: [{ tool: 'search_menu', tier: 'T0', decision: 'execute' }],
          policy_decision: 'live_mcp_search',
          confirmation: null,
          fallback_reason: null,
        });
        if (flowEnabled && within.length > 0) {
          setAssistantExpanded(false);
          void runChoreography([
            { id: 'mcp-understand', label: `Swiggy MCP: "${queryToSearch}"`, dwellMs: 180 },
            { id: 'mcp-done', label: `Found ${within.length} live option${within.length === 1 ? '' : 's'}`, dwellMs: 220 },
          ]);
        }

        if (within.length === 0) {
          const reply =
            replyLang === 'hi-IN'
              ? `Swiggy पर "${queryToSearch}" के लिए कोई विकल्प नहीं मिला।`
              : replyLang === 'mr-IN'
              ? `Swiggy वर "${queryToSearch}" साठी कोणतेही पर्याय मिळाले नाहीत.`
              : `No live Swiggy menu items found for "${queryToSearch}".`;
          setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
          spoke = true;
          void speakReply(reply, undefined, replyLang);
          return;
        }

        const summaryLines = within.slice(0, 5).map((item, idx) => {
          const price = item.price !== undefined ? ` — ₹${item.price}` : '';
          const rest = item.restaurant_name ? ` (${item.restaurant_name})` : '';
          return `${idx + 1}. ${item.name}${rest}${price}`;
        });
        const reply =
          replyLang === 'hi-IN'
            ? `"${queryToSearch}" के लिए Swiggy विकल्प:\n${summaryLines.join('\n')}\nपहला, दूसरा बोलें या ADD TO LIVE CART पर क्लिक करें।`
            : replyLang === 'mr-IN'
            ? `"${queryToSearch}" साठी Swiggy पर्याय:\n${summaryLines.join('\n')}\nपहिला, दुसरा म्हणा किंवा ADD TO LIVE CART वर क्लिक करा.`
            : `Here are Swiggy options for "${queryToSearch}":\n${summaryLines.join('\n')}\nWhich one would you like to add? Say "first", "second", or click ADD TO LIVE CART.`;
        setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
        spoke = true;
        void speakReply(
          replyLang === 'hi-IN'
            ? `${queryToSearch} के ${within.length} विकल्प मिले हैं। कौन सा जोड़ें?`
            : replyLang === 'mr-IN'
            ? `${queryToSearch} साठी ${within.length} पर्याय मिळाले आहेत. कोणता जोडू?`
            : `Found ${within.length} options for ${queryToSearch}. Which one should I add?`,
          undefined,
          replyLang
        );
        return;
      }

      if (mode === 'dabba' && usePrefsStore.getState().user === null) {
        requireIdentity(() => {
          void submitMessage(trimmed, source);
        });
        return;
      }

      let sid = usePrefsStore.getState().sessionId ?? sessionId;
      if (!sid) {
        const s = await createSession(language);
        sid = s.session_id;
        setSessionId(sid);
        usePrefsStore.getState().setSessionId(sid);
      }

      const res = await sendChatTurn(
        sid,
        trimmed,
        downPlatform,
        userCoords,
        controller.signal,
        language,
        alternatives,
        altConfidences,
        skipAsrCorrection
      );
      if (controller.signal.aborted) return;

      if (res.trace) {
        setLatestTrace(res.trace);
      }
      logFrontendAction('chat', 'response', {
        source,
        traceId: res.trace?.trace_id ?? null,
        intent: res.trace?.routed_intent ?? null,
        cartCount: (res.cart ?? []).length,
        pendingConfirm: Boolean(res.pending_confirmation),
        orderPlaced: Boolean(res.order_placed),
      });
      setMessages((prev) => {
        const next = [...prev];
        if (
          res.corrected_text &&
          res.original_text &&
          res.corrected_text !== res.original_text
        ) {
          for (let i = next.length - 1; i >= 0; i--) {
            if (next[i].role === 'user') {
              next[i] = {
                ...next[i],
                text: res.corrected_text,
                originalText: res.original_text,
                edits: res.edits ?? [],
              };
              break;
            }
          }
        }
        return [...next, { role: 'assistant', text: res.response_text }];
      });

      if (import.meta.env.DEV && devRecordMode && lastAudioCaptureRef.current) {
        const cap = lastAudioCaptureRef.current;
        lastAudioCaptureRef.current = null;
        void logDevAudioSample({
          audioBlob: cap.blob,
          alternatives: cap.alternatives,
          confidences: cap.confidences,
          correctedText: res.corrected_text ?? trimmed,
          language,
          speakerId: devSpeakerId,
          noiseEnv: devNoiseEnv,
        }).catch(() => {});
      }
      if (res.mode === 'dabba') {
        if (usePrefsStore.getState().user !== null) {
          setMode('dabba');
        } else {
          requireIdentity(() => {
            setMode('dabba');
            void loadDabbaData(sid);
          });
        }
      } else if (res.mode === 'food_order') {
        setMode('food_order');
      }
      if (res.dabba_state) {
        setDabbaState({
          selectedPlanId: res.dabba_state.selected_plan_id ?? null,
          subscriptionId: res.dabba_state.subscription_id ?? null,
          creditsBalancePaise: res.dabba_state.credits_balance_paise ?? 0,
          mealsRemaining: res.dabba_state.meals_remaining ?? 0,
          dropPointId: res.dabba_state.drop_point_id ?? null,
          squadId: res.dabba_state.squad_id ?? null,
        });
        if (res.mode === 'dabba' && usePrefsStore.getState().user !== null) {
          void loadDabbaData(sid);
        }
      }
      const prevCartSnapshot = useCartStore.getState().cart;
      const prevResultsSnapshot = useCartStore.getState().results;
      const nextCart = res.cart ?? [];
      const nextResults = res.search_results ?? [];
      const prevResultsSig = prevResultsSnapshot.map((r) => `${r.listing_id}:${r.dish}:${r.restaurant}`).join('|');
      const nextResultsSig = nextResults.map((r) => `${r.listing_id}:${r.dish}:${r.restaurant}`).join('|');
      const resultsChanged = prevResultsSig !== nextResultsSig;
      const turnTool = res.trace?.plan?.tool ?? '';
      const turnIntent = res.trace?.routed_intent ?? '';
      const snapAddr = res.state_snapshot?.current_address;
      if (typeof snapAddr === 'string' && snapAddr.trim()) {
        setConfirmedAddress(snapAddr);
      }
      const pq = res.state_snapshot?.pending_question as
        | {
            type?: string;
            listing_id?: number;
            quantity?: number;
            current_restaurant?: string;
            new_item?: string;
            new_restaurant?: string;
          }
        | null
        | undefined;
      setPendingQuestionType(pq?.type ?? null);

      const addedOrUpdated = nextCart.find((nextItem) => {
        const prevItem = prevCartSnapshot.find((p) => p.listing_id === nextItem.listing_id);
        return !prevItem || nextItem.quantity > prevItem.quantity;
      });
      const isAddTurn =
        Boolean(addedOrUpdated) &&
        !pq &&
        !res.order_placed &&
        (!turnIntent || ['add_to_cart', 'select_result', 'add_more', 'double_qty'].includes(turnIntent) || ['add_item', 'update_quantity'].includes(turnTool));
      const isSearchTurn =
        nextResults.length > 0 &&
        !pq &&
        !res.pending_confirmation &&
        !res.order_placed &&
        (resultsChanged || ['search', 'vague_query'].includes(turnIntent) || turnTool === 'search_menu');
      const snapPreferVeg = res.state_snapshot?.prefer_veg;
      const snapBudgetPaise = res.state_snapshot?.budget_paise;
      const snapDish = res.state_snapshot?.current_dish;
      const isFoodMode = (res.mode ?? mode) === 'food_order' && !liveMcpMode;

      const commitTurnState = () => {
        setCartState(nextCart, nextResults, Boolean(res.pending_confirmation));
        if (res.pending_confirmation && nextCart.length > 0) {
          setCheckoutModalOpen(true);
        } else if (!res.pending_confirmation) {
          setCheckoutModalOpen(false);
        }
        if (res.order_placed && res.order_id) {
          setOrderId(res.order_id);
          setCheckoutModalOpen(false);
        }
      };

      if (!isAgent || !flowEnabled) {
        commitTurnState();
        const isReplaceCart = pq?.type === 'replace_cart';
        if (isReplaceCart && pq) {
          const conflictListingId = pq.listing_id ?? nextResults[0]?.listing_id;
          const conflictNewItem = pq.new_item ?? nextResults[0]?.dish ?? 'New item';
          const conflictNewRestaurant =
            pq.new_restaurant ?? nextResults[0]?.restaurant ?? 'another restaurant';
          const conflictCurrentRestaurant =
            pq.current_restaurant ?? prevCartSnapshot[0]?.restaurant_name ?? 'current restaurant';
          if (typeof conflictListingId === 'number') {
            setCartConflict({
              type: 'replace_cart',
              listing_id: conflictListingId,
              quantity: pq.quantity ?? 1,
              current_restaurant: conflictCurrentRestaurant,
              new_item: conflictNewItem,
              new_restaurant: conflictNewRestaurant,
            });
          }
        } else if (addedOrUpdated) {
          setCartConflict(null);
        }
        if (isAgent) {
          if (isFoodMode) {
            setAssistantExpanded(false);
          }
          spoke = true;
          void speakReply(res.response_text, undefined, res.lang);
        }
      } else if (isFoodMode && isAddTurn && addedOrUpdated) {
        setAssistantExpanded(false);
        setCartConflict(null);
        void runChoreography([
          { id: 'understand', label: 'Understanding request', dwellMs: 180 },
          {
            id: 'locate',
            label: `Finding ${addedOrUpdated.dish_name}`,
            targetId: `dish-card-${addedOrUpdated.listing_id}`,
            fallbackTargetId: `picked-card-${addedOrUpdated.listing_id}`,
            onCommit: () => {
              setMenuSearchQuery('');
              setMenuDietFilter('all');
              setMenuCuisineFilter('All');
              setMenuMaxBudgetFilter(null);
            },
          },
          {
            id: 'click-add',
            label: `Clicking + ADD (${addedOrUpdated.dish_name})`,
            targetId: `dish-add-${addedOrUpdated.listing_id}`,
            fallbackTargetId: `picked-add-${addedOrUpdated.listing_id}`,
            onCommit: commitTurnState,
          },
        ]);
        spoke = true;
        void speakReply(res.response_text, undefined, res.lang);
      } else if (isFoodMode && isSearchTurn) {
        setAssistantExpanded(false);
        const topResult = nextResults[0];
        const matchedCatalog = catalogItems.find(
          (c) =>
            c.dish.toLowerCase() === String(topResult?.dish ?? '').toLowerCase() &&
            c.restaurant.toLowerCase() === String(topResult?.restaurant ?? '').toLowerCase()
        );
        const targetFilterId =
          snapPreferVeg === true
            ? 'filter-veg'
            : typeof snapBudgetPaise === 'number' && snapBudgetPaise <= 15000
            ? 'filter-budget-150'
            : typeof snapBudgetPaise === 'number' && snapBudgetPaise <= 20000
            ? 'filter-budget-200'
            : typeof snapBudgetPaise === 'number' && snapBudgetPaise <= 30000
            ? 'filter-budget-300'
            : 'menu-search';

        void runChoreography([
          { id: 'understand', label: 'Understanding request', dwellMs: 180 },
          {
            id: 'filter',
            label: 'Filtering Swiggy menu',
            targetId: targetFilterId,
            onCommit: () => {
              if (snapPreferVeg === true) setMenuDietFilter('veg');
              if (typeof snapBudgetPaise === 'number' && snapBudgetPaise > 0) {
                setMenuMaxBudgetFilter(Math.round(snapBudgetPaise / 100));
              }
              if (typeof snapDish === 'string') setMenuSearchQuery(snapDish);
              commitTurnState();
            },
          },
          {
            id: 'highlight',
            label: `Top option: ${topResult?.dish ?? 'Menu'}`,
            targetId: matchedCatalog ? `dish-card-${matchedCatalog.listing_id}` : undefined,
            fallbackTargetId: 'menu-search',
          },
        ]);
        spoke = true;
        void speakReply(res.response_text, undefined, res.lang);
      } else if (
        isFoodMode &&
        res.pending_confirmation &&
        nextCart.length > 0 &&
        turnIntent !== 'set_address' &&
        turnTool !== 'set_address'
      ) {
        setAssistantExpanded(false);
        void runChoreography([
          { id: 'prep', label: 'Checking cart summary', dwellMs: 180 },
          {
            id: 'checkout',
            label: 'Opening demo checkout',
            targetId: 'cart-checkout-btn',
            onCommit: commitTurnState,
          },
        ]);
        spoke = true;
        void speakReply(res.response_text, undefined, res.lang);
      } else {
        commitTurnState();
        const isReplaceCart = pq?.type === 'replace_cart';
        if (isReplaceCart && pq) {
          const conflictListingId = pq.listing_id ?? nextResults[0]?.listing_id;
          const conflictNewItem = pq.new_item ?? nextResults[0]?.dish ?? 'New item';
          const conflictNewRestaurant =
            pq.new_restaurant ?? nextResults[0]?.restaurant ?? 'another restaurant';
          const conflictCurrentRestaurant =
            pq.current_restaurant ?? prevCartSnapshot[0]?.restaurant_name ?? 'current restaurant';
          if (typeof conflictListingId === 'number') {
            setCartConflict({
              type: 'replace_cart',
              listing_id: conflictListingId,
              quantity: pq.quantity ?? 1,
              current_restaurant: conflictCurrentRestaurant,
              new_item: conflictNewItem,
              new_restaurant: conflictNewRestaurant,
            });
          }
        }
        if (isFoodMode) {
          const replyRunId = ++flowRunIdRef.current;
          setAssistantExpanded(false);
          setFlowSteps([
            {
              id: 'reply',
              label: isReplaceCart ? 'Confirm Cart Change' : 'MealMate AI',
              status: 'done',
            },
          ]);
          setCornerMessage(res.response_text);
          if (!isReplaceCart) {
            window.setTimeout(() => {
              if (flowRunIdRef.current === replyRunId) {
                setFlowSteps([]);
                setCornerMessage(null);
              }
            }, 7000);
          }
        }
        spoke = true;
        void speakReply(res.response_text, undefined, res.lang);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }
      const msg = err instanceof Error ? err.message : 'Request failed';
      setErrorMsg(msg);
    } finally {
      if (chatAbortRef.current === controller) {
        chatAbortRef.current = null;
        if (!spoke && voiceStateRef.current === 'thinking') {
          updateVoiceState(alwaysOnMicRef.current ? 'listening' : 'idle');
        }
      }
    }
  }
  submitMessageRef.current = submitMessage;

  async function handleToggleDownPlatform(platform: 'swiggy') {
    const next = downPlatform === platform ? null : platform;
    setDownPlatform(next);
    const liveSid = usePrefsStore.getState().sessionId ?? sessionId;
    if (next && liveSid) {
      try {
        const res = await sendChatTurn(liveSid, '_noop_', next, userCoords);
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
      usePrefsStore.getState().setSessionId(s.session_id);
      const hint = getTimeGreetingHint(language);
      setMessages([
        {
          role: 'assistant',
          text: hint ? `${UI_STRINGS[language].welcome}\n${hint}` : UI_STRINGS[language].welcome,
        },
      ]);
      clearCartState();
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
    voiceState === 'thinking' ? (
      <Loader2 size={20} className="animate-spin" />
    ) : voiceState === 'speaking' ? (
      <Volume2 size={20} />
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
    <div className="min-h-[100dvh] bg-terracotta text-cream flex flex-col">
      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <header className="border-b border-cream/15">
        <div className="page-content flex flex-wrap items-center justify-between gap-3 py-3.5">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3 min-w-0">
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
            <DabbaModeToggle
              mode={mode}
              liveMcpMode={liveMcpMode}
              dabbaLiveMcpSupported={dabbaLiveMcpSupported}
              onChangeMode={(next) => setMode(next)}
              onRequireIdentity={requireIdentity}
              t={t}
            />
            <UserBadge
              onSignIn={() => {
                pendingDabbaActionRef.current = null;
                setIdentityModalOpen(true);
              }}
              onSignedOut={() => {
                setDabbaCheckoutOpen(false);
                void bootstrapNewSession(language);
              }}
              t={t}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            {/* Language switcher */}
            <div
              data-tour="language"
              className="flex items-center bg-cream/10 rounded-full p-1"
            >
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
              aria-label={muted ? t.unmuteVoice : t.muteVoice}
              className="w-11 h-11 rounded-full bg-cream/15 hover:bg-cream/25 flex items-center justify-center transition-colors"
            >
              {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>

            <button
              type="button"
              onClick={() => setSpeechRate(speechRate < 0.9 ? 1.0 : 0.75)}
              aria-label={speechRate < 0.9 ? t.normalSpeed : t.slowerSpeed}
              className={`px-3 h-11 rounded-full text-xs font-sans transition-colors ${
                speechRate < 0.9
                  ? 'bg-butter text-charcoal font-semibold'
                  : 'bg-cream/15 hover:bg-cream/25 text-cream'
              }`}
            >
              {speechRate < 0.9 ? '0.75x' : '1x'}
            </button>

            <button
              type="button"
              onClick={handleResetSession}
              aria-label={t.newSession}
              className="w-11 h-11 rounded-full bg-cream/15 hover:bg-cream/25 flex items-center justify-center transition-colors"
            >
              <RotateCcw size={16} />
            </button>

            <button
              type="button"
              onClick={() => setTourStep((prev) => (prev === null ? 0 : null))}
              aria-label={t.tourAria}
              className="inline-flex items-center gap-1.5 px-3.5 min-h-[44px] py-2 rounded-full bg-cream/15 hover:bg-cream/25 text-xs font-sans text-cream transition-colors"
            >
              <HelpCircle size={14} />
              <span>{t.tour}</span>
            </button>

            <button
              type="button"
              onClick={() => navigate('/')}
              className="flex items-center gap-1.5 text-xs font-sans uppercase tracking-widest text-cream/90 hover:text-cream transition-colors ml-2 min-h-[44px]"
            >
              <ArrowLeft size={14} />
              {t.backToMealmate}
            </button>
          </div>
        </div>

        {/* Slim status strip */}
        <div className="border-t border-cream/10 bg-chocolate/30">
          <div className="page-content py-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] font-sans uppercase tracking-wider text-cream/90">
            <div className="flex items-center gap-2">
              {(!backendOnline || llmProvider === 'none' || isDebugUiEnabled()) && (
                <span className="px-2.5 py-0.5 rounded-full bg-cream/10">
                  {backendOnline
                    ? llmProvider === 'none'
                      ? t.offlineMode
                      : `${t.aiModePrefix}: ${llmProvider}`
                    : t.backendDisconnected}
                </span>
              )}
              <span
                className={`px-2.5 py-0.5 rounded-full font-semibold ${
                  liveMcpMode ? 'bg-butter text-charcoal' : 'bg-cream/10 text-cream/90'
                }`}
              >
                {demoReplayMode ? 'Demo replay' : liveMcpMode ? 'Live Swiggy' : 'Simulated'}
              </span>
              {asrFallbackNotice && (
                <span className="px-2.5 py-0.5 rounded-full bg-butter/90 text-charcoal font-semibold">
                  {asrFallbackNotice}
                </span>
              )}
              <button
                type="button"
                role="switch"
                aria-checked={showActionFlow}
                onClick={toggleShowActionFlow}
                title={showActionFlow ? t.aiBubble.flowOnHint : t.aiBubble.flowOffHint}
                className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-semibold transition-colors ${
                  showActionFlow
                    ? 'bg-butter text-charcoal'
                    : 'bg-cream/10 text-cream/85 hover:bg-cream/20'
                }`}
              >
                {showActionFlow ? <Eye size={11} /> : <Zap size={11} />}
                <span>
                  {t.aiBubble.flowToggleLabel}:{' '}
                  {showActionFlow ? t.aiBubble.flowOn : t.aiBubble.flowOff}
                </span>
              </button>
            </div>
            <div className="lg:hidden flex items-center bg-cream/10 rounded-full p-0.5">
              <button
                type="button"
                onClick={() => setAssistantExpanded(true)}
                className="px-3 py-0.5 rounded-full text-[10px] font-semibold bg-butter text-charcoal"
              >
                {t.aiBubble.askAi}
              </button>
            </div>
          </div>
        </div>
      </header>

      <JudgeTraceDrawer trace={latestTrace} />

      {/* ── Main Storefront-First Workspace ─────────────────────────────────── */}
      <main className="flex-1 page-content py-6 sm:py-8 pb-36 md:pb-28 lg:pb-16 grid lg:grid-cols-12 gap-8 items-start">
        <div
          className={`flex flex-col gap-5 ${
            mode === 'food_order' && !liveMcpMode ? 'lg:col-span-8' : 'lg:col-span-12'
          }`}
        >
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/65 mb-1">
                {t.eyebrow}
              </p>
              <h1 className="font-serif text-3xl sm:text-4xl font-bold uppercase leading-tight">
                {t.headline}
              </h1>
            </div>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="bg-chocolate/80 border border-butter/50 text-cream rounded-xl px-4 py-3 text-xs font-sans"
            >
              {errorMsg}
            </div>
          )}

          {orderId !== null && (
            <div className="bg-cream text-charcoal rounded-2xl p-6 shadow-xl border-2 border-lettuce">
              <p className="text-xs font-sans font-semibold uppercase tracking-widest text-lettuce mb-1">
                {t.demoOrderPlaced}
              </p>
              <h2 className="font-serif text-3xl font-bold mb-2">{t.orderLabel} #{orderId}</h2>
              <p className="text-sm font-sans text-charcoal/75">
                {t.noRealOrderNote}
              </p>
            </div>
          )}

          {mode === 'food_order' && !liveMcpMode && (
            <StorefrontMenuGrid
              items={catalogItems}
              pickedForYou={pickedForYou}
              mealSlot={mealSlot}
              cuisines={catalogCuisines}
              loading={catalogLoading}
              cart={cart}
              searchQuery={menuSearchQuery}
              onSearchChange={setMenuSearchQuery}
              dietFilter={menuDietFilter}
              onDietChange={(d) => {
                setMenuDietFilter(d);
                if ((d === 'veg') !== vegOnly) {
                  toggleVegOnly();
                }
              }}
              jain={jain}
              onToggleJain={toggleJain}
              noOnionGarlic={noOnionGarlic}
              onToggleNoOnionGarlic={toggleNoOnionGarlic}
              spiceLevel={spiceLevel}
              onSpiceChange={setSpiceLevel}
              favoriteCuisines={favoriteCuisines}
              onToggleFavoriteCuisine={toggleFavoriteCuisine}
              cuisineFilter={menuCuisineFilter}
              onCuisineChange={setMenuCuisineFilter}
              maxBudgetFilter={menuMaxBudgetFilter}
              onMaxBudgetChange={setMenuMaxBudgetFilter}
              onAddItem={(item) => void handleMenuCartAction('add', item.listing_id)}
              onIncItem={(listingId) => void handleMenuCartAction('inc', listingId)}
              onDecItem={(listingId) => void handleMenuCartAction('dec', listingId)}
              onInspectBreakdown={(item) => {
                if (sessionId) {
                  void logFoodEvent(
                    {
                      session_id: sessionId,
                      event_type: 'view_breakdown',
                      listing_id: item.listing_id,
                      dish_name: item.dish,
                      cuisine: item.cuisine,
                      diet_type: item.diet_type,
                      price_paise: Math.round(item.grand_total * 100),
                    },
                    usePrefsStore.getState().authToken
                  ).catch(() => {});
                }
              }}
              cartConflict={cartConflict}
              onConfirmReplace={() => {
                if (cartConflict) {
                  void handleMenuCartAction('replace', cartConflict.listing_id);
                }
              }}
              onCancelReplace={() => setCartConflict(null)}
              activeTargetId={activeTargetId}
              t={t}
            />
          )}
        </div>

        {/* Morphing Center <-> Corner AI Assistant Bubble */}
        <MorphingAssistantBubble
          expanded={assistantExpanded}
          onExpand={() => setAssistantExpanded(true)}
          onDock={() => setAssistantExpanded(false)}
          voiceState={voiceState}
          alwaysOnMic={alwaysOnMic}
          onMicPress={handleMicPress}
          onStopControl={handleStopControl}
          showActionFlow={showActionFlow}
          onToggleShowActionFlow={toggleShowActionFlow}
          settingsOpen={assistantSettingsOpen}
          onToggleSettings={() => setAssistantSettingsOpen((v) => !v)}
          flowSteps={flowSteps}
          cornerMessage={cornerMessage}
          onDismissFlow={() => {
            flowRunIdRef.current += 1;
            setFlowSteps([]);
            setCornerMessage(null);
          }}
          micIcon={micIcon}
          micClass={micClass}
          micLabel={micLabel}
          t={t}
        >
        <section className="flex flex-col gap-3">
          {!assistantSettingsOpen ? (
            <>
              {/* Zero-scroll Voice Orb Stage (ChatGPT Voice / Gemini Live inspired) */}
              <div className="flex flex-col items-center justify-center gap-3 py-1">
                <VoiceOrb
                  voiceState={voiceState}
                  alwaysOnMic={alwaysOnMic}
                  onPress={handleMicPress}
                  onStop={handleStopControl}
                  ariaLabel={alwaysOnMic ? t.turnOffHandsFree : micLabel}
                />

                {/* Quick voice controls right beneath the orb */}
                <div className="flex items-center justify-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      const next = !muted;
                      setMuted(next);
                      mutedRef.current = next;
                      if (next) stopTTS();
                    }}
                    className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-sans border transition-colors ${
                      muted
                        ? 'bg-tomato/25 border-tomato/50 text-cream'
                        : 'bg-cream/10 border-cream/20 text-cream/85 hover:bg-cream/20'
                    }`}
                  >
                    {muted ? <VolumeX size={12} /> : <Volume2 size={12} />}
                    <span>{muted ? 'Voice muted' : 'Voice on'}</span>
                  </button>

                  {voiceState !== 'idle' && (
                    <button
                      type="button"
                      onClick={handleStopControl}
                      className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-sans font-semibold bg-butter text-charcoal hover:opacity-95 transition-opacity"
                    >
                      <span>{t.stop}</span>
                    </button>
                  )}
                </div>

                {/* Single-turn live caption card (no scrolling chat wall) */}
                <div
                  aria-live="polite"
                  className="w-full max-w-md min-h-[4.5rem] rounded-2xl bg-chocolate/35 border border-cream/15 px-4 py-3 flex flex-col items-center justify-center text-center gap-1.5"
                >
                  {(() => {
                    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
                    const lastAssistant = [...messages]
                      .reverse()
                      .find((m) => m.role === 'assistant');

                    if (voiceState === 'listening') {
                      return (
                        <p className="text-sm font-sans text-cream/95 line-clamp-2">
                          {interimTranscript
                            ? `“${interimTranscript}”`
                            : alwaysOnMic
                            ? t.micHandsFreeHint
                            : t.micListeningHint}
                        </p>
                      );
                    }

                    if (voiceState === 'thinking') {
                      return (
                        <>
                          {lastUser && (
                            <span className="inline-block max-w-full truncate px-3 py-0.5 rounded-full bg-cream/15 text-cream/85 text-[11px] font-sans">
                              “{lastUser.text}”
                            </span>
                          )}
                          <p className="text-sm font-sans text-butter italic">{t.thinking}</p>
                        </>
                      );
                    }

                    return (
                      <>
                        {lastUser && (
                          <div className="flex flex-col items-center gap-1 max-w-full">
                            <span className="inline-block max-w-full truncate px-3 py-0.5 rounded-full bg-cream/15 text-cream/80 text-[11px] font-sans">
                              “{lastUser.text}”
                            </span>
                            {lastUser.originalText && lastUser.originalText !== lastUser.text && (
                              <div className="inline-flex items-center gap-1.5 text-[10px] font-sans text-cream/65">
                                <span className="truncate max-w-[200px]">
                                  heard: “{lastUser.originalText}”
                                </span>
                                <button
                                  type="button"
                                  onClick={() =>
                                    void submitMessage(
                                      lastUser.originalText!,
                                      'manual',
                                      undefined,
                                      undefined,
                                      true
                                    )
                                  }
                                  className="underline text-butter hover:text-cream transition-colors"
                                >
                                  Undo
                                </button>
                              </div>
                            )}
                          </div>
                        )}
                        <p className="text-sm font-sans text-cream/95 leading-snug line-clamp-3">
                          {lastAssistant?.text ?? t.welcome}
                        </p>
                      </>
                    );
                  })()}
                </div>
              </div>

              {/* Compact input dock */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void submitMessage(inputValue, 'agent');
                }}
                className="flex items-center gap-2 bg-chocolate/40 border border-cream/20 rounded-full px-2.5 py-1.5"
              >
                <span
                  aria-label={t.speechLangAria}
                  className="text-[10px] font-sans uppercase tracking-wider px-2.5 py-1 rounded-full bg-cream/10 text-cream/85 border border-cream/20 flex-shrink-0"
                >
                  {language}
                </span>

                <input
                  ref={inputRef}
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  placeholder={t.placeholder}
                  aria-label={t.foodRequestAria}
                  className="flex-1 min-w-0 bg-transparent text-cream placeholder-cream/45 px-2 py-2 text-sm font-sans focus:outline-none"
                />

                <button
                  type="submit"
                  disabled={voiceState === 'thinking' || !inputValue.trim()}
                  className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-4 py-2.5 rounded-full hover:bg-butter disabled:opacity-45 transition-colors flex items-center gap-1.5 flex-shrink-0"
                >
                  <span>{t.send}</span>
                  <Send size={13} />
                </button>
              </form>

              {/* 3 quick suggestion chips */}
              <div
                className="flex flex-wrap items-center justify-center gap-2"
                role="list"
                aria-label={t.suggestionChipsAria}
              >
                {(mode === 'dabba' ? t.dabba.suggestions : t.suggestionChips)
                  .slice(0, 3)
                  .map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      role="listitem"
                      onClick={() => {
                        setInputValue(chip);
                        inputRef.current?.focus();
                      }}
                      className="px-3 py-1.5 rounded-full border border-cream/25 bg-cream/10 text-[11px] font-sans text-cream/90 hover:bg-cream/20 transition-colors"
                    >
                      {chip}
                    </button>
                  ))}
              </div>
            </>
          ) : (
            <div className="flex flex-col gap-3">
              {/* Geolocation & Address chips */}
              <div
                data-tour="location"
                className="flex flex-wrap items-center gap-2 text-xs font-sans rounded-xl p-1"
              >
                {liveMcpMode ? (
                  mcpConnected ? (
                    mcpAddresses.length === 0 ? (
                      <span className="text-xs text-butter">
                        No saved addresses in your Swiggy account — add one in the Swiggy app.
                      </span>
                    ) : !selectedAddressId || showMcpAddressPicker ? (
                      <>
                        {mcpAddresses.map((addr) => {
                          const label = addr.addressCategory || addr.addressTag || 'Saved';
                          const shortLine = addr.addressLine ? `${addr.addressLine.slice(0, 28)}...` : '';
                          return (
                            <button
                              key={addr.id}
                              type="button"
                              title={addr.addressLine}
                              onClick={() => void handleSelectMcpAddress(addr.id)}
                              className={`px-3 py-1.5 rounded-full border transition-colors text-left ${
                                selectedAddressId === addr.id
                                  ? 'border-butter bg-butter text-charcoal font-semibold'
                                  : 'border-cream/25 bg-chocolate/40 text-cream/85 hover:bg-cream/15'
                              }`}
                            >
                              {label}{shortLine ? ` · ${shortLine}` : ''}
                            </button>
                          );
                        })}
                      </>
                    ) : (
                      <>
                        {(() => {
                          const sel = mcpAddresses.find((a) => a.id === selectedAddressId);
                          const label = sel?.addressCategory || sel?.addressTag || 'Saved';
                          return (
                            <span className="px-3 py-1.5 rounded-full border border-butter bg-butter/25 text-cream font-semibold">
                              {label}{sel?.addressLine ? ` · ${sel.addressLine.slice(0, 28)}...` : ''}
                            </span>
                          );
                        })()}
                        <button
                          type="button"
                          onClick={() => setShowMcpAddressPicker(true)}
                          className="px-3 py-1.5 rounded-full border border-dashed border-cream/35 text-cream/80 hover:bg-cream/10 transition-colors"
                        >
                          Change address
                        </button>
                      </>
                    )
                  ) : (
                    <span className="text-xs text-cream/70">Connect Swiggy to load account addresses.</span>
                  )
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={handleUseMyLocation}
                      disabled={locationStatus === 'pending'}
                      className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full border transition-colors ${
                        locationStatus === 'granted'
                          ? 'bg-lettuce text-cream border-lettuce font-semibold'
                          : 'border-cream/35 bg-cream/10 text-cream hover:bg-cream/20'
                      }`}
                    >
                      <MapPin size={13} />
                      {locationStatus === 'pending'
                        ? t.locating
                        : locationStatus === 'granted'
                        ? t.locationActive
                        : t.useMyLocation}
                    </button>
                    {savedAddresses.map((addr) => (
                      <button
                        key={addr.label}
                        type="button"
                        title={addr.note || addr.label}
                        onClick={() => {
                          setUsualAddress(addr.label);
                          void submitMessage(addr.note ? `${addr.label}: ${addr.note}` : addr.label, 'manual');
                        }}
                        className={`px-3 py-1.5 rounded-full border transition-colors ${
                          (confirmedAddress ?? usualAddress) === addr.label
                            ? 'border-butter bg-butter/25 text-cream font-semibold'
                            : 'border-cream/25 bg-chocolate/40 text-cream/85 hover:bg-cream/15'
                        }`}
                      >
                        {addr.label}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => setShowMyAddresses((v) => !v)}
                      className="px-3 py-1.5 rounded-full border border-dashed border-cream/35 text-cream/80 hover:bg-cream/10 transition-colors"
                    >
                      {showMyAddresses ? t.closeAddresses : t.addAddressesBtn}
                    </button>
                  </>
                )}
              </div>

              {!liveMcpMode && showMyAddresses && (
                <div className="bg-chocolate/45 border border-cream/20 rounded-2xl p-3 flex flex-col gap-2 text-xs font-sans">
                  <p className="text-[10px] uppercase tracking-wider text-cream/70">
                    {t.myAddressesTitle}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      value={newAddrLabel}
                      onChange={(e) => setNewAddrLabel(e.target.value)}
                      placeholder={t.labelPlaceholder}
                      className="flex-1 min-w-[110px] bg-cream/10 border border-cream/25 rounded-full px-3 py-1.5 text-cream placeholder-cream/45 focus:outline-none"
                    />
                    <input
                      type="text"
                      value={newAddrNote}
                      onChange={(e) => setNewAddrNote(e.target.value)}
                      placeholder={t.notePlaceholder}
                      className="flex-1 min-w-[150px] bg-cream/10 border border-cream/25 rounded-full px-3 py-1.5 text-cream placeholder-cream/45 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (!newAddrLabel.trim()) return;
                        addSavedAddress(newAddrLabel, newAddrNote);
                        setNewAddrLabel('');
                        setNewAddrNote('');
                        setShowMyAddresses(false);
                      }}
                      className="px-4 py-1.5 rounded-full bg-butter text-charcoal font-semibold hover:opacity-90"
                    >
                      {t.save}
                    </button>
                  </div>
                </div>
              )}

              {/* Device-only dietary preferences */}
              <div className="flex flex-wrap items-center gap-2 text-[11px] font-sans">
                <span className="uppercase tracking-wider text-cream/60">{t.prefsLabel}</span>
                <button
                  type="button"
                  onClick={toggleVegOnly}
                  className={`px-2.5 py-1 rounded-full border transition-colors ${
                    vegOnly
                      ? 'bg-lettuce text-cream border-lettuce font-semibold'
                      : 'border-cream/25 text-cream/80 hover:bg-cream/10'
                  }`}
                >
                  {t.vegOnly}
                </button>
                <button
                  type="button"
                  onClick={toggleJain}
                  className={`px-2.5 py-1 rounded-full border transition-colors ${
                    jain
                      ? 'bg-lettuce text-cream border-lettuce font-semibold'
                      : 'border-cream/25 text-cream/80 hover:bg-cream/10'
                  }`}
                >
                  {t.jain}
                </button>
                <button
                  type="button"
                  onClick={toggleNoOnionGarlic}
                  className={`px-2.5 py-1 rounded-full border transition-colors ${
                    noOnionGarlic
                      ? 'bg-lettuce text-cream border-lettuce font-semibold'
                      : 'border-cream/25 text-cream/80 hover:bg-cream/10'
                  }`}
                >
                  {t.noOnionGarlic}
                </button>
              </div>

              {/* Speech Recogniser mode (Browser vs Local Whisper) */}
              <div className="bg-chocolate/35 border border-cream/15 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-sans uppercase tracking-wider text-cream/75">
                  Speech Recogniser
                </span>
                <div className="flex items-center bg-cream/10 rounded-full p-0.5 text-[11px] font-sans">
                  <button
                    type="button"
                    onClick={() => setAsrMode('browser')}
                    className={`px-3 py-1 rounded-full transition-colors ${
                      asrMode === 'browser'
                        ? 'bg-cream text-terracotta font-semibold'
                        : 'text-cream/80 hover:text-cream'
                    }`}
                  >
                    Browser
                  </button>
                  <button
                    type="button"
                    onClick={() => setAsrMode('local_whisper')}
                    className={`px-3 py-1 rounded-full transition-colors ${
                      asrMode === 'local_whisper'
                        ? 'bg-butter text-charcoal font-semibold'
                        : 'text-cream/80 hover:text-cream'
                    }`}
                  >
                    Local Whisper
                  </button>
                </div>
              </div>

              {/* Data source mode */}
              <div
                data-tour="datasource"
                className="bg-chocolate/35 border border-cream/15 rounded-2xl p-3 flex flex-col gap-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-sans uppercase tracking-wider text-cream/75">
                    {t.dataSource}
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
                      {t.simulated}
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
                      {t.liveSwiggyMcp}
                    </button>
                  </div>
                </div>

                {liveMcpMode && (
                  <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-cream/10 text-xs font-sans">
                    {mcpConnected ? (
                      <>
                        <span className="text-[10px] uppercase tracking-wider px-2.5 py-1 rounded-full bg-lettuce/90 text-cream font-semibold">
                          {t.swiggyConnected}
                        </span>
                        {mcpAddresses.length > 0 && (
                          <select
                            aria-label="Swiggy delivery address"
                            value={selectedAddressId}
                            onChange={(e) => {
                              if (e.target.value) void handleSelectMcpAddress(e.target.value);
                            }}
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
                          {t.disconnect}
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleConnectSwiggyMcp()}
                        className="bg-butter text-charcoal font-semibold text-xs uppercase tracking-wider px-4 py-1.5 rounded-full hover:opacity-90 transition-opacity"
                      >
                        {t.connectSwiggy}
                      </button>
                    )}
                    <span className="w-full text-[10px] text-cream/60">
                      {t.liveCheckoutNote}
                    </span>
                  </div>
                )}
              </div>

              {/* Demo platform outage toggle */}
              <div className="flex items-center gap-2 text-[11px] font-sans text-cream/70">
                <span className="uppercase tracking-wider">{t.demoOutage}</span>
                <button
                  type="button"
                  onClick={() => handleToggleDownPlatform('swiggy')}
                  className={`px-3 py-1 rounded-full border uppercase tracking-wider transition-colors ${
                    downPlatform === 'swiggy'
                      ? 'bg-butter text-charcoal border-butter font-semibold'
                      : 'border-cream/30 text-cream/80 hover:bg-cream/10'
                  }`}
                >
                  {downPlatform === 'swiggy' ? t.swiggyDown : t.swiggyUp}
                </button>
              </div>

              {/* Dev-only opt-in local audio recording & logging */}
              {import.meta.env.DEV && (
                <div className="bg-chocolate/40 border border-cream/20 rounded-2xl p-3 flex flex-col gap-2 text-[11px] font-sans">
                  <div className="flex items-center justify-between gap-2">
                    <span className="uppercase tracking-wider text-cream/80 font-semibold">
                      Dev: Record & Log Audio
                    </span>
                    <button
                      type="button"
                      onClick={() => setDevRecordMode((v) => !v)}
                      className={`px-3 py-1 rounded-full border uppercase tracking-wider transition-colors ${
                        devRecordMode
                          ? 'bg-lettuce text-cream border-lettuce font-semibold'
                          : 'border-cream/30 text-cream/80 hover:bg-cream/10'
                      }`}
                    >
                      {devRecordMode ? 'Recording ON' : 'OFF'}
                    </button>
                  </div>
                  <p className="text-[10px] text-cream/65 leading-snug">
                    Consent notice: Saves mic audio, N-best alternatives, and corrected text locally
                    in gitignored eval storage only. Never uploaded to third parties.
                  </p>
                  {devRecordMode && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={devSpeakerId}
                        onChange={(e) => setDevSpeakerId(e.target.value)}
                        placeholder="Speaker ID (e.g. spk_1)"
                        className="w-28 bg-cream/10 border border-cream/25 rounded-full px-2.5 py-1 text-cream text-[11px]"
                      />
                      <select
                        value={devNoiseEnv}
                        onChange={(e) =>
                          setDevNoiseEnv(e.target.value as 'quiet' | 'noisy' | 'speakerphone')
                        }
                        className="bg-cream/10 border border-cream/25 rounded-full px-2.5 py-1 text-cream text-[11px]"
                      >
                        <option value="quiet" className="bg-chocolate">Quiet</option>
                        <option value="noisy" className="bg-chocolate">Noisy</option>
                        <option value="speakerphone" className="bg-chocolate">Speakerphone</option>
                      </select>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>
        </MorphingAssistantBubble>

        {/* Right Sticky Column: AI Ranked Options / Cart / Dabba / Live MCP */}
        <section
          className={`flex flex-col gap-5 ${
            mode === 'food_order' && !liveMcpMode
              ? 'lg:col-span-4 lg:sticky lg:top-6'
              : 'lg:col-span-12'
          }`}
          aria-live="polite"
        >

          {/* Ranked search results (Dabba vs Live MCP vs Simulated) */}
          {mode === 'dabba' ? (
            <div className="flex flex-col gap-4">
              {dabbaLoadError && (
                <div
                  role="alert"
                  className="bg-chocolate/80 border border-butter/50 text-cream rounded-xl px-4 py-3 text-xs font-sans flex items-center justify-between gap-3"
                >
                  <span>{dabbaLoadError}</span>
                  <button
                    type="button"
                    onClick={() => void loadDabbaData(sessionId)}
                    className="px-3 py-1 rounded-full bg-butter text-charcoal font-semibold flex-shrink-0"
                  >
                    Retry
                  </button>
                </div>
              )}

              {dabbaLoading && dabbaPlans.length === 0 ? (
                <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading Campus Dabba">
                  <div className="bg-cream/90 rounded-2xl p-5 flex items-center justify-between gap-4 animate-pulse motion-reduce:animate-none">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-full bg-charcoal/15" />
                      <div className="flex flex-col gap-2">
                        <div className="h-3 w-28 rounded-full bg-charcoal/15" />
                        <div className="h-5 w-36 rounded-lg bg-charcoal/20" />
                      </div>
                    </div>
                    <div className="h-9 w-24 rounded-full bg-terracotta/25" />
                  </div>
                  {[0, 1].map((idx) => (
                    <div
                      key={idx}
                      className="bg-cream/90 rounded-2xl p-5 flex flex-col gap-3 animate-pulse motion-reduce:animate-none"
                    >
                      <div className="flex items-center justify-between gap-3">
                        <div className="h-4 w-36 rounded-full bg-charcoal/15" />
                        <div className="h-5 w-20 rounded-lg bg-charcoal/20" />
                      </div>
                      <div className="h-6 w-2/3 rounded-lg bg-charcoal/20" />
                      <div className="h-3.5 w-1/2 rounded-full bg-charcoal/12" />
                      <div className="h-10 w-full rounded-full bg-terracotta/25 mt-1" />
                    </div>
                  ))}
                </div>
              ) : null}
              <DabbaSubscriptionCard
                subscription={dabbaSubscription}
                plan={dabbaPlans.find((p) => p.id === dabbaSubscription?.plan_id)}
                dropPoint={dabbaDropPoints.find(
                  (d) => d.id === dabbaSubscription?.drop_point_id
                )}
                onTogglePause={() => {
                  requireIdentity(async () => {
                    if (!sessionId) return;
                    await pauseDabbaSubscription(sessionId);
                    await loadDabbaData(sessionId);
                  });
                }}
                t={t}
              />

              <DabbaCreditsWidget
                balancePaise={dabbaState.creditsBalancePaise}
                mealsRemaining={dabbaState.mealsRemaining}
                loading={dabbaBusy}
                onTopUp={() => {
                  requireIdentity(async () => {
                    if (!sessionId) return;
                    setDabbaBusy(true);
                    try {
                      await topupDabbaCredits(sessionId, 11000);
                      await loadDabbaData(sessionId);
                    } finally {
                      setDabbaBusy(false);
                    }
                  });
                }}
                t={t}
              />

              <div className="flex items-center gap-1.5 bg-cream/10 rounded-full p-1 text-xs font-sans">
                <button
                  type="button"
                  onClick={() => setDabbaTab('plans')}
                  className={`flex-1 py-1.5 px-3 rounded-full transition-colors ${
                    dabbaTab === 'plans'
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'text-cream/85 hover:text-cream'
                  }`}
                >
                  Plans
                </button>
                <button
                  type="button"
                  onClick={() => setDabbaTab('menu')}
                  className={`flex-1 py-1.5 px-3 rounded-full transition-colors ${
                    dabbaTab === 'menu'
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'text-cream/85 hover:text-cream'
                  }`}
                >
                  Weekly Menu
                </button>
                <button
                  type="button"
                  onClick={() => setDabbaTab('logistics')}
                  className={`flex-1 py-1.5 px-3 rounded-full transition-colors ${
                    dabbaTab === 'logistics'
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'text-cream/85 hover:text-cream'
                  }`}
                >
                  Drop &amp; Squad
                </button>
              </div>

              {dabbaTab === 'plans' &&
                (dabbaCheckoutOpen &&
                dabbaPlans.find((p) => p.id === dabbaState.selectedPlanId) ? (
                  <DabbaCheckoutSheet
                    plan={
                      dabbaPlans.find((p) => p.id === dabbaState.selectedPlanId)!
                    }
                    dropPoint={
                      dabbaDropPoints.find(
                        (d) => d.id === dabbaState.dropPointId
                      ) ??
                      dabbaDropPoints[0] ??
                      null
                    }
                    mealsRemaining={dabbaState.mealsRemaining}
                    submitting={dabbaBusy}
                    onBack={() => setDabbaCheckoutOpen(false)}
                    onConfirmSubscribe={() => {
                      requireIdentity(async () => {
                        if (!sessionId || !dabbaState.selectedPlanId) return;
                        const dpId =
                          dabbaState.dropPointId || dabbaDropPoints[0]?.id;
                        if (!dpId) return;
                        setDabbaBusy(true);
                        try {
                          await subscribeDabba({
                            session_id: sessionId,
                            plan_id: dabbaState.selectedPlanId,
                            drop_point_id: dpId,
                          });
                          setDabbaCheckoutOpen(false);
                          await loadDabbaData(sessionId);
                        } finally {
                          setDabbaBusy(false);
                        }
                      });
                    }}
                    t={t}
                  />
                ) : (
                  <DabbaPlanCards
                    plans={dabbaPlans}
                    selectedPlanId={dabbaState.selectedPlanId}
                    dropPoints={dabbaDropPoints}
                    selectedDropPointId={dabbaState.dropPointId}
                    onSelectPlan={(plan) => {
                      setDabbaState({ selectedPlanId: plan.id });
                      setDabbaCheckoutOpen(true);
                    }}
                    t={t}
                  />
                ))}

              {dabbaTab === 'menu' && (
                <DabbaMenuWeek
                  menu={dabbaMenu}
                  tallies={dabbaTallies}
                  userVotes={dabbaUserVotes}
                  onVote={(itemKey) => {
                    requireIdentity(async () => {
                      const planId =
                        dabbaState.selectedPlanId || dabbaPlans[0]?.id;
                      if (!sessionId || !planId) return;
                      const voteRes = await voteDabbaMenu({
                        session_id: sessionId,
                        plan_id: planId,
                        item_key: itemKey,
                      });
                      setDabbaTallies(voteRes.tallies);
                      setDabbaUserVotes(voteRes.user_votes ?? []);
                    });
                  }}
                  t={t}
                />
              )}

              {dabbaTab === 'logistics' && (
                <>
                  <DabbaDropPointPicker
                    dropPoints={dabbaDropPoints}
                    selectedDropPointId={dabbaState.dropPointId}
                    onSelect={(dpId) => {
                      requireIdentity(async () => {
                        setDabbaState({ dropPointId: dpId });
                        if (sessionId) {
                          await selectDabbaDropPoint(sessionId, dpId);
                          await loadDabbaData(sessionId);
                        }
                      });
                    }}
                    t={t}
                  />

                  <DabbaSquadPanel
                    squad={dabbaSquad}
                    onCreateSquad={() => {
                      requireIdentity(async () => {
                        const dpId =
                          dabbaState.dropPointId || dabbaDropPoints[0]?.id;
                        if (!sessionId || !dpId) return;
                        const sq = await createDabbaSquad(sessionId, dpId);
                        setDabbaSquad(sq);
                        setDabbaState({ squadId: sq.squad_id });
                      });
                    }}
                    onJoinSquad={(inviteCode) => {
                      requireIdentity(async () => {
                        if (!sessionId) return;
                        const sq = await joinDabbaSquad(sessionId, inviteCode);
                        setDabbaSquad(sq);
                        setDabbaState({ squadId: sq.squad_id });
                      });
                    }}
                    t={t}
                  />
                </>
              )}
            </div>
          ) : liveMcpMode ? (
            <>
              {/* Dedicated Live Swiggy Cart Tile */}
              <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 border-butter">
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div>
                    <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta">
                      YOUR SWIGGY CART (LIVE)
                    </p>
                    {selectedAddressId && (() => {
                      const sel = mcpAddresses.find((a) => a.id === selectedAddressId);
                      if (!sel) return null;
                      const label = sel.addressCategory || sel.addressTag || 'Saved';
                      const shortLine = sel.addressLine ? `${sel.addressLine.slice(0, 40)}${sel.addressLine.length > 40 ? '...' : ''}` : '';
                      return (
                        <p className="text-xs font-sans text-charcoal/75 mt-0.5">
                          Delivering to: <span className="font-semibold">{label}{shortLine ? `, ${shortLine}` : ''}</span>
                        </p>
                      );
                    })()}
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
                          <span className="font-sans font-semibold tabular-nums">₹{c.final_price}</span>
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
                        <span className="text-right font-sans font-semibold tabular-nums text-base text-charcoal pt-1">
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
                          <h3 className="font-sans text-lg font-semibold tracking-tight">{item.name}</h3>
                          <p className="text-xs font-sans text-charcoal/70">
                            {item.restaurant_name ?? 'Swiggy Restaurant'}
                            {item.rating ? ` · ★ ${item.rating}` : ''}
                          </p>
                        </div>
                        {item.price !== undefined && (
                          <p className="font-sans text-xl font-semibold tabular-nums flex-shrink-0">
                            ₹{item.price}
                          </p>
                        )}
                      </div>

                      <button
                        type="button"
                        disabled={voiceState === 'thinking' || !item.menu_item_id || !item.restaurant_id}
                        onClick={() => void handleAddLiveItem(item)}
                        className="mt-4 w-full bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate disabled:opacity-45 transition-colors"
                      >
                        ADD TO LIVE CART →
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-8 text-center flex flex-col items-center gap-4">
                  <div>
                    <p className="text-xs font-sans uppercase tracking-widest text-cream/60 mb-2">
                      LIVE SWIGGY MCP (SEARCH &amp; CART)
                    </p>
                    <p className="text-sm font-sans text-cream/80 max-w-xl mx-auto">
                      {mcpConnected && selectedAddressId
                        ? 'Live Swiggy MCP returns items by search query (no unfiltered catalog endpoint). Tap a quick search below or speak a dish.'
                        : 'Connect your Swiggy account via OAuth, pick a saved address, and search for a dish or say “add veg biryani in my cart”. Checkout remains simulated.'}
                    </p>
                  </div>
                  {mcpConnected && selectedAddressId && (
                    <div className="flex flex-wrap items-center justify-center gap-2">
                      {['Biryani', 'Chicken Biryani', 'Masala Dosa', 'Paneer', 'Burger', 'Pizza', 'Thali'].map(
                        (chip) => (
                          <button
                            key={chip}
                            type="button"
                            onClick={() => void submitMessageRef.current(chip, 'agent')}
                            className="px-4 py-2 rounded-full bg-butter text-charcoal text-xs font-sans font-semibold hover:opacity-90 transition-opacity"
                          >
                            {chip}
                          </button>
                        )
                      )}
                    </div>
                  )}
                </div>
              )}
            </>
          ) : results.length > 0 ? (
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-sans uppercase tracking-[0.2em] text-cream/75">
                  {t.swiggyOptionsTitle}
                </p>
                <div className="flex items-center gap-2">
                  {cart.length > 0 && (
                    <button
                      type="button"
                      onClick={() =>
                        document
                          .getElementById('mealmate-cart-section')
                          ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                      }
                      className="text-[10px] font-sans font-semibold uppercase tracking-wider bg-butter text-charcoal px-2.5 py-1 rounded-full hover:opacity-90 transition-opacity"
                    >
                      Cart ({cart.reduce((s, c) => s + c.quantity, 0)}) · ₹
                      {cart.reduce((s, c) => s + c.grand_total_rupees, 0).toFixed(0)} ↓
                    </button>
                  )}
                  <span className="text-[10px] font-sans uppercase tracking-wider bg-cream/15 px-2.5 py-1 rounded-full">
                    {results.length} {t.foundSuffix}
                  </span>
                </div>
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
                          {idx === 0 && results.length >= 2 && (
                            <span className="text-[10px] font-sans uppercase tracking-widest px-2 py-0.5 rounded-full bg-lettuce text-cream font-semibold">
                              {t.cheapest}
                            </span>
                          )}
                          <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/50">
                            {t.simulatedTag}
                          </span>
                        </div>
                        <h3 className="font-sans text-lg font-semibold tracking-tight">{item.dish}</h3>
                        <p className="text-xs font-sans text-charcoal/70">
                          {item.restaurant} · {item.delivery_time_minutes} {t.minUnit} · ★ {item.rating}
                          {typeof item.distance_km === 'number' && (
                            <span className="ml-2 text-terracotta font-medium">
                              · {item.distance_km.toFixed(1)} {t.kmAway}
                            </span>
                          )}
                        </p>
                      </div>

                      <div className="text-right flex-shrink-0">
                        <p className="font-sans text-xl font-semibold tabular-nums">₹{item.grand_total}</p>
                        <button
                          type="button"
                          onClick={() => setExpandedIdx(isExpanded ? null : idx)}
                          className="inline-flex items-center gap-1 text-[11px] font-sans text-terracotta hover:underline mt-1"
                        >
                          {t.breakdown}
                          {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="mt-4 pt-3 border-t border-charcoal/10 grid grid-cols-2 gap-y-1 text-xs font-sans text-charcoal/75">
                        <span>{t.foodLabel} ({item.quantity}×)</span>
                        <span className="text-right">₹{item.items_total}</span>
                        <span>{t.delivery}</span>
                        <span className="text-right">₹{item.delivery_fee}</span>
                        <span>{t.platformFee}</span>
                        <span className="text-right">₹{item.platform_fee}</span>
                        <span>{t.packaging}</span>
                        <span className="text-right">₹{item.packaging_fee}</span>
                        <span>{t.taxGst}</span>
                        <span className="text-right">₹{item.tax}</span>
                        <span>{t.discount}</span>
                        <span className="text-right text-lettuce">-₹{item.coupon_discount}</span>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={() => void submitMessage(['first', 'second', 'third'][idx] ?? 'first', 'manual')}
                      className="mt-4 w-full bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate transition-colors"
                    >
                      {t.selectOption} {idx + 1} →
                    </button>
                  </div>
                );
              })}
            </div>
          ) : null}

          {/* Quick Yes/Keep or Address-Confirm action buttons when pending_question is active */}
          {(pendingQuestionType === 'replace_cart' || pendingQuestionType === 'confirm_address') && (
            <div className="bg-chocolate/70 border border-butter/60 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs font-sans text-cream">
                {pendingQuestionType === 'replace_cart'
                  ? t.replaceCartPrompt
                  : t.confirmAddressPrompt}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void submitMessage('yes', 'manual')}
                  className="min-h-[44px] px-5 py-2 rounded-full bg-lettuce text-cream text-xs font-sans font-semibold uppercase tracking-wider hover:opacity-90"
                >
                  {t.yes}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    pendingQuestionType === 'replace_cart'
                      ? void submitMessage('keep', 'manual')
                      : setShowMyAddresses(true)
                  }
                  className="min-h-[44px] px-5 py-2 rounded-full border border-cream/35 text-cream text-xs font-sans font-semibold uppercase tracking-wider hover:bg-cream/10"
                >
                  {pendingQuestionType === 'replace_cart' ? t.keep : t.change}
                </button>
              </div>
            </div>
          )}

          {/* Cart + Always-visible PLACE DEMO ORDER */}
          {mode !== 'dabba' && !liveMcpMode && (
            <div id="mealmate-cart-section" className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg scroll-mt-4">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta">
                    {t.yourCart}
                  </p>
                  {confirmedAddress && (
                    <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                      {t.deliveringTo} <span className="font-semibold">{confirmedAddress}</span>{' '}
                      <button
                        type="button"
                        onClick={() => setShowMyAddresses(true)}
                        className="underline text-terracotta hover:opacity-80"
                      >
                        {t.changeLink}
                      </button>
                    </p>
                  )}
                </div>
                {cart.length > 0 && (
                  <button
                    type="button"
                    onClick={() => void submitMessage('undo', 'manual')}
                    className="text-[11px] font-sans uppercase tracking-wider text-terracotta hover:underline"
                  >
                    {t.undo}
                  </button>
                )}
              </div>

              {cart.length > 0 ? (() => {
                const groups = cart.reduce<
                  Array<{
                    restaurant: string;
                    items: typeof cart;
                    total: number;
                    count: number;
                  }>
                >((acc, item) => {
                  let g = acc.find((x) => x.restaurant === item.restaurant_name);
                  if (!g) {
                    g = { restaurant: item.restaurant_name, items: [], total: 0, count: 0 };
                    acc.push(g);
                  }
                  g.items.push(item);
                  g.total += item.grand_total_rupees;
                  g.count += item.quantity;
                  return acc;
                }, []);
                const isMultiRestaurant = groups.length > 1;

                return (
                  <div className="flex flex-col gap-3">
                    {isMultiRestaurant && (
                      <div className="flex flex-col gap-2">
                        <div className="flex items-center gap-2 overflow-x-auto pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
                          {groups.map((g) => (
                            <div
                              key={g.restaurant}
                              className="flex-shrink-0 inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-terracotta/45 bg-ivory text-charcoal text-[11px] font-sans"
                            >
                              <div className="leading-tight">
                                <p className="font-semibold max-w-[110px] truncate">{g.restaurant}</p>
                                <p className="text-[10px] text-charcoal/65 tabular-nums">
                                  {g.count} {g.count === 1 ? 'item' : 'items'} · ₹{g.total.toFixed(0)}
                                </p>
                              </div>
                              <span className="w-4 h-4 rounded-full bg-terracotta text-cream text-[10px] font-bold flex items-center justify-center">
                                ✓
                              </span>
                            </div>
                          ))}
                        </div>
                        <p className="text-[11px] font-sans text-terracotta font-medium">
                          Enjoy your food choices · Orders will be separately delivered
                        </p>
                      </div>
                    )}

                    {groups.map((g) => (
                      <div
                        key={g.restaurant}
                        className={
                          isMultiRestaurant
                            ? 'rounded-xl border border-charcoal/12 bg-ivory/80 p-3 flex flex-col gap-1.5'
                            : 'flex flex-col gap-2'
                        }
                      >
                        {isMultiRestaurant && (
                          <div className="flex items-center justify-between border-b border-charcoal/10 pb-1.5 mb-0.5">
                            <p className="text-xs font-sans font-bold text-charcoal truncate">
                              {g.restaurant}
                            </p>
                            <span className="text-[10px] font-sans text-charcoal/60 flex-shrink-0">
                              Separate delivery
                            </span>
                          </div>
                        )}
                        {g.items.map((c, i) => (
                          <div
                            key={`${c.listing_id}-${i}`}
                            className="flex items-center justify-between gap-2 text-sm font-sans py-1.5 border-b border-charcoal/10 last:border-none"
                          >
                            <div className="min-w-0 flex-1">
                              <p className="font-semibold truncate">
                                {c.quantity}× {c.dish_name}
                              </p>
                              <p className="text-xs text-charcoal/65 truncate">
                                {isMultiRestaurant ? c.platform : `${c.restaurant_name} · ${c.platform}`}
                              </p>
                            </div>
                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                aria-label={`Decrease ${c.dish_name} quantity`}
                                onClick={() => void handleMenuCartAction('dec', c.listing_id)}
                                className="w-8 h-8 rounded-full border border-charcoal/25 text-charcoal font-bold flex items-center justify-center hover:bg-charcoal/10"
                              >
                                −
                              </button>
                              <span className="w-5 text-center text-xs font-semibold">{c.quantity}</span>
                              <button
                                type="button"
                                aria-label={`Increase ${c.dish_name} quantity`}
                                disabled={c.quantity >= 10}
                                onClick={() => void handleMenuCartAction('inc', c.listing_id)}
                                className="w-8 h-8 rounded-full border border-charcoal/25 text-charcoal font-bold flex items-center justify-center hover:bg-charcoal/10 disabled:opacity-40"
                              >
                                +
                              </button>
                            </div>
                            <span className="font-sans font-semibold tabular-nums text-base ml-1">
                              ₹{c.grand_total_rupees}
                            </span>
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                );
              })() : (
                <p className="text-xs font-sans text-charcoal/60 py-2">
                  {t.addHint}
                </p>
              )}

              {/* Sticky desktop checkout footer inside cart panel */}
              <div className="sticky bottom-3 mt-4 pt-3 border-t border-charcoal/15 bg-cream">
                <div className="flex items-center justify-between text-sm font-sans mb-2.5">
                  <span className="text-charcoal/75">{t.total}</span>
                  <span className="font-sans font-semibold tabular-nums text-lg">
                    ₹{cart.reduce((sum, c) => sum + c.grand_total_rupees, 0).toFixed(0)}
                  </span>
                </div>
                <button
                  type="button"
                  data-agent-target="cart-checkout-btn"
                  disabled={cart.length === 0}
                  onClick={() => setCheckoutModalOpen(true)}
                  className={`w-full min-h-[44px] bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed transition-all ${
                    activeTargetId === 'cart-checkout-btn' ? 'ring-4 ring-butter scale-[1.02]' : ''
                  }`}
                >
                  {t.placeBtn}
                </button>
              </div>
            </div>
          )}
        </section>
      </main>

      {/* Mobile sticky bottom checkout bar (always reachable on 390px viewports) */}
      {!liveMcpMode && (
        <div className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-chocolate/95 backdrop-blur-md border-t border-cream/20 px-4 pt-2.5 pb-[max(0.625rem,env(safe-area-inset-bottom))] flex items-center justify-between gap-3">
          <div className="text-xs font-sans text-cream">
            <span className="font-semibold">
              {cart.reduce((sum, c) => sum + c.quantity, 0)} {t.itemsSuffix}
            </span>{' '}
            ·{' '}
            <span className="font-sans font-semibold tabular-nums text-sm">
              ₹{cart.reduce((sum, c) => sum + c.grand_total_rupees, 0).toFixed(0)}
            </span>
          </div>
          <button
            type="button"
            disabled={cart.length === 0}
            onClick={() => setCheckoutModalOpen(true)}
            className="min-h-[44px] px-5 bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest rounded-full hover:opacity-90 disabled:opacity-40"
          >
            {t.placeBtn}
          </button>
        </div>
      )}

      {/* Demo Order Confirmation Modal */}
      {checkoutModalOpen && cart.length > 0 && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={t.confirmBtn}
          className="fixed inset-0 z-50 bg-charcoal/70 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <div className="bg-cream text-charcoal rounded-2xl p-5 sm:p-6 max-w-md w-full max-h-[90dvh] overflow-y-auto shadow-2xl border-2 border-butter">
            <p className="text-[10px] font-sans uppercase tracking-widest text-terracotta font-semibold mb-1">
              {t.simulatedDemoCheckout}
            </p>
            <h2 className="font-sans text-xl font-semibold tracking-tight mb-3">
              {(() => {
                const uniqueRests = Array.from(new Set(cart.map((c) => c.restaurant_name)));
                return uniqueRests.length > 1
                  ? `${uniqueRests[0]} + ${uniqueRests.length - 1} more`
                  : uniqueRests[0];
              })()}
            </h2>
            <div className="flex flex-col gap-1.5 border-y border-charcoal/15 py-3 mb-3 text-sm font-sans">
              {cart.map((c, i) => (
                <div key={`${c.listing_id}-modal-${i}`} className="flex justify-between">
                  <span>
                    {c.quantity}× {c.dish_name}
                  </span>
                  <span className="font-semibold">₹{c.grand_total_rupees}</span>
                </div>
              ))}
            </div>
            <div className="text-xs font-sans text-charcoal/80 mb-3">
              <p className="font-semibold mb-1">
                {t.deliveringTo} {confirmedAddress || t.selectAddressBelow}
              </p>
              {!confirmedAddress && (
                <div className="flex flex-wrap gap-1.5 mt-1">
                  {savedAddresses.map((a) => (
                    <button
                      key={a.label}
                      type="button"
                      onClick={() => {
                        setConfirmedAddress(a.label);
                        setUsualAddress(a.label);
                        void submitMessage(a.label, 'manual');
                      }}
                      className="px-3 py-1 rounded-full border border-terracotta text-terracotta text-xs hover:bg-terracotta/10"
                    >
                      {a.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="flex items-center justify-between font-sans text-base font-semibold tabular-nums mb-2">
              <span>{t.total}</span>
              <span>₹{cart.reduce((sum, c) => sum + c.grand_total_rupees, 0).toFixed(0)}</span>
            </div>
            <p className="text-[11px] font-sans text-charcoal/65 mb-4">
              {t.noReal}
            </p>
            <div className="flex gap-3">
              <button
                type="button"
                disabled={!confirmedAddress}
                onClick={async () => {
                  if (!pendingConfirm) {
                    await submitMessage('confirm order', 'manual');
                  }
                  await submitMessage('yes, confirm', 'manual');
                  setCheckoutModalOpen(false);
                }}
                className="flex-1 min-h-[44px] bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest rounded-full hover:opacity-90 disabled:opacity-45"
              >
                {t.confirmBtn}
              </button>
              <button
                type="button"
                onClick={() => {
                  setCheckoutModalOpen(false);
                  void submitMessage('cancel', 'manual');
                }}
                className="min-h-[44px] px-5 border border-charcoal/25 text-charcoal font-sans text-xs font-semibold uppercase tracking-widest rounded-full hover:bg-charcoal/5"
              >
                {t.cancelBtn}
              </button>
            </div>
          </div>
        </div>
      )}

      <IdentityModal
        open={identityModalOpen}
        sessionId={sessionId}
        onClose={() => {
          setIdentityModalOpen(false);
          pendingDabbaActionRef.current = null;
        }}
        onClaimed={(toastMsg) => {
          setIdentityModalOpen(false);
          setIdentityToast(toastMsg);
          setTimeout(() => setIdentityToast(null), 5000);
          const pending = pendingDabbaActionRef.current;
          pendingDabbaActionRef.current = null;
          pending?.();
          if (sessionId) {
            void loadDabbaData(sessionId);
          }
        }}
        onGenericError={(msg) => {
          setIdentityToast(msg);
          setTimeout(() => setIdentityToast(null), 5000);
        }}
        t={t}
      />

      {identityToast && (
        <div
          role="status"
          className="fixed bottom-20 md:bottom-5 left-4 right-4 sm:left-auto sm:right-5 z-50 bg-charcoal text-cream text-xs font-sans px-4 py-3 rounded-xl shadow-xl border border-butter/40"
        >
          {identityToast}
        </div>
      )}

      <GhostCursorLayer cursor={ghostCursor} />

      <SpotlightTour
        steps={t.tourSteps}
        currentStep={tourStep}
        onStepChange={(step) => setTourStep(step)}
        onClose={closeTour}
      />

      <footer className="px-6 py-4 text-center border-t border-cream/10">
        <p className="text-xs font-sans text-cream/55">
          {t.footerDisclaimer}
        </p>
      </footer>
    </div>
  );
}
