import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Loader2, Receipt, Search, Sparkles, X } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { CartItem, CatalogMenuItem, MenuCartConflict } from '../../types';
import { prefersReducedMotion } from '../assistant/GhostCursorLayer';

interface StorefrontMenuGridProps {
  items: CatalogMenuItem[];
  pickedForYou: CatalogMenuItem[];
  cuisines: string[];
  loading: boolean;
  cart: CartItem[];
  searchQuery: string;
  onSearchChange: (q: string) => void;
  dietFilter: 'all' | 'veg' | 'non_veg';
  onDietChange: (diet: 'all' | 'veg' | 'non_veg') => void;
  cuisineFilter: string;
  onCuisineChange: (cuisine: string) => void;
  maxBudgetFilter: number | null;
  onMaxBudgetChange: (budget: number | null) => void;
  onAddItem: (item: CatalogMenuItem) => void;
  onIncItem: (listingId: number) => void;
  onDecItem: (listingId: number) => void;
  cartConflict: MenuCartConflict | null;
  onConfirmReplace: () => void;
  onCancelReplace: () => void;
  activeTargetId: string | null;
  t: UIStrings;
}

function DietIndicator({ diet }: { diet: 'veg' | 'non_veg' }) {
  const isVeg = diet === 'veg';
  return (
    <span
      title={isVeg ? 'Veg' : 'Non-Veg'}
      className={`inline-flex items-center justify-center w-3.5 h-3.5 rounded-sm border ${
        isVeg ? 'border-lettuce' : 'border-terracotta'
      }`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${isVeg ? 'bg-lettuce' : 'bg-terracotta'}`}
      />
    </span>
  );
}

export default function StorefrontMenuGrid({
  items,
  pickedForYou,
  cuisines,
  loading,
  cart,
  searchQuery,
  onSearchChange,
  dietFilter,
  onDietChange,
  cuisineFilter,
  onCuisineChange,
  maxBudgetFilter,
  onMaxBudgetChange,
  onAddItem,
  onIncItem,
  onDecItem,
  cartConflict,
  onConfirmReplace,
  onCancelReplace,
  activeTargetId,
  t,
}: StorefrontMenuGridProps) {
  const [breakdownItem, setBreakdownItem] = useState<CatalogMenuItem | null>(null);
  const originRectRef = useRef<DOMRect | null>(null);
  const triggerBtnRef = useRef<HTMLButtonElement | null>(null);
  const glassCardRef = useRef<HTMLDivElement | null>(null);
  const glassBackdropRef = useRef<HTMLDivElement | null>(null);

  const closeBreakdown = useCallback(() => {
    setBreakdownItem(null);
    window.requestAnimationFrame(() => {
      triggerBtnRef.current?.focus();
    });
  }, []);

  // Body scroll lock + Escape close while glass breakdown overlay is open
  useEffect(() => {
    if (!breakdownItem) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeBreakdown();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [breakdownItem, closeBreakdown]);

  // GPU-composited WAAPI FLIP from the clicked card rect -> frosted glass modal
  useLayoutEffect(() => {
    if (!breakdownItem || prefersReducedMotion()) return;
    const modal = glassCardRef.current;
    const backdrop = glassBackdropRef.current;
    const origin = originRectRef.current;

    if (backdrop && typeof backdrop.animate === 'function') {
      backdrop.animate([{ opacity: 0 }, { opacity: 1 }], {
        duration: 220,
        easing: 'ease-out',
      });
    }
    if (modal && origin && typeof modal.animate === 'function') {
      const target = modal.getBoundingClientRect();
      const dx = origin.left + origin.width / 2 - (target.left + target.width / 2);
      const dy = origin.top + origin.height / 2 - (target.top + target.height / 2);
      const sx = Math.max(0.45, origin.width / Math.max(1, target.width));
      const sy = Math.max(0.45, origin.height / Math.max(1, target.height));
      try {
        modal.animate(
          [
            {
              transform: `translate3d(${dx}px, ${dy}px, 0) scale(${sx}, ${sy})`,
              opacity: 0.65,
            },
            {
              transform: 'translate3d(0, 0, 0) scale(1, 1)',
              opacity: 1,
            },
          ],
          { duration: 300, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' }
        );
      } catch {
        // Ignore unsupported WAAPI environments
      }
    }
  }, [breakdownItem]);

  const qtyByListing = new Map<number, number>();
  for (const c of cart) {
    qtyByListing.set(c.listing_id, (qtyByListing.get(c.listing_id) ?? 0) + c.quantity);
  }

  function renderCartButton(item: CatalogMenuItem, prefix = 'dish-add') {
    const qty = qtyByListing.get(item.listing_id) ?? 0;
    const targetKey = `${prefix}-${item.listing_id}`;
    const isTargeted = activeTargetId === targetKey;

    if (qty > 0) {
      return (
        <div
          data-agent-target={targetKey}
          className={`inline-flex items-center rounded-full bg-lettuce text-cream text-xs font-sans font-semibold shadow-sm transition-transform ${
            isTargeted ? 'ring-4 ring-butter scale-105' : ''
          }`}
        >
          <button
            type="button"
            aria-label={`Decrease ${item.dish} quantity`}
            onClick={() => onDecItem(item.listing_id)}
            className="w-8 h-8 flex items-center justify-center rounded-l-full hover:bg-black/15"
          >
            −
          </button>
          <span className="px-2 min-w-[22px] text-center">{qty}</span>
          <button
            type="button"
            aria-label={`Increase ${item.dish} quantity`}
            disabled={qty >= 10}
            onClick={() => onIncItem(item.listing_id)}
            className="w-8 h-8 flex items-center justify-center rounded-r-full hover:bg-black/15 disabled:opacity-40"
          >
            +
          </button>
        </div>
      );
    }

    return (
      <button
        type="button"
        data-agent-target={targetKey}
        onClick={() => onAddItem(item)}
        className={`px-4 py-1.5 rounded-full bg-cream border-2 border-lettuce text-lettuce hover:bg-lettuce hover:text-cream text-xs font-sans font-bold uppercase tracking-wider transition-all ${
          isTargeted ? 'ring-4 ring-butter bg-lettuce text-cream scale-105' : ''
        }`}
      >
        {t.menuStore.addBtn}
      </button>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      {/* Restaurant Conflict Prompt */}
      {cartConflict && (
        <div
          role="alert"
          className="bg-chocolate/90 border border-butter/70 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs font-sans text-cream shadow-lg"
        >
          <span>
            {t.menuStore.replacePrompt
              .replace('{current}', cartConflict.current_restaurant)
              .replace('{item}', cartConflict.new_item)
              .replace('{next}', cartConflict.new_restaurant)}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onConfirmReplace}
              className="px-4 py-1.5 rounded-full bg-butter text-charcoal font-semibold hover:opacity-90"
            >
              {t.menuStore.replaceConfirm}
            </button>
            <button
              type="button"
              onClick={onCancelReplace}
              className="px-4 py-1.5 rounded-full border border-cream/35 text-cream hover:bg-cream/10"
            >
              {t.menuStore.replaceCancel}
            </button>
          </div>
        </div>
      )}

      {/* Picked for you rail */}
      {pickedForYou.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-2.5">
            <Sparkles size={14} className="text-butter" />
            <h2 className="text-xs font-sans font-semibold uppercase tracking-[0.2em] text-cream/85">
              {t.menuStore.pickedForYou}
            </h2>
          </div>
          <div className="flex gap-3 overflow-x-auto pb-2 snap-x">
            {pickedForYou.map((item) => {
              const cardTarget = `picked-card-${item.listing_id}`;
              const isTargeted = activeTargetId === cardTarget;
              return (
                <div
                  key={`picked-${item.listing_id}`}
                  data-agent-target={cardTarget}
                  className={`snap-start min-w-[230px] max-w-[250px] flex-shrink-0 bg-cream text-charcoal rounded-2xl p-3.5 shadow-md flex flex-col justify-between gap-3 transition-all ${
                    isTargeted ? 'ring-4 ring-butter scale-[1.02]' : ''
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <div className="flex items-center gap-1.5">
                        <DietIndicator diet={item.diet_type} />
                        <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/60 truncate">
                          {item.cuisine}
                        </span>
                      </div>
                      <span className="text-[10px] font-sans font-semibold px-2 py-0.5 rounded-full bg-butter/35 text-charcoal">
                        ★ {item.rating.toFixed(1)}
                      </span>
                    </div>
                    <h3 className="font-serif text-base font-bold leading-snug line-clamp-1">
                      {item.dish}
                    </h3>
                    <p className="text-[11px] font-sans text-charcoal/70 truncate">
                      {item.restaurant} · {item.delivery_time_minutes} {t.minUnit}
                    </p>
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-1 border-t border-charcoal/10">
                    <div>
                      <span className="font-serif font-bold text-base">₹{item.grand_total}</span>
                      {item.coupon_discount > 0 && (
                        <span className="ml-1.5 text-[10px] font-sans font-semibold text-lettuce">
                          -₹{item.coupon_discount}
                        </span>
                      )}
                    </div>
                    {renderCartButton(item, 'picked-add')}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Search & Swiggy-style Filters */}
      <div className="bg-chocolate/40 border border-cream/15 rounded-2xl p-3.5 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h2 className="text-xs font-sans font-semibold uppercase tracking-[0.2em] text-cream/85">
              {t.menuStore.browseMenu}
            </h2>
            <span className="text-[10px] font-sans px-2 py-0.5 rounded-full bg-cream/10 text-cream/80">
              {items.length}
            </span>
          </div>

          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search
              size={14}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-cream/55 pointer-events-none"
            />
            <input
              type="search"
              data-agent-target="menu-search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder={t.menuStore.searchPlaceholder}
              className="w-full pl-9 pr-3 py-1.5 rounded-full bg-cream/10 border border-cream/25 text-xs font-sans text-cream placeholder-cream/50 focus:outline-none focus:ring-2 focus:ring-butter"
            />
          </div>
        </div>

        {/* Diet + Budget quick chips */}
        <div className="flex flex-wrap items-center gap-2 text-[11px] font-sans">
          {(['all', 'veg', 'non_veg'] as const).map((d) => {
            const label =
              d === 'all'
                ? t.menuStore.allDiets
                : d === 'veg'
                ? t.menuStore.vegOnlyFilter
                : t.menuStore.nonVegFilter;
            const target = d === 'veg' ? 'filter-veg' : d === 'non_veg' ? 'filter-non-veg' : 'filter-diet-all';
            const active = dietFilter === d;
            return (
              <button
                key={d}
                type="button"
                data-agent-target={target}
                onClick={() => onDietChange(d)}
                className={`px-3 py-1 rounded-full border transition-all ${
                  active
                    ? 'bg-lettuce text-cream border-lettuce font-semibold'
                    : 'border-cream/25 text-cream/80 hover:bg-cream/10'
                } ${activeTargetId === target ? 'ring-4 ring-butter' : ''}`}
              >
                {label}
              </button>
            );
          })}

          <span className="h-4 w-px bg-cream/20 mx-0.5" aria-hidden="true" />

          {[
            { value: null, label: t.menuStore.allBudgets, target: 'filter-budget-all' },
            { value: 150, label: t.menuStore.under150, target: 'filter-budget-150' },
            { value: 200, label: t.menuStore.under200, target: 'filter-budget-200' },
            { value: 300, label: t.menuStore.under300, target: 'filter-budget-300' },
          ].map((b) => {
            const active = maxBudgetFilter === b.value;
            return (
              <button
                key={b.target}
                type="button"
                data-agent-target={b.target}
                onClick={() => onMaxBudgetChange(b.value)}
                className={`px-3 py-1 rounded-full border transition-all ${
                  active
                    ? 'bg-butter text-charcoal border-butter font-semibold'
                    : 'border-cream/25 text-cream/80 hover:bg-cream/10'
                } ${activeTargetId === b.target ? 'ring-4 ring-butter' : ''}`}
              >
                {b.label}
              </button>
            );
          })}
        </div>

        {/* Cuisine chips */}
        {cuisines.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-sans">
            {['All', ...cuisines].map((c) => {
              const active = cuisineFilter === c;
              const label = c === 'All' ? t.menuStore.allCuisines : c;
              return (
                <button
                  key={c}
                  type="button"
                  data-agent-target={`filter-cuisine-${c.toLowerCase().replace(/\s+/g, '-')}`}
                  onClick={() => onCuisineChange(c)}
                  className={`px-2.5 py-1 rounded-full transition-colors ${
                    active
                      ? 'bg-cream text-terracotta font-semibold'
                      : 'bg-cream/10 text-cream/80 hover:bg-cream/20'
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Menu Grid */}
      {loading ? (
        <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-10 flex items-center justify-center gap-2 text-xs font-sans text-cream/80">
          <Loader2 size={16} className="animate-spin" />
          <span>Loading Swiggy menu...</span>
        </div>
      ) : items.length === 0 ? (
        <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-8 text-center text-xs font-sans text-cream/80">
          {t.menuStore.emptyFilter}
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 gap-3.5 items-stretch">
          {items.map((item) => {
            const isOpen = breakdownItem?.listing_id === item.listing_id;
            const cardTarget = `dish-card-${item.listing_id}`;
            const isCardTargeted = activeTargetId === cardTarget;
            return (
              <div
                key={item.listing_id}
                data-agent-target={cardTarget}
                className={`bg-cream text-charcoal rounded-2xl p-4 shadow-md flex flex-col justify-between gap-3 transition-all ${
                  isCardTargeted ? 'ring-4 ring-butter scale-[1.01]' : ''
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <DietIndicator diet={item.diet_type} />
                      <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/65 truncate">
                        {item.cuisine} · {item.spice_level.replace('_', ' ')}
                      </span>
                    </div>
                    <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/50 flex-shrink-0">
                      {t.simulatedTag}
                    </span>
                  </div>

                  <h3 className="font-serif text-lg font-bold leading-snug">{item.dish}</h3>
                  <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                    {item.restaurant} · ★ {item.rating.toFixed(1)} · {item.delivery_time_minutes}{' '}
                    {t.minUnit}
                    {typeof item.distance_km === 'number' && (
                      <span className="ml-1 text-terracotta font-medium">
                        · {item.distance_km.toFixed(1)} {t.kmAway}
                      </span>
                    )}
                  </p>
                  {item.description && (
                    <p className="text-[11px] font-sans text-charcoal/65 mt-1.5 line-clamp-2">
                      {item.description}
                    </p>
                  )}
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-charcoal/10">
                    <div>
                      <div className="flex items-baseline gap-1.5">
                        <span className="font-serif text-xl font-bold">₹{item.grand_total}</span>
                        {item.coupon_discount > 0 && (
                          <span className="text-[10px] font-sans font-semibold px-1.5 py-0.5 rounded bg-lettuce/15 text-lettuce">
                            -₹{item.coupon_discount}
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        onClick={(e) => {
                          if (isOpen) {
                            closeBreakdown();
                            return;
                          }
                          const cardEl = e.currentTarget.closest(
                            '[data-agent-target]'
                          ) as HTMLElement | null;
                          originRectRef.current =
                            cardEl?.getBoundingClientRect() ??
                            e.currentTarget.getBoundingClientRect();
                          triggerBtnRef.current = e.currentTarget;
                          setBreakdownItem(item);
                        }}
                        className="inline-flex items-center gap-0.5 text-[10px] font-sans text-terracotta hover:underline"
                      >
                        {t.breakdown}
                        {isOpen ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                      </button>
                    </div>
                    {renderCartButton(item, 'dish-add')}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Frosted Glass Breakdown Sheet (Overlay + WAAPI FLIP — zero grid reflow) */}
      {breakdownItem && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label={`${breakdownItem.dish} ${t.breakdown}`}
        >
          <div
            ref={glassBackdropRef}
            onClick={closeBreakdown}
            className="absolute inset-0 bg-charcoal/55 backdrop-blur-md will-change-[backdrop-filter]"
          />

          <div
            ref={glassCardRef}
            className="relative z-10 w-full max-w-md overflow-hidden rounded-3xl bg-ivory/85 backdrop-blur-2xl border border-white/75 ring-1 ring-butter/40 shadow-[0_24px_64px_rgba(33,26,21,0.45)] text-charcoal p-6"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 bg-gradient-to-br from-white/55 via-transparent to-butter/15"
            />

            <div className="relative flex flex-col gap-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <DietIndicator diet={breakdownItem.diet_type} />
                    <span className="inline-flex items-center gap-1 text-[10px] font-sans font-semibold uppercase tracking-widest text-terracotta">
                      <Receipt size={11} />
                      {t.breakdown}
                    </span>
                    <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/50">
                      · {t.simulatedTag}
                    </span>
                  </div>
                  <h3 className="font-serif text-2xl font-bold leading-snug">
                    {breakdownItem.dish}
                  </h3>
                  <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                    {breakdownItem.restaurant} · ★ {breakdownItem.rating.toFixed(1)} ·{' '}
                    {breakdownItem.delivery_time_minutes} {t.minUnit}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={closeBreakdown}
                  aria-label="Close breakdown"
                  className="w-8 h-8 rounded-full bg-charcoal/10 hover:bg-charcoal/20 text-charcoal flex items-center justify-center transition-colors flex-shrink-0"
                >
                  <X size={15} />
                </button>
              </div>

              {breakdownItem.description && (
                <p className="text-xs font-sans text-charcoal/75 leading-relaxed">
                  {breakdownItem.description}
                </p>
              )}

              <div className="rounded-2xl bg-white/55 backdrop-blur-md border border-charcoal/10 p-4 flex flex-col gap-2 text-xs font-sans">
                <div className="flex items-center justify-between text-charcoal/80">
                  <span>{t.foodLabel} (1×)</span>
                  <span className="font-mono font-medium">₹{breakdownItem.items_total}</span>
                </div>
                <div className="flex items-center justify-between text-charcoal/80">
                  <span>{t.delivery}</span>
                  <span className="font-mono font-medium">₹{breakdownItem.delivery_fee}</span>
                </div>
                <div className="flex items-center justify-between text-charcoal/80">
                  <span>{t.platformFee}</span>
                  <span className="font-mono font-medium">₹{breakdownItem.platform_fee}</span>
                </div>
                <div className="flex items-center justify-between text-charcoal/80">
                  <span>{t.packaging}</span>
                  <span className="font-mono font-medium">₹{breakdownItem.packaging_fee}</span>
                </div>
                <div className="flex items-center justify-between text-charcoal/80">
                  <span>{t.taxGst}</span>
                  <span className="font-mono font-medium">₹{breakdownItem.tax}</span>
                </div>
                {breakdownItem.coupon_discount > 0 && (
                  <div className="flex items-center justify-between text-lettuce font-semibold">
                    <span>{t.discount}</span>
                    <span className="font-mono">-₹{breakdownItem.coupon_discount}</span>
                  </div>
                )}
                <div className="pt-2 mt-1 border-t border-charcoal/15 flex items-center justify-between">
                  <span className="font-sans font-bold uppercase tracking-wider text-xs text-charcoal">
                    {t.total}
                  </span>
                  <span className="font-serif text-2xl font-bold text-charcoal">
                    ₹{breakdownItem.grand_total}
                  </span>
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 pt-1">
                <span className="text-[11px] font-sans text-charcoal/60">
                  {breakdownItem.cuisine} · {breakdownItem.spice_level.replace('_', ' ')}
                </span>
                {renderCartButton(breakdownItem, 'glass-add')}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
