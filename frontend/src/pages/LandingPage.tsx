import { useLayoutEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Header from '../components/Header';
import ScrollDots from '../components/ScrollDots';
import SectionIndicator from '../components/SectionIndicator';
import ScrollProgress from '../components/ScrollProgress';
import BurgerComposition from '../components/burger/BurgerComposition';
import CampusDabbaTeaserCard from '../components/CampusDabbaTeaserCard';

gsap.registerPlugin(ScrollTrigger);

const SECTIONS = [
  { id: 'ask', label: 'THE ASK', num: '01', progress: 0 },
  { id: 'intelligence', label: 'THE INTELLIGENCE', num: '02', progress: 0.44 },
  { id: 'best-choice', label: 'THE BEST CHOICE', num: '03', progress: 0.76 },
  { id: 'final', label: 'YOUR MEALMATE', num: '04', progress: 0.96 },
];

const ASSEMBLED = {
  topBun: -110,
  sauce: -48,
  lettuce: -36,
  tomato: -14,
  pickles: 2,
  onions: 16,
  cheese: 34,
  pattyOne: 58,
  pattyTwo: 92,
  bottomBun: 132,
};

export default function LandingPage() {
  const navigate = useNavigate();
  const rootRef = useRef<HTMLDivElement>(null);
  const stRef = useRef<ScrollTrigger | null>(null);
  const [activeSection, setActiveSection] = useState(0);
  const [bgIsLight, setBgIsLight] = useState(false);

  function jumpToProgress(progress: number) {
    const st = stRef.current;
    if (!st) return;
    const targetY = st.start + (st.end - st.start) * progress;
    window.scrollTo({ top: targetY, behavior: 'smooth' });
  }

  useLayoutEffect(() => {
    const ctx = gsap.context(() => {
      const mm = gsap.matchMedia();

      // Set initial assembled coordinates for all 10 layers
      gsap.set('.top-bun', { x: 0, y: ASSEMBLED.topBun, rotation: 0, scale: 1 });
      gsap.set('.sauce', { x: 0, y: ASSEMBLED.sauce, rotation: 0, scale: 1 });
      gsap.set('.lettuce', { x: 0, y: ASSEMBLED.lettuce, rotation: 0, scale: 1 });
      gsap.set('.tomato', { x: 0, y: ASSEMBLED.tomato, rotation: 0, scale: 1 });
      gsap.set('.pickles', { x: 0, y: ASSEMBLED.pickles, rotation: 0, scale: 1 });
      gsap.set('.onions', { x: 0, y: ASSEMBLED.onions, rotation: 0, scale: 1 });
      gsap.set('.cheese', { x: 0, y: ASSEMBLED.cheese, rotation: 0, scale: 1 });
      gsap.set('.patty-one', { x: 0, y: ASSEMBLED.pattyOne, rotation: 0, scale: 1 });
      gsap.set('.patty-two', { x: 0, y: ASSEMBLED.pattyTwo, rotation: 0, scale: 1 });
      gsap.set('.bottom-bun', { x: 0, y: ASSEMBLED.bottomBun, rotation: 0, scale: 1 });

      // Entrance animation on load
      gsap.fromTo(
        '.burger-composition',
        { opacity: 0, scale: 0.88 },
        { opacity: 1, scale: 1, duration: 1.0, ease: 'power3.out' }
      );
      gsap.fromTo(
        '.hero-copy > *',
        { opacity: 0, y: 24 },
        { opacity: 1, y: 0, duration: 0.75, stagger: 0.08, ease: 'power3.out', delay: 0.1 }
      );

      // Responsive burger scale
      mm.add('(min-width: 1200px)', () => {
        gsap.set('.burger-composition', { scale: 1.0 });
      });
      mm.add('(min-width: 768px) and (max-width: 1199px)', () => {
        gsap.set('.burger-composition', { scale: 0.8 });
      });
      mm.add('(max-width: 767px)', () => {
        gsap.set('.burger-composition', { scale: 0.62 });
      });

      // Desktop & Tablet pinned scroll timeline
      mm.add('(min-width: 768px) and (prefers-reduced-motion: no-preference)', () => {
        gsap.set('.intelligence-copy, .best-choice-copy, .final-copy', { opacity: 0, y: 28 });
        gsap.set('.ingredient-callouts', { opacity: 0, scale: 0.94 });
        gsap.set('.dabba-teaser-panel', { opacity: 0, y: 24 });

        const master = gsap.timeline({
          scrollTrigger: {
            trigger: '.scroll-sequence',
            start: 'top top',
            end: 'bottom bottom',
            scrub: 1,
            pin: '.pinned-stage',
            anticipatePin: 1,
            invalidateOnRefresh: true,
            onUpdate: (self) => {
              const p = self.progress;
              setBgIsLight(p >= 0.22 && p < 0.85);
              if (p < 0.22) setActiveSection(0);
              else if (p < 0.62) setActiveSection(1);
              else if (p < 0.85) setActiveSection(2);
              else setActiveSection(3);
            },
          },
        });

        stRef.current = master.scrollTrigger ?? null;

        // 0.14 -> 0.28: Hero copy out, background terracotta -> cream, Intelligence copy in
        master
          .to('.hero-copy', { y: -36, opacity: 0, duration: 0.12, ease: 'none' }, 0.14)
          .to('.pinned-stage', { backgroundColor: '#F5F0DF', duration: 0.14, ease: 'none' }, 0.18)
          .to('.intelligence-copy', { y: 0, opacity: 1, duration: 0.12, ease: 'none' }, 0.24)

          // 0.24 -> 0.50: Explode burger layers vertically
          .to('.top-bun', { y: -255, rotation: -4, duration: 0.26, ease: 'none' }, 0.24)
          .to('.sauce', { y: -130, x: 12, rotation: 3, duration: 0.26, ease: 'none' }, 0.24)
          .to('.lettuce', { y: -75, x: -18, rotation: -5, duration: 0.26, ease: 'none' }, 0.24)
          .to('.tomato', { y: -20, x: 34, rotation: 6, duration: 0.26, ease: 'none' }, 0.24)
          .to('.pickles', { y: 28, x: -38, rotation: -7, duration: 0.26, ease: 'none' }, 0.24)
          .to('.onions', { y: 74, x: 28, rotation: 5, duration: 0.26, ease: 'none' }, 0.24)
          .to('.cheese', { y: 120, rotation: -3, duration: 0.26, ease: 'none' }, 0.24)
          .to('.patty-one', { y: 170, x: -14, rotation: 2, duration: 0.26, ease: 'none' }, 0.24)
          .to('.patty-two', { y: 222, x: 14, rotation: -2, duration: 0.26, ease: 'none' }, 0.24)
          .to('.bottom-bun', { y: 275, rotation: 3, duration: 0.26, ease: 'none' }, 0.24)

          // 0.36 -> 0.54: Show ingredient callout pills + leader lines
          .to('.ingredient-callouts', { opacity: 1, scale: 1, duration: 0.1, ease: 'none' }, 0.36)

          // 0.56 -> 0.64: Hide intelligence copy & callouts
          .to('.ingredient-callouts', { opacity: 0, duration: 0.08, ease: 'none' }, 0.56)
          .to('.intelligence-copy', { y: -32, opacity: 0, duration: 0.08, ease: 'none' }, 0.58)

          // 0.62 -> 0.78: Best Choice copy in + Reassemble burger bottom-up (top bun last!)
          .to('.best-choice-copy', { y: 0, opacity: 1, duration: 0.1, ease: 'none' }, 0.62)
          .to('.bottom-bun', { x: 0, y: ASSEMBLED.bottomBun, rotation: 0, duration: 0.12, ease: 'power2.out' }, 0.62)
          .to('.patty-two', { x: 0, y: ASSEMBLED.pattyTwo, rotation: 0, duration: 0.11, ease: 'power2.out' }, 0.64)
          .to('.patty-one', { x: 0, y: ASSEMBLED.pattyOne, rotation: 0, duration: 0.11, ease: 'power2.out' }, 0.66)
          .to('.cheese', { x: 0, y: ASSEMBLED.cheese, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.68)
          .to('.onions', { x: 0, y: ASSEMBLED.onions, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.69)
          .to('.pickles', { x: 0, y: ASSEMBLED.pickles, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.7)
          .to('.tomato', { x: 0, y: ASSEMBLED.tomato, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.71)
          .to('.lettuce', { x: 0, y: ASSEMBLED.lettuce, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.72)
          .to('.sauce', { x: 0, y: ASSEMBLED.sauce, rotation: 0, duration: 0.1, ease: 'power2.out' }, 0.73)
          .to('.top-bun', { x: 0, y: ASSEMBLED.topBun, rotation: 0, duration: 0.12, ease: 'back.out(1.4)' }, 0.74)

          // 0.74 -> 0.82: Comparison panel fades in
          .to('.dabba-teaser-panel', { opacity: 1, y: 0, duration: 0.1, ease: 'none' }, 0.74)

          // 0.84 -> 0.96: Transition to deep terracotta + Final CTA copy
          .to('.best-choice-copy', { y: -28, opacity: 0, duration: 0.07, ease: 'none' }, 0.84)
          .to('.pinned-stage', { backgroundColor: '#A74412', duration: 0.1, ease: 'none' }, 0.85)
          .to('.final-copy', { y: 0, opacity: 1, duration: 0.1, ease: 'none' }, 0.88);
      });

      ScrollTrigger.refresh();
    }, rootRef);

    return () => ctx.revert();
  }, []);

  return (
    <main ref={rootRef} className="mealmate-page relative w-full overflow-x-hidden">
      <Header bgIsLight={bgIsLight} onJumpToProgress={jumpToProgress} />
      <SectionIndicator section={SECTIONS[activeSection]} bgIsLight={bgIsLight} />
      <ScrollDots
        sections={SECTIONS}
        activeSection={activeSection}
        bgIsLight={bgIsLight}
        onSelect={jumpToProgress}
      />
      <ScrollProgress bgIsLight={bgIsLight} />

      <section className="scroll-sequence">
        <div className="pinned-stage bg-terracotta">
          <div className="page-content h-full relative flex flex-col md:flex-row items-center justify-between pt-24 pb-12 gap-8">
            {/* ── LEFT COPY STAGE (38-44% width, safely inside viewport) ── */}
            <div className="relative w-full md:w-[42%] min-h-0 md:min-h-[340px] md:h-[460px] flex items-center z-10 pl-0 sm:pl-4 md:pl-[3vw]">
              {/* 01. THE ASK */}
              <div className="hero-copy w-full">
                <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/70 mb-5">
                  01. THE ASK
                </p>
                <h1
                  className="font-serif font-bold uppercase text-cream mb-6"
                  style={{
                    fontSize: 'clamp(36px, 5.4vw, 92px)',
                    lineHeight: 0.94,
                    maxWidth: '640px',
                  }}
                >
                  SAY WHAT YOU&apos;RE
                  <br />
                  HUNGRY FOR.
                </h1>
                <p className="font-sans text-sm md:text-base text-cream/85 max-w-md leading-relaxed mb-8">
                  Speak in Marathi, Hindi, or English. Tell us what you want, how much you want to
                  spend, and we&apos;ll find the best option.
                </p>
                <button
                  type="button"
                  onClick={() => navigate('/assistant')}
                  className="inline-flex items-center gap-3 bg-cream text-charcoal font-sans text-xs font-semibold uppercase tracking-widest px-7 py-4 rounded-full hover:bg-butter transition-colors group"
                >
                  ASK MEALMATE
                  <span className="transition-transform group-hover:translate-x-1">→</span>
                </button>
              </div>

              {/* 02. THE INTELLIGENCE */}
              <div className="intelligence-copy hidden md:block absolute inset-x-0 pl-[3vw] text-charcoal pointer-events-none">
                <p className="text-xs font-sans uppercase tracking-[0.22em] text-charcoal/55 mb-5">
                  02. THE INTELLIGENCE
                </p>
                <h2
                  className="font-serif font-bold uppercase mb-6"
                  style={{ fontSize: 'clamp(40px, 4.8vw, 80px)', lineHeight: 0.96 }}
                >
                  EVERY CRAVING
                  <br />
                  HAS A CONTEXT.
                </h2>
                <p className="font-sans text-sm md:text-base text-charcoal/75 max-w-md leading-relaxed mb-7">
                  MealMate understands language, budget, dietary preferences, delivery platforms,
                  and the people you&apos;re ordering for.
                </p>
                <div className="flex flex-wrap gap-2">
                  {[
                    'YOUR LANGUAGE',
                    'YOUR BUDGET',
                    'YOUR CRAVING',
                    'YOUR DIET',
                    'YOUR GROUP SIZE',
                    'YOUR DELIVERY OPTIONS',
                  ].map((pill) => (
                    <span
                      key={pill}
                      className="text-[10px] font-sans uppercase tracking-widest border border-charcoal/25 text-charcoal/70 px-3 py-1.5 rounded-full"
                    >
                      {pill}
                    </span>
                  ))}
                </div>
              </div>

              {/* 03. THE BEST CHOICE */}
              <div className="best-choice-copy hidden md:block absolute inset-x-0 pl-[3vw] text-charcoal pointer-events-none">
                <p className="text-xs font-sans uppercase tracking-[0.22em] text-charcoal/55 mb-5">
                  03. THE BEST CHOICE
                </p>
                <h2
                  className="font-serif font-bold uppercase mb-6"
                  style={{ fontSize: 'clamp(40px, 4.8vw, 80px)', lineHeight: 0.96 }}
                >
                  ONE CRAVING.
                  <br />
                  THE BETTER OPTION.
                </h2>
                <p className="font-sans text-sm md:text-base text-charcoal/75 max-w-md leading-relaxed">
                  MealMate brings Campus Dabba to your hostel — one price, no fees, at your door.
                </p>
              </div>

              {/* 04. YOUR MEALMATE */}
              <div className="final-copy hidden md:block absolute inset-x-0 pl-[3vw] text-cream">
                <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/65 mb-5">
                  04. YOUR MEALMATE
                </p>
                <h2
                  className="font-serif font-bold uppercase mb-6"
                  style={{ fontSize: 'clamp(42px, 5vw, 84px)', lineHeight: 0.96 }}
                >
                  YOUR TABLE
                  <br />
                  IS WAITING.
                </h2>
                <p className="font-sans text-sm md:text-base text-cream/85 max-w-md leading-relaxed mb-8">
                  Tell MealMate what you&apos;re hungry for. We&apos;ll help you find the right
                  meal at the right price.
                </p>
                <div className="flex flex-wrap gap-4">
                  <button
                    type="button"
                    onClick={() => navigate('/assistant')}
                    className="inline-flex items-center gap-3 bg-cream text-charcoal font-sans text-xs font-semibold uppercase tracking-widest px-7 py-4 rounded-full hover:bg-butter transition-colors group"
                  >
                    START ORDERING
                    <span className="transition-transform group-hover:translate-x-1">→</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/assistant?tour=1')}
                    className="inline-flex items-center gap-3 border border-cream/45 text-cream font-sans text-xs font-semibold uppercase tracking-widest px-7 py-4 rounded-full hover:bg-cream/10 transition-colors"
                  >
                    LEARN HOW IT WORKS
                  </button>
                </div>
              </div>
            </div>

            {/* ── RIGHT BURGER STAGE (50-56% width, centered) ── */}
            <div className="burger-stage md:w-[54%] flex-shrink-0">
              <div className="burger-glow" aria-hidden="true" />
              <BurgerComposition onAllLoaded={() => ScrollTrigger.refresh()} />

              {/* Exploded ingredient callouts */}
              <div
                className="ingredient-callouts hidden md:block absolute inset-0 pointer-events-none"
                aria-hidden="true"
              >
                <Callout side="left" top="12%" text="BRIOCHE BUN" />
                <Callout side="left" top="40%" text="CRISP LETTUCE" />
                <Callout side="left" top="54%" text="HOUSE PICKLES" />
                <Callout side="left" top="75%" text="SMASHED BEEF" />

                <Callout side="right" top="28%" text="SIGNATURE SAUCE" />
                <Callout side="right" top="48%" text="RIPE TOMATO" />
                <Callout side="right" top="60%" text="CARAMELIZED ONIONS" />
                <Callout side="right" top="68%" text="MELTED CHEDDAR" />
              </div>

              {/* Comparison panel */}
              <div className="dabba-teaser-panel hidden md:block absolute bottom-4 right-2 lg:right-8 z-20">
                <CampusDabbaTeaserCard />
              </div>
            </div>

            {/* Mobile stacked sections */}
            <div className="md:hidden w-full flex flex-col gap-10 pb-12">
              <div className="bg-cream text-charcoal rounded-3xl p-7">
                <p className="text-xs font-sans uppercase tracking-[0.2em] text-charcoal/55 mb-3">
                  02. THE INTELLIGENCE
                </p>
                <h2 className="font-serif text-3xl font-bold uppercase mb-3">
                  EVERY CRAVING HAS A CONTEXT.
                </h2>
                <p className="font-sans text-sm text-charcoal/75 leading-relaxed">
                  MealMate understands language, budget, dietary preferences, delivery platforms,
                  and the people you&apos;re ordering for.
                </p>
              </div>

              <div className="flex flex-col items-center gap-6">
                <CampusDabbaTeaserCard className="w-full max-w-xs" />
                <button
                  type="button"
                  onClick={() => navigate('/assistant')}
                  className="inline-flex items-center gap-3 bg-cream text-charcoal font-sans text-xs font-semibold uppercase tracking-widest px-7 py-4 rounded-full hover:bg-butter transition-colors"
                >
                  START ORDERING →
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}

function Callout({ side, top, text }: { side: 'left' | 'right'; top: string; text: string }) {
  const isLeft = side === 'left';
  return (
    <div
      className="absolute flex items-center gap-2 whitespace-nowrap"
      style={{
        top,
        [isLeft ? 'left' : 'right']: '2%',
        flexDirection: isLeft ? 'row' : 'row-reverse',
      }}
    >
      <span className="text-[10px] font-sans uppercase tracking-[0.18em] text-charcoal/75 font-semibold bg-cream/85 px-2.5 py-1 rounded-full">
        {text}
      </span>
      <span className="block w-8 h-px bg-charcoal/40" />
      <span className="block w-1.5 h-1.5 rounded-full bg-charcoal/60 flex-shrink-0" />
    </div>
  );
}
