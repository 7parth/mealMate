import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Header from '../components/Header';
import ScrollDots from '../components/ScrollDots';
import SectionIndicator from '../components/SectionIndicator';
import ScrollProgress from '../components/ScrollProgress';
import BurgerComposition from '../components/burger/BurgerComposition';
import ComparisonCard from '../components/ComparisonCard';

gsap.registerPlugin(ScrollTrigger);

const SECTIONS = [
  { id: 'ask',          label: 'THE ASK',          num: '01' },
  { id: 'intelligence', label: 'THE INTELLIGENCE',  num: '02' },
  { id: 'best-choice',  label: 'THE BEST CHOICE',   num: '03' },
  { id: 'final',        label: 'YOUR MEALMATE',     num: '04' },
];

export default function LandingPage() {
  const navigate     = useNavigate();
  const landingRef   = useRef<HTMLDivElement>(null);
  const [activeSection, setActiveSection] = useState(0);
  const [bgIsLight,     setBgIsLight]     = useState(false);

  /* ── GSAP animation ───────────────────────────────────────────── */
  useEffect(() => {
    const ctx = gsap.context(() => {

      // ── Entrance animation ────────────────────────────────────
      const entranceTl = gsap.timeline({ delay: 0.1 });
      entranceTl
        .fromTo('.hero-eyebrow',   { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.6, ease: 'power3.out' })
        .fromTo('.hero-headline',  { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.8, ease: 'power3.out' }, '-=0.3')
        .fromTo('.hero-subtext',   { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.6, ease: 'power3.out' }, '-=0.4')
        .fromTo('.hero-cta',       { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.5, ease: 'power3.out' }, '-=0.3')
        .fromTo('.burger-layer',
          { opacity: 0, y: 30, scale: 0.92 },
          { opacity: 1, y: 0,  scale: 1,   duration: 1.0, stagger: 0.06, ease: 'power3.out' },
          '-=0.6'
        );

      // ── Background transition: terracotta → cream ───────────
      ScrollTrigger.create({
        trigger: '#section-intelligence',
        start: 'top 60%',
        end: 'top 20%',
        onEnter:      () => { document.body.classList.add('bg-light');    setBgIsLight(true);  },
        onLeaveBack:  () => { document.body.classList.remove('bg-light'); setBgIsLight(false); },
      });
      ScrollTrigger.create({
        trigger: '#section-final',
        start: 'top 60%',
        end: 'top 20%',
        onEnter:      () => { document.body.classList.remove('bg-light'); setBgIsLight(false); },
        onLeaveBack:  () => { document.body.classList.add('bg-light');    setBgIsLight(true);  },
      });

      // ── Active section tracking ───────────────────────────────
      SECTIONS.forEach((s, i) => {
        ScrollTrigger.create({
          trigger: `#section-${s.id}`,
          start: 'top 50%',
          end: 'bottom 50%',
          onEnter:     () => setActiveSection(i),
          onEnterBack: () => setActiveSection(i),
        });
      });

      // ── Responsive animation with matchMedia ─────────────────
      const mm = gsap.matchMedia();

      mm.add('(prefers-reduced-motion: reduce)', () => {
        // Skip separation animations for reduced-motion users
      });

      mm.add('(prefers-reduced-motion: no-preference)', () => {

        // ── Section 2: Burger separation ─────────────────────
        const sep = gsap.timeline({
          scrollTrigger: {
            trigger: '#section-intelligence',
            start: 'top top',
            end: 'bottom bottom',
            scrub: 1.5,
            invalidateOnRefresh: true,
          },
        });

        sep
          .to('.b-top-bun',  { y: -200, rotation: -4,  x: 0,   ease: 'none' }, 0)
          .to('.b-sauce',    { y: -130, rotation:  3,  x: 18,  ease: 'none' }, 0)
          .to('.b-lettuce',  { y:  -80, rotation: -6,  x: -20, ease: 'none' }, 0)
          .to('.b-tomato',   { y:  -30, rotation:  7,  x: 40,  ease: 'none' }, 0)
          .to('.b-pickles',  { y:   20, rotation: -8,  x: -44, ease: 'none' }, 0)
          .to('.b-onions',   { y:   65, rotation:  5,  x: 32,  ease: 'none' }, 0)
          .to('.b-cheese',   { y:  110, rotation: -3,  x:  8,  ease: 'none' }, 0)
          .to('.b-patty1',   { y:  155, rotation:  2,  x: -12, ease: 'none' }, 0)
          .to('.b-patty2',   { y:  205, rotation: -2,  x: 15,  ease: 'none' }, 0)
          .to('.b-bot-bun',  { y:  270, rotation:  3,  x:  0,  ease: 'none' }, 0)
          // ingredient labels fade in mid-scroll
          .fromTo('.ing-labels', { opacity: 0 }, { opacity: 1, duration: 0.3 }, 0.3)
          .to('.ing-labels',     { opacity: 0 },                                 0.85);

        // ── Section 3: Burger reassembly ──────────────────────
        const asm = gsap.timeline({
          scrollTrigger: {
            trigger: '#section-best-choice',
            start: 'top 80%',
            end: 'top 10%',
            scrub: 1.2,
            invalidateOnRefresh: true,
          },
        });

        asm
          .to('.b-bot-bun',  { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0)
          .to('.b-patty2',   { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.05)
          .to('.b-patty1',   { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.1)
          .to('.b-cheese',   { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.15)
          .to('.b-onions',   { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.2)
          .to('.b-pickles',  { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.22)
          .to('.b-tomato',   { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.25)
          .to('.b-lettuce',  { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.28)
          .to('.b-sauce',    { y: 0, x: 0, rotation: 0, ease: 'power2.out' }, 0.32)
          .to('.b-top-bun',  { y: 0, x: 0, rotation: 0, ease: 'back.out(1.3)' }, 0.4)
          // comparison card appears when burger is together
          .fromTo('.comparison-card', { opacity: 0, scale: 0.9 }, { opacity: 1, scale: 1, duration: 0.4 }, 0.7);

        // Mobile: smaller separation distances
        mm.add('(max-width: 767px)', () => {
          sep.clear();
          sep
            .to('.b-top-bun', { y: -100, rotation: -3, ease: 'none' }, 0)
            .to('.b-sauce',   { y:  -65, rotation:  2, ease: 'none' }, 0)
            .to('.b-lettuce', { y:  -40, rotation: -4, ease: 'none' }, 0)
            .to('.b-tomato',  { y:  -15, rotation:  4, ease: 'none' }, 0)
            .to('.b-pickles', { y:   10, rotation: -4, ease: 'none' }, 0)
            .to('.b-onions',  { y:   30, rotation:  3, ease: 'none' }, 0)
            .to('.b-cheese',  { y:   55, rotation: -2, ease: 'none' }, 0)
            .to('.b-patty1',  { y:   75, rotation:  1, ease: 'none' }, 0)
            .to('.b-patty2',  { y:  100, rotation: -1, ease: 'none' }, 0)
            .to('.b-bot-bun', { y:  130, rotation:  2, ease: 'none' }, 0);
        });
      });

    }, landingRef);

    return () => ctx.revert();
  }, []);

  return (
    <div ref={landingRef} className="landing-page relative overflow-x-hidden">
      <Header bgIsLight={bgIsLight} activeSection={activeSection} />
      <SectionIndicator section={SECTIONS[activeSection]} />
      <ScrollDots sections={SECTIONS} activeSection={activeSection} />
      <ScrollProgress />

      {/* ═══════════════════════════════════════════════════════════
          TWO-COLUMN STICKY LAYOUT
          Left  → content scrolls normally
          Right → burger stage stays sticky throughout sections 1-3
      ══════════════════════════════════════════════════════════════ */}
      <div className="page-columns md:grid md:grid-cols-2">

        {/* ── LEFT: Scrolling content ── */}
        <div className="content-column">

          {/* SECTION 1 — THE ASK */}
          <section
            id="section-ask"
            className="section-ask min-h-screen flex flex-col justify-center px-8 md:px-14 pt-28 pb-16 bg-terracotta"
          >
            <p className="hero-eyebrow text-xs font-sans uppercase tracking-[0.22em] text-cream/60 mb-6">
              01. The Ask
            </p>
            <h1 className="hero-headline font-serif text-5xl md:text-6xl lg:text-7xl font-bold text-cream leading-[1.05] uppercase mb-6">
              Say what<br />you're hungry<br />for.
            </h1>
            <p className="hero-subtext font-sans text-sm text-cream/75 max-w-xs leading-relaxed mb-10">
              Speak in Marathi, Hindi, or English. Tell us what you want, how much
              you want to spend, and we'll find the best option.
            </p>
            <button
              className="hero-cta inline-flex items-center gap-3 self-start
                         bg-cream text-terracotta font-sans text-xs font-semibold
                         uppercase tracking-widest px-7 py-4 rounded-full
                         hover:bg-butter transition-colors group"
              onClick={() => navigate('/assistant')}
            >
              Ask MealMate
              <span className="transition-transform group-hover:translate-x-1">→</span>
            </button>

            {/* Mobile burger (shown below text on mobile) */}
            <div className="md:hidden mt-14 flex justify-center">
              <div className="scale-75 origin-top">
                <BurgerComposition />
              </div>
            </div>
          </section>

          {/* SECTION 2 — THE INTELLIGENCE (tall for scroll room) */}
          <section
            id="section-intelligence"
            className="section-intelligence bg-cream text-charcoal"
            style={{ minHeight: '300vh' }}
          >
            <div className="sticky top-0 h-screen flex flex-col justify-center px-8 md:px-14 py-24 pointer-events-none">
              <p className="text-xs font-sans uppercase tracking-[0.22em] text-charcoal/40 mb-6">
                02. The Intelligence
              </p>
              <h2 className="font-serif text-5xl md:text-6xl font-bold text-charcoal leading-[1.05] uppercase mb-6">
                Every craving<br />has a context.
              </h2>
              <p className="font-sans text-sm text-charcoal/65 max-w-xs leading-relaxed mb-10">
                MealMate understands language, budget, dietary preferences,
                delivery platforms, and the people you're ordering for.
              </p>
              {/* Context chips */}
              <div className="flex flex-wrap gap-2 pointer-events-auto">
                {['YOUR LANGUAGE','YOUR BUDGET','YOUR CRAVING','YOUR DIET','YOUR GROUP SIZE','DELIVERY'].map(t => (
                  <span key={t} className="text-[10px] font-sans tracking-widest border border-charcoal/20
                                           text-charcoal/50 px-3 py-1.5 rounded-full">{t}</span>
                ))}
              </div>
            </div>
          </section>

          {/* SECTION 3 — THE BEST CHOICE */}
          <section
            id="section-best-choice"
            className="section-best-choice bg-cream text-charcoal min-h-screen
                       flex flex-col justify-center px-8 md:px-14 py-24"
          >
            <p className="text-xs font-sans uppercase tracking-[0.22em] text-charcoal/40 mb-6">
              03. The Best Choice
            </p>
            <h2 className="font-serif text-5xl md:text-6xl font-bold text-charcoal leading-[1.05] uppercase mb-6">
              One craving.<br />The better<br />option.
            </h2>
            <p className="font-sans text-sm text-charcoal/65 max-w-xs leading-relaxed">
              MealMate compares the final price across delivery platforms before you decide.
            </p>
          </section>

          {/* SECTION 4 — YOUR MEALMATE */}
          <section
            id="section-final"
            className="section-final bg-chocolate text-cream min-h-screen
                       flex flex-col justify-center px-8 md:px-14 py-24"
          >
            <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/40 mb-6">
              04. Your MealMate
            </p>
            <h2 className="font-serif text-5xl md:text-6xl font-bold text-cream leading-[1.05] uppercase mb-6">
              Your table<br />is waiting.
            </h2>
            <p className="font-sans text-sm text-cream/65 max-w-xs leading-relaxed mb-10">
              Tell MealMate what you're hungry for. We'll help you find
              the right meal at the right price.
            </p>
            <div className="flex flex-col sm:flex-row gap-4">
              <button
                onClick={() => navigate('/assistant')}
                className="inline-flex items-center gap-3 self-start
                           bg-cream text-chocolate font-sans text-xs font-semibold
                           uppercase tracking-widest px-7 py-4 rounded-full
                           hover:bg-butter transition-colors group"
              >
                Start Ordering
                <span className="transition-transform group-hover:translate-x-1">→</span>
              </button>
              <button
                onClick={() => document.getElementById('section-intelligence')?.scrollIntoView({ behavior: 'smooth' })}
                className="inline-flex items-center gap-3 self-start
                           border border-cream/40 text-cream/80 font-sans text-xs font-semibold
                           uppercase tracking-widest px-7 py-4 rounded-full
                           hover:border-cream hover:text-cream transition-colors"
              >
                Learn How It Works
              </button>
            </div>
            {/* Footer note */}
            <p className="mt-20 text-xs font-sans text-cream/30 tracking-wider">
              All restaurants, dishes and prices are simulated. Not real Swiggy or Zomato data.
            </p>
          </section>

        </div>{/* /content-column */}

        {/* ── RIGHT: Sticky burger stage ── */}
        <div className="hidden md:block burger-column">
          <div
            className="sticky top-0 h-screen flex items-center justify-center overflow-hidden"
            style={{ background: 'inherit' }}
          >
            {/* Dynamic background that matches left side */}
            <div className="burger-bg-terracotta absolute inset-0 bg-terracotta transition-opacity duration-700"
                 style={{ opacity: bgIsLight ? 0 : 1 }} />
            <div className="burger-bg-cream absolute inset-0 bg-cream transition-opacity duration-700"
                 style={{ opacity: bgIsLight ? 1 : 0 }} />
            <div className="burger-bg-chocolate absolute inset-0 bg-chocolate transition-opacity duration-700"
                 style={{ opacity: activeSection === 3 ? 1 : 0 }} />

            {/* Burger composition */}
            <div className="relative z-10 flex flex-col items-center">
              <BurgerComposition />

              {/* Ingredient labels — visible during section 2 */}
              <div className="ing-labels absolute inset-0 pointer-events-none opacity-0">
                {/* Left labels */}
                <IngLabel side="left"  top="8%"  text="BRIOCHE BUN" />
                <IngLabel side="left"  top="30%" text="CRISP LETTUCE" />
                <IngLabel side="left"  top="52%" text="CARAMELIZED ONIONS" />
                <IngLabel side="left"  top="72%" text="SMASHED BEEF" />
                {/* Right labels */}
                <IngLabel side="right" top="18%" text="SIGNATURE SAUCE" />
                <IngLabel side="right" top="40%" text="MELTED CHEDDAR" />
                <IngLabel side="right" top="60%" text="HOUSE PICKLES" />
                <IngLabel side="right" top="82%" text="RIPE TOMATO" />
              </div>

              {/* Comparison card — visible during section 3 */}
              <div className="comparison-card absolute -bottom-4 left-1/2 -translate-x-1/2 opacity-0">
                <ComparisonCard />
              </div>
            </div>
          </div>
        </div>

      </div>{/* /page-columns */}
    </div>
  );
}

/* ── Helper: ingredient label with leader line ───────────────── */
function IngLabel({ side, top, text }: { side: 'left' | 'right'; top: string; text: string }) {
  const isLeft = side === 'left';
  return (
    <div
      className="absolute flex items-center gap-2"
      style={{
        top,
        [isLeft ? 'left' : 'right']: '4px',
        flexDirection: isLeft ? 'row' : 'row-reverse',
      }}
    >
      <span className={`text-[9px] font-sans uppercase tracking-[0.18em]
                        ${isLeft ? 'text-right' : 'text-left'}
                        text-charcoal/50 dark:text-cream/50`}>
        {text}
      </span>
      {/* Leader line */}
      <span className="block w-6 h-px bg-charcoal/25" />
      {/* Dot */}
      <span className="block w-1.5 h-1.5 rounded-full bg-charcoal/30 flex-shrink-0" />
    </div>
  );
}
