export interface DeckSummary {
  id: string;
  name: string;
  commander: string;
  image: string;
  color_identity: string[];
  total_cards: number;
}

export const DECK_SIZE = 100;
export const COLORS = ["W", "U", "B", "R", "G"];
