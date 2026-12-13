import { formatMoney, getCurrency } from "./settings";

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
