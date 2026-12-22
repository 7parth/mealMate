import type { AppLanguage, SwiggyMcpMenuItem } from '../types';

const DEV_DIGITS: Record<string, string> = {
  '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
  '५': '5', '६': '6', '७': '7', '८': '8', '९': '9',
};

export function normalizeDigits(text: string): string {
  return text.replace(/[०-९]/g, (d) => DEV_DIGITS[d] ?? d);
}

export function detectLiveLanguage(text: string, fallback: AppLanguage): AppLanguage {
  if (/[\u0900-\u097F]/.test(text)) {
    const mrMarkers = ['मला', 'आहे', 'हवी', 'हवे', 'च्या आत', 'रुपयांच्या', 'रुपयांमध्ये', 'आणखी', 'पोळी', 'पोळ्या', 'दुसरा', 'पहिला', 'तिसरा'];
    if (mrMarkers.some((m) => text.includes(m))) return 'mr-IN';
    return 'hi-IN';
  }
  return fallback;
}

export function extractLiveBudget(text: string): number | null {
  const t = normalizeDigits(text);
  const en = t.match(/(?:budget|under|below|within|less\s+than|max)[\s:]*(?:rs\.?|₹)?\s*(\d+)/i);
  if (en) return Number(en[1]);
  const post = t.match(
    /(?:rs\.?|₹)?\s*(\d+)\s*(?:रुपये|रुपयों|रुपयां|रुपयांच्या|रुपयांमध्ये|रुपयांत|rupees|rs\.?|₹)?\s*(?:के\s*अंदर|के\s*नीचे|तक|से\s*कम|च्या\s*आत|च्या\s*खाली|पेक्षा\s*कमी|आत|खाली|मध्ये|में)/i
  );
  if (post) return Number(post[1]);
  const cur = t.match(/(?:rs\.?|₹)\s*(\d+)/i);
  return cur ? Number(cur[1]) : null;
}

const DISH_SYNONYMS: [string, string][] = [
  ['व्हेज बिर्याणी', 'veg biryani'],
  ['वेज बिरयानी', 'veg biryani'],
  ['चिकन बिर्याणी', 'chicken biryani'],
  ['चिकन बिरयानी', 'chicken biryani'],
  ['पनीर टिक्का', 'paneer tikka'],
  ['पनीर', 'paneer'],
  ['बिर्याणी', 'biryani'],
  ['बिरयानी', 'biryani'],
  ['मसाला डोसा', 'masala dosa'],
  ['डोसा', 'dosa'],
  ['इडली', 'idli'],
  ['पोळ्या', 'roti'],
  ['पोळी', 'roti'],
  ['रोटी', 'roti'],
  ['थाळी', 'thali'],
  ['थाली', 'thali'],
  ['समोसा', 'samosa'],
  ['चहा', 'tea'],
  ['चाय', 'tea'],
  ['नूडल्स', 'noodles'],
  ['बर्गर', 'burger'],
  ['पिझ्झा', 'pizza'],
  ['पिज़्ज़ा', 'pizza'],
];

export function extractLiveDishQuery(text: string): { query: string; canonicalTerms: string[]; isVague: boolean } {
  for (const [alias, eng] of DISH_SYNONYMS) {
    if (text.includes(alias)) {
      return { query: eng, canonicalTerms: eng.split(/\s+/), isVague: false };
    }
  }

  let cleaned = normalizeDigits(text)
    .replace(/(?:budget|under|below|within|less\s+than|max)[\s:]*(?:rs\.?|₹)?\s*\d+(?:\s*(?:rupees|rs\.?|रुपये|रुपयों|रुपयां))?/gi, ' ')
    .replace(/(?:rs\.?|₹)?\s*\d+\s*(?:रुपये|रुपयों|रुपयां|रुपयांच्या|रुपयांमध्ये|रुपयांत|rupees|rs\.?|₹)?\s*(?:के\s*अंदर|के\s*नीचे|तक|से\s*कम|च्या\s*आत|च्या\s*खाली|पेक्षा\s*कमी|आत|खाली|मध्ये|में)/gi, ' ')
    .replace(/(?:rs\.?|₹)\s*\d+/gi, ' ')
    .replace(/\b\d+\b/g, ' ') // Never send raw numbers like "150" as search keywords
    .replace(/\b(please|can you|i want to|i'd like to|i want|add|order|put|get me|show me|show|find|need|select|choose|pick)\b/gi, ' ')
    .replace(/\b(in|to|into)\s+(the\s+|my\s+)?(cart|card)\b/gi, ' ')
    .replace(/\b(lowest|cheapest|least|expensive|price|cost|option|result|one|this|that|it|them|me|my|cart|card|a|an|the|some|food|yes|no|ok|okay|keep|cancel|confirm)\b/gi, ' ')
    .replace(/[\u0900-\u097F]+/g, ' ') // strip leftover Devanagari filler words
    .replace(/\s+/g, ' ')
    .trim();

  if (!cleaned || cleaned.length < 3) {
    return { query: '', canonicalTerms: [], isVague: true };
  }

  const terms = cleaned
    .toLowerCase()
    .split(/\s+/)
    .filter((w) => w.length >= 2 && !['veg', 'non', 'with'].includes(w));

  return {
    query: cleaned,
    canonicalTerms: terms.length ? terms : [cleaned.toLowerCase()],
    isVague: false,
  };
}

export function extractLiveOrdinal(text: string): { index: number | null; quantity: number } {
  const t = normalizeDigits(text).toLowerCase().trim();

  let qty = 1;
  const qtyWord = t.match(/\b(two|three|four|five)\b/);
  if (qtyWord) {
    const map: Record<string, number> = { two: 2, three: 3, four: 4, five: 5 };
    qty = map[qtyWord[1]] ?? 1;
  }

  const patterns: [RegExp, number][] = [
    [/\b(first|1st|पहला|पहिला|पहली\s*वाली|option\s*1|number\s*1)\b/, 0],
    [/\b(second|2nd|दूसरा|दुसरा|दुसरा\s*वाला|दूसरी\s*वाली|option\s*2|number\s*2)\b/, 1],
    [/\b(third|3rd|तीसरा|तिसरा|तीसरा\s*वाला|option\s*3|number\s*3)\b/, 2],
    [/\b(fourth|4th|option\s*4|number\s*4)\b/, 3],
    [/\b(fifth|5th|option\s*5|number\s*5)\b/, 4],
    [/\b(last\s*one|last|आखिरी|शेवटचा)\b/, -1],
  ];

  for (const [pat, idx] of patterns) {
    if (pat.test(t)) return { index: idx, quantity: qty };
  }

  // Devanagari ordinal substring check (regex \b doesn't work for Devanagari)
  const devOrdinals: [string, number][] = [
    ['पहली वाली', 0], ['पहला', 0], ['पहिला', 0],
    ['दुसरा वाला', 1], ['दूसरा वाला', 1], ['दूसरी वाली', 1], ['दूसरा', 1], ['दुसरा', 1],
    ['तीसरा वाला', 2], ['तीसरा', 2], ['तिसरा', 2],
    ['आखिरी', -1], ['शेवटचा', -1],
  ];
  for (const [word, idx] of devOrdinals) {
    if (text.includes(word)) return { index: idx, quantity: qty };
  }

  if (/^[1-5]$/.test(t)) {
    return { index: Number(t) - 1, quantity: 1 };
  }

  return { index: null, quantity: qty };
}

export function filterAndSortLiveItems(
  rawItems: SwiggyMcpMenuItem[],
  canonicalTerms: string[],
  budget: number | null
): { within: SwiggyMcpMenuItem[]; nearestOver: SwiggyMcpMenuItem[] } {
  // Relevance filter: item name must match at least one canonical dish term
  const relevant = rawItems.filter((item) => {
    if (canonicalTerms.length === 0) return true;
    const nameLower = (item.name ?? '').toLowerCase();
    return canonicalTerms.some((term) => nameLower.includes(term));
  });

  const sorted = [...relevant].sort((a, b) => {
    const pA = typeof a.price === 'number' ? a.price : Number.POSITIVE_INFINITY;
    const pB = typeof b.price === 'number' ? b.price : Number.POSITIVE_INFINITY;
    if (pA !== pB) return pA - pB;
    return (Number(b.rating) || 0) - (Number(a.rating) || 0);
  });

  if (budget === null) {
    return { within: sorted, nearestOver: [] };
  }

  const within = sorted.filter((i) => typeof i.price === 'number' && i.price <= budget);
  const nearestOver = sorted.filter((i) => typeof i.price !== 'number' || i.price > budget);
  return { within, nearestOver };
}
