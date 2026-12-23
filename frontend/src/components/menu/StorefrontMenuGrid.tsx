import { useState } from 'react';
import { ChevronDown, Receipt, Search, Sparkles, X } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { CartItem, CatalogMenuItem, MenuCartConflict } from '../../types';

interface StorefrontMenuGridProps {
  items: CatalogMenuItem[];
  pickedForYou: CatalogMenuItem[];
  mealSlot?: string;
  cuisines: string[];
  loading: boolean;
  cart: CartItem[];
  searchQuery: string;
  onSearchChange: (q: string) => void;
  dietFilter: 'all' | 'veg' | 'non_veg';
  onDietChange: (diet: 'all' | 'veg' | 'non_veg') => void;
  jain: boolean;
  onToggleJain: () => void;
  noOnionGarlic: boolean;
  onToggleNoOnionGarlic: () => void;
  spiceLevel: string | null;
  onSpiceChange: (spice: string | null) => void;
  favoriteCuisines: string[];
  onToggleFavoriteCuisine: (cuisine: string) => void;
  cuisineFilter: string;
  onCuisineChange: (cuisine: string) => void;
  maxBudgetFilter: number | null;
  onMaxBudgetChange: (budget: number | null) => void;
  onAddItem: (item: CatalogMenuItem) => void;
  onIncItem: (listingId: number) => void;
  onDecItem: (listingId: number) => void;
  onInspectBreakdown?: (item: CatalogMenuItem) => void;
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
  mealSlot,
  cuisines,
  loading,
  cart,
  searchQuery,
  onSearchChange,
  dietFilter,
  onDietChange,
  jain,
  onToggleJain,
  noOnionGarlic,
  onToggleNoOnionGarlic,
  spiceLevel,
  onSpiceChange,
  favoriteCuisines,
  onToggleFavoriteCuisine,
  cuisineFilter,
  onCuisineChange,
  maxBudgetFilter,
  onMaxBudgetChange,
  onAddItem,
  onIncItem,
  onDecItem,
  onInspectBreakdown,
  cartConflict,
  onConfirmReplace,
  onCancelReplace,
  activeTargetId,
  t,
}: StorefrontMenuGridProps) {
  const [openBreakdowns, setOpenBreakdowns] = useState<Record<number, boolean>>({});

  const toggleBreakdown = (item: CatalogMenuItem) => {
    const nextOpen = !openBreakdowns[item.listing_id];
    setOpenBreakdowns((prev) => ({ ...prev, [item.listing_id]: nextOpen }));
    if (nextOpen) {
      onInspectBreakdown?.(item);
    }
  };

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
      {loading && pickedForYou.length === 0 ? (
        <div aria-busy="true" aria-label="Loading picked recommendations">
          <div className="flex items-center gap-2 mb-2.5">
            <Sparkles size={14} className="text-butter" />
            <h2 className="text-xs font-sans font-semibold uppercase tracking-[0.2em] text-cream/85">
              {t.menuStore.pickedForYou}
            </h2>
          </div>
          <div className="flex gap-3 overflow-x-auto pb-2 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
            {Array.from({ length: 4 }).map((_, idx) => (
              <div
                key={idx}
                className="min-w-[242px] max-w-[260px] flex-shrink-0 bg-cream/90 rounded-2xl p-3.5 flex flex-col justify-between gap-3 animate-pulse motion-reduce:animate-none"
              >
                <div className="flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="h-3 w-20 rounded-full bg-charcoal/15" />
                    <div className="h-4 w-10 rounded-full bg-butter/40" />
                  </div>
                  <div className="h-3.5 w-32 rounded-full bg-terracotta/20" />
                  <div className="h-4 w-3/4 rounded-lg bg-charcoal/20 mt-1" />
                  <div className="h-3 w-1/2 rounded-full bg-charcoal/12" />
                </div>
                <div className="flex items-center justify-between pt-1">
                  <div className="h-5 w-14 rounded-lg bg-charcoal/20" />
                  <div className="h-8 w-16 rounded-full bg-lettuce/25" />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : pickedForYou.length > 0 && (
        <div>
          <div className="flex items-center justify-between gap-2 mb-2.5">
            <div className="flex items-center gap-2">
              <Sparkles size={14} className="text-butter" />
              <h2 className="text-xs font-sans font-semibold uppercase tracking-[0.2em] text-cream/85">
                {t.menuStore.pickedForYou}
              </h2>
            </div>
            {mealSlot && (
              <span className="text-[10px] font-sans uppercase tracking-wider px-2 py-0.5 rounded-full bg-butter/20 text-butter border border-butter/35">
                {mealSlot}
              </span>
            )}
          </div>
          <div className="flex gap-3 overflow-x-auto pb-2 snap-x [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
            {pickedForYou.map((item) => {
              const cardTarget = `picked-card-${item.listing_id}`;
              const isTargeted = activeTargetId === cardTarget;
              return (
                <div
                  key={`picked-${item.listing_id}`}
                  data-agent-target={cardTarget}
                  className={`snap-start min-w-[min(242px,82vw)] max-w-[260px] flex-shrink-0 bg-cream text-charcoal rounded-2xl p-3.5 shadow-md flex flex-col justify-between gap-2.5 transition-all ${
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
                    {item.reason && (
                      <div className="mb-1">
                        <span className="inline-block text-[10px] font-sans font-semibold px-2 py-0.5 rounded-full bg-terracotta/15 text-terracotta truncate max-w-full">
                          {item.reason}
                        </span>
                      </div>
                    )}
                    <h3 className="font-sans text-[15px] font-semibold tracking-tight leading-snug line-clamp-1">
                      {item.dish}
                    </h3>
                    <p className="text-[11px] font-sans text-charcoal/70 truncate">
                      {item.restaurant} · {item.delivery_time_minutes} {t.minUnit}
                    </p>
                    {item.calories !== undefined && (
                      <p className="text-[10px] font-sans text-charcoal/55 mt-0.5">
                        {item.calories} kcal · {item.protein_g ?? 0}
                        {t.menuStore.proteinSuffix}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-1 border-t border-charcoal/10">
                    <div>
                      <span className="font-sans font-semibold tabular-nums text-base">₹{item.grand_total}</span>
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

          <div className="relative flex-1 min-w-0 w-full sm:w-auto sm:min-w-[200px] sm:max-w-xs">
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

          <button
            type="button"
            onClick={onToggleJain}
            className={`px-3 py-1 rounded-full border transition-all ${
              jain
                ? 'bg-lettuce text-cream border-lettuce font-semibold'
                : 'border-cream/25 text-cream/80 hover:bg-cream/10'
            }`}
          >
            {t.menuStore.jainTag}
          </button>
          <button
            type="button"
            onClick={onToggleNoOnionGarlic}
            className={`px-3 py-1 rounded-full border transition-all ${
              noOnionGarlic
                ? 'bg-lettuce text-cream border-lettuce font-semibold'
                : 'border-cream/25 text-cream/80 hover:bg-cream/10'
            }`}
          >
            {t.noOnionGarlic}
          </button>

          <span className="hidden sm:inline-block h-4 w-px bg-cream/20 mx-0.5" aria-hidden="true" />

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

        {/* Cuisine & Favorite Cuisines + Spice Cap */}
        {cuisines.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-sans">
            <div className="flex flex-wrap items-center gap-1.5">
              {['All', ...cuisines].map((c) => {
                const active = cuisineFilter === c;
                const isFav = favoriteCuisines.some((fc) => fc.toLowerCase() === c.toLowerCase());
                const label = c === 'All' ? t.menuStore.allCuisines : c;
                return (
                  <div key={c} className="inline-flex items-center">
                    <button
                      type="button"
                      data-agent-target={`filter-cuisine-${c.toLowerCase().replace(/\s+/g, '-')}`}
                      onClick={() => onCuisineChange(c)}
                      className={`px-2.5 py-1 transition-colors ${
                        c !== 'All' ? 'rounded-l-full' : 'rounded-full'
                      } ${
                        active
                          ? 'bg-cream text-terracotta font-semibold'
                          : 'bg-cream/10 text-cream/80 hover:bg-cream/20'
                      }`}
                    >
                      {label}
                    </button>
                    {c !== 'All' && (
                      <button
                        type="button"
                        aria-label={`Favorite ${c}`}
                        title={isFav ? `Unpin ${c}` : `Pin ${c} to your taste picks`}
                        onClick={() => onToggleFavoriteCuisine(c)}
                        className={`px-1.5 py-1 rounded-r-full border-l border-charcoal/20 text-[10px] transition-colors ${
                          isFav
                            ? 'bg-butter text-charcoal font-bold'
                            : 'bg-cream/10 text-cream/65 hover:bg-cream/20'
                        }`}
                      >
                        {isFav ? '★' : '☆'}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="flex items-center gap-1">
              <span className="text-[10px] uppercase tracking-wider text-cream/60 mr-1">
                {t.menuStore.tastePrefsLabel}:
              </span>
              {[
                { val: null, label: t.menuStore.spiceAny },
                { val: 'mild', label: t.menuStore.spiceMild },
                { val: 'medium', label: t.menuStore.spiceMedium },
                { val: 'hot', label: t.menuStore.spiceHot },
              ].map((sp) => (
                <button
                  key={sp.label}
                  type="button"
                  onClick={() => onSpiceChange(sp.val)}
                  className={`px-2 py-0.5 rounded-full text-[10px] transition-colors ${
                    spiceLevel === sp.val
                      ? 'bg-butter text-charcoal font-semibold'
                      : 'bg-cream/10 text-cream/75 hover:bg-cream/20'
                  }`}
                >
                  {sp.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Menu Grid */}
      {loading ? (
        <div
          className="grid sm:grid-cols-2 gap-3.5 items-stretch"
          aria-busy="true"
          aria-label="Loading Swiggy menu"
        >
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="rounded-2xl bg-cream/90 border border-charcoal/10 p-4 flex flex-col justify-between gap-4 animate-pulse motion-reduce:animate-none"
            >
              <div className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="h-3 w-28 rounded-full bg-charcoal/15" />
                  <div className="h-3 w-16 rounded-full bg-charcoal/10" />
                </div>
                <div className="h-5 w-3/4 rounded-lg bg-charcoal/20" />
                <div className="h-3.5 w-1/2 rounded-full bg-charcoal/12" />
                <div className="h-3 w-full rounded-full bg-charcoal/10 mt-1" />
                <div className="h-3 w-4/5 rounded-full bg-charcoal/10" />
              </div>
              <div className="pt-2 border-t border-charcoal/10 flex items-center justify-between">
                <div className="h-5 w-16 rounded-lg bg-charcoal/20" />
                <div className="h-9 w-20 rounded-full bg-lettuce/25" />
              </div>
            </div>
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="bg-chocolate/30 border border-cream/15 rounded-2xl p-8 text-center text-xs font-sans text-cream/80">
          {t.menuStore.emptyFilter}
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 gap-3.5 items-stretch">
          {items.map((item) => {
            const isOpen = Boolean(openBreakdowns[item.listing_id]);
            const cardTarget = `dish-card-${item.listing_id}`;
            const isCardTargeted = activeTargetId === cardTarget;
            return (
              <div
                key={item.listing_id}
                data-agent-target={cardTarget}
                className={`relative overflow-hidden min-h-[212px] bg-cream text-charcoal rounded-2xl p-4 shadow-md flex flex-col justify-between gap-3 transition-all ${
                  isCardTargeted ? 'ring-4 ring-butter scale-[1.01]' : ''
                }`}
              >
                <div className={`transition-opacity duration-200 ${isOpen ? 'opacity-25' : 'opacity-100'}`}>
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

                  <h3 className="font-sans text-[17px] font-semibold tracking-tight leading-snug">{item.dish}</h3>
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
                  {(item.calories !== undefined || item.jain_safe) && (
                    <div className="flex flex-wrap items-center gap-1.5 mt-1.5 text-[10px] font-sans">
                      {item.calories !== undefined && (
                        <span className="px-2 py-0.5 rounded-full bg-charcoal/5 text-charcoal/70">
                          {item.calories} kcal · {item.protein_g ?? 0}
                          {t.menuStore.proteinSuffix}
                        </span>
                      )}
                      {item.jain_safe && (
                        <span className="px-2 py-0.5 rounded-full bg-lettuce/15 text-lettuce font-semibold">
                          {t.menuStore.jainTag}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                <div className={`transition-opacity duration-200 ${isOpen ? 'opacity-25' : 'opacity-100'}`}>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-charcoal/10">
                    <div>
                      <div className="flex items-baseline gap-1.5">
                        <span className="font-sans text-lg font-semibold tabular-nums">₹{item.grand_total}</span>
                        {item.coupon_discount > 0 && (
                          <span className="text-[10px] font-sans font-semibold px-1.5 py-0.5 rounded bg-lettuce/15 text-lettuce">
                            -₹{item.coupon_discount}
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        onClick={() => toggleBreakdown(item)}
                        className="inline-flex items-center gap-0.5 text-[10px] font-sans text-terracotta hover:underline"
                      >
                        {t.breakdown}
                        <ChevronDown size={11} />
                      </button>
                    </div>
                    {renderCartButton(item, 'dish-add')}
                  </div>
                </div>

                {/* In-Place Frosted Glass Breakdown Overlay (stays strictly inside this tile) */}
                <div
                  aria-hidden={!isOpen}
                  className={`absolute inset-0 z-20 rounded-2xl bg-ivory/88 backdrop-blur-xl border border-butter/60 p-3.5 flex flex-col justify-between transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none ${
                    isOpen
                      ? 'opacity-100 translate-y-0 scale-100 pointer-events-auto'
                      : 'opacity-0 translate-y-4 scale-[0.97] pointer-events-none'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <Receipt size={11} className="text-terracotta flex-shrink-0" />
                        <span className="text-[10px] font-sans font-bold uppercase tracking-wider text-terracotta">
                          {t.breakdown}
                        </span>
                      </div>
                      <h4 className="font-sans text-sm font-semibold tracking-tight text-charcoal truncate">
                        {item.dish}
                      </h4>
                    </div>
                    <button
                      type="button"
                      tabIndex={isOpen ? 0 : -1}
                      aria-label={`Close ${item.dish} breakdown`}
                      onClick={() => toggleBreakdown(item)}
                      className="w-7 h-7 rounded-full bg-charcoal/10 hover:bg-charcoal/20 text-charcoal flex items-center justify-center transition-colors flex-shrink-0"
                    >
                      <X size={13} />
                    </button>
                  </div>

                  <div className="rounded-xl bg-white/65 backdrop-blur-sm border border-charcoal/10 px-2.5 py-2 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] font-sans">
                    <div className="flex justify-between gap-1 text-charcoal/80">
                      <span className="truncate">{t.foodLabel}</span>
                      <span className="font-mono font-medium">₹{item.items_total}</span>
                    </div>
                    <div className="flex justify-between gap-1 text-charcoal/80">
                      <span className="truncate">{t.delivery}</span>
                      <span className="font-mono font-medium">₹{item.delivery_fee}</span>
                    </div>
                    <div className="flex justify-between gap-1 text-charcoal/80">
                      <span className="truncate">{t.platformFee}</span>
                      <span className="font-mono font-medium">₹{item.platform_fee}</span>
                    </div>
                    <div className="flex justify-between gap-1 text-charcoal/80">
                      <span className="truncate">{t.packaging}</span>
                      <span className="font-mono font-medium">₹{item.packaging_fee}</span>
                    </div>
                    <div className="flex justify-between gap-1 text-charcoal/80">
                      <span className="truncate">{t.taxGst}</span>
                      <span className="font-mono font-medium">₹{item.tax}</span>
                    </div>
                    {item.coupon_discount > 0 ? (
                      <div className="flex justify-between gap-1 text-lettuce font-semibold">
                        <span className="truncate">{t.discount}</span>
                        <span className="font-mono">-₹{item.coupon_discount}</span>
                      </div>
                    ) : (
                      <div />
                    )}
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-0.5">
                    <div>
                      <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/60 block leading-none">
                        {t.total}
                      </span>
                      <span className="font-sans text-base font-semibold tabular-nums text-charcoal leading-tight">
                        ₹{item.grand_total}
                      </span>
                    </div>
                    {renderCartButton(item, 'glass-add')}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
