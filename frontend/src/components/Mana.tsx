import { COLORS } from "../data";

const SYMBOLS_URL = "https://svgs.scryfall.io/card-symbols";

// Writes a text changing {W}, {2}, {T}... for its symbol
export function ManaText({ text }: { text: string }) {
  const parts = text.split(/(\{[^}]+\})/);
  return (
    <>
      {parts.map((part, i) => {
        if (!part.startsWith("{")) {
          return part;
        }
        const name = part.slice(1, -1).replaceAll("/", "");
        return <img key={i} className="symbol" src={`${SYMBOLS_URL}/${name}.svg`} alt={part} />;
      })}
    </>
  );
}

// In the order of the game, and "C" when there are no colors
export function getShownColors(colors: string[]) {
  const shown = COLORS.filter((color) => colors.includes(color));
  if (shown.length === 0) {
    return ["C"];
  }
  return shown;
}

// Thin strip with the colors of a deck or a card
export function IdentityStrip({ colors }: { colors: string[] }) {
  return (
    <span className="identity" aria-hidden="true">
      {getShownColors(colors).map((color) => (
        <span key={color} data-color={color} />
      ))}
    </span>
  );
}
