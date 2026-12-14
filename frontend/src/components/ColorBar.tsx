import { COLOR_TITLES, isLand, type Deck, type DeckCard } from "../data";
import { t } from "../settings";
import { countSymbols } from "./DeckStats";
import { getShownColors, ManaText } from "./Mana";

function hasColor(card: DeckCard, color: string) {
  if (color !== "C") {
    return card.colors.includes(color);
  }
  if (isLand(card)) {
    return false;
  }
  return card.colors.length === 0;
}

function countColorCards(cards: DeckCard[], color: string) {
  let total = 0;
  for (const card of cards) {
    if (hasColor(card, color)) {
      total += card.qty;
    }
  }
  return total;
}

// Line with the symbol of each color of the deck. The details are shown on hover
export default function ColorBar({ deck }: { deck: Deck }) {
  return (
    <ul className="color-bar">
      {getShownColors(deck.commander.color_identity).map((color) => {
        const title = t(COLOR_TITLES[color]);
        const cards = t("colorCards", { count: countColorCards(deck.cards, color) });
        const symbols = t("colorSymbols", { count: countSymbols(deck.cards, color) });
        return (
          <li key={color} data-color={color} tabIndex={0} aria-label={`${title}. ${cards}. ${symbols}`}>
            <ManaText text={`{${color}}`} />
            <span className="tooltip">
              <strong>{title}</strong>
              <br />
              {cards}
              <br />
              {symbols}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
