import { formatMoney, formatNumber, getCurrency, t } from "./settings";
import type { TextKey } from "./texts";

export interface Card {
  id: string;
  name: string;
  mana_cost: string;
  cmc: number;
  type_line: string;
  oracle_text: string;
  colors: string[];
  color_identity: string[];
  image_small: string;
  image_normal: string;
  price_usd: number | null;
  price_eur: number | null;
}

export interface Commander extends Card {
  rank: number;
  num_decks: number;
}

export interface DeckCard extends Card {
  qty: number;
}

export interface Deck {
  id: string;
  name: string;
  commander: Card;
  cards: DeckCard[];
  total_cards: number;
}

export interface DeckSummary {
  id: string;
  name: string;
  commander: string;
  image: string;
  color_identity: string[];
  total_cards: number;
}

export interface SearchResult {
  total: number;
  ignored: string[]; // filters the API did not understand
  cards: Card[];
}

export interface Recommendation extends Card {
  inclusion: number; // part of the decks of the commander that play it, from 0 to 1
  synergy: number; // how much more than in other decks of the same colors
  matches: number; // how many cards of the deck go well with it
}

export interface RelatedCard extends Card {
  inclusion: number; // part of the decks with the first card that also play this one
  lift: number; // how many times more than by chance
}

export interface Source {
  source: string;
  updated_at: string | null;
  stale: boolean;
}

export interface RecommendationResult<T> {
  data: T[];
  // pending: how many cards the API is still asking EDHREC for
  meta: { total: number; sources: Source[]; missing: string[]; pending: number };
}

// The average is null when EDHREC has no data
interface Comparison {
  deck: number;
  average: number | null;
}

export interface Analysis {
  data: {
    average_cmc: { deck: number | null; average: number | null };
    types: (Comparison & { type: TextKey })[];
    curve: (Comparison & { cmc: number })[];
  };
  meta: { sources: Source[]; missing: string[]; pending: number };
}

export interface PriceDay {
  date: string;
  price: number;
  estimated: number; // cards without a price that day, they use the last one we had
}

export interface DeckPrice {
  data: {
    currency: string;
    price: number | null;
    change: number | null; // from the first day to the last one
    change_percent: number | null;
    history: PriceDay[];
    cards: { id: string; name: string; qty: number; price: number; change: number }[]; // the most expensive first
  };
  meta: { missing_days: string[]; without_price: string[] };
}

// r goes from -1 to 1. n is how many points were compared
export interface Correlation {
  r: number | null;
  n: number;
}

export interface CommanderTrend {
  id: string;
  rank: number;
  rank_change: number; // positive when it goes up in the ranking
  num_decks: number;
  decks_change_percent: number | null;
  price: number | null;
  price_change_percent: number | null;
  history: { date: string; rank: number; num_decks: number; price: number | null }[];
}

export interface CommanderTrends {
  data: {
    correlation: { decks_vs_price: Correlation; decks_change_vs_price_change: Correlation };
    commanders: CommanderTrend[];
  };
  meta: { available_from: string | null };
}

export interface CardTrend {
  data: {
    price_change_percent: number | null;
    decks_change_percent: number | null;
    correlation: Correlation;
    // num_decks: decks of the saved commanders that play it, of_commanders: how many commanders we saved that day
    history: { date: string; price: number | null; num_decks: number; of_commanders: number }[];
  };
}

export interface Alert {
  type: "banned" | "price_up" | "price_down";
  card: { id: string; name: string };
  decks: { id: string; name: string }[];
  old_price?: number;
  new_price?: number;
  change_percent?: number;
}

export interface AlertResult {
  data: Alert[];
  meta: { compared_from: string | null; missing: string[] };
}

export interface UsageRow {
  requests: number;
  client_errors: number; // 4xx
  server_errors: number; // 5xx
  error_rate: number; // from 0 to 1
  median_ms: number;
  p95_ms: number;
}

export interface Usage {
  data: {
    total: UsageRow | null;
    routes: (UsageRow & { method: string; route: string })[];
    users: (UsageRow & { user_id: string; username: string | null })[];
    days: (UsageRow & { date: string })[];
  };
}

// What a correlation means, in words
export function describeCorrelation(correlation: Correlation) {
  const { r } = correlation;
  if (r === null) {
    return t("correlationUnknown");
  }
  const value = formatNumber(r);
  const size = Math.abs(r);
  if (size < 0.2) {
    return t("correlationNone", { r: value });
  }
  let strength = t("strengthWeak");
  if (size >= 0.5) {
    strength = t("strengthMedium");
  }
  if (size >= 0.8) {
    strength = t("strengthStrong");
  }
  if (r > 0) {
    return t("correlationSame", { r: value, strength });
  }
  return t("correlationOpposite", { r: value, strength });
}

export const DECK_SIZE = 100;
export const COLORS = ["W", "U", "B", "R", "G"];

// Price in the currency of the user
function getPrice(card: Card) {
  if (getCurrency() === "eur") {
    return card.price_eur;
  }
  return card.price_usd;
}

export function formatPrice(card: Card) {
  return formatMoney(getPrice(card));
}

// Cards without a price count as 0
export function getDeckPrice(deck: Deck) {
  let total = Number(getPrice(deck.commander));
  for (const card of deck.cards) {
    total += Number(getPrice(card)) * card.qty;
  }
  return total;
}

function getFrontType(card: Card) {
  return card.type_line.split("//")[0];
}

// Same rules as the API
export function canBeCommander(card: Card) {
  const type = getFrontType(card);
  if (type.includes("Legendary") && /Creature|Vehicle|Spacecraft/.test(type)) {
    return true;
  }
  return card.oracle_text.includes("can be your commander");
}

export function canRepeat(card: Card) {
  return card.type_line.startsWith("Basic") || card.oracle_text.includes("A deck can have any number of cards named");
}

// Land and Creature go first so an "Artifact Creature" counts as a creature.
const TYPES: [string, TextKey][] = [
  ["Land", "lands"],
  ["Creature", "creatures"],
  ["Planeswalker", "planeswalkers"],
  ["Battle", "battles"],
  ["Instant", "instants"],
  ["Sorcery", "sorceries"],
  ["Artifact", "artifacts"],
  ["Enchantment", "enchantments"],
];

// The titles are keys of texts.ts
function getTypeTitle(card: Card): TextKey {
  const frontType = getFrontType(card);
  for (const [type, title] of TYPES) {
    if (frontType.includes(type)) {
      return title;
    }
  }
  return "other";
}

export function isLand(card: Card) {
  return getTypeTitle(card) === "lands";
}

export const COLOR_TITLES: Record<string, TextKey> = {
  W: "white", U: "blue", B: "black", R: "red", G: "green", C: "colorless",
};

function getColorTitle(card: Card): TextKey {
  if (isLand(card)) {
    return "lands";
  }
  if (card.colors.length === 0) {
    return "colorless";
  }
  if (card.colors.length > 1) {
    return "multicolor";
  }
  return COLOR_TITLES[card.colors[0]];
}

export type GroupBy = "type" | "cmc" | "color";
export type SortBy = "name" | "cmc" | "price";

// Order of the groups on the screen
const TITLE_ORDER: TextKey[] = [
  "manaValueOf", "creatures", "planeswalkers", "battles", "instants", "sorceries", "artifacts", "enchantments",
  "white", "blue", "black", "red", "green", "multicolor", "colorless", "other", "lands",
];

export interface CardGroup {
  title: TextKey;
  value: number; // only for the groups by mana value
  cards: DeckCard[];
}

function compareCards(a: Card, b: Card, sortBy: SortBy) {
  let difference = 0;
  if (sortBy === "cmc") {
    difference = a.cmc - b.cmc;
  }
  if (sortBy === "price") {
    difference = Number(getPrice(b)) - Number(getPrice(a));
  }
  if (difference !== 0) {
    return difference;
  }
  return a.name.localeCompare(b.name);
}

function getGroup(card: Card, groupBy: GroupBy): CardGroup {
  if (groupBy === "cmc" && !isLand(card)) {
    return { title: "manaValueOf", value: card.cmc, cards: [] };
  }
  if (groupBy === "color") {
    return { title: getColorTitle(card), value: 0, cards: [] };
  }
  return { title: getTypeTitle(card), value: 0, cards: [] };
}

export function groupCards(cards: DeckCard[], groupBy: GroupBy, sortBy: SortBy) {
  const groups: CardGroup[] = [];
  for (const card of cards) {
    const newGroup = getGroup(card, groupBy);
    let group = groups.find((g) => g.title === newGroup.title && g.value === newGroup.value);
    if (!group) {
      group = newGroup;
      groups.push(group);
    }
    group.cards.push(card);
  }

  for (const group of groups) {
    group.cards.sort((a, b) => compareCards(a, b, sortBy));
  }
  return groups.sort((a, b) => {
    const difference = TITLE_ORDER.indexOf(a.title) - TITLE_ORDER.indexOf(b.title);
    if (difference !== 0) {
      return difference;
    }
    return a.value - b.value;
  });
}

export function countCards(cards: DeckCard[]) {
  let total = 0;
  for (const card of cards) {
    total += card.qty;
  }
  return total;
}
