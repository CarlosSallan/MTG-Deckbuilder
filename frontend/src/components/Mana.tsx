import { COLORS } from "../data";

// Thin strip with the colors of a deck or a card
export function IdentityStrip({ colors }: { colors: string[] }) {
  let shown = COLORS.filter((color) => colors.includes(color));
  if (shown.length === 0) {
    shown = ["C"];
  }
  return (
    <span className="identity" aria-hidden="true">
      {shown.map((color) => (
        <span key={color} data-color={color} />
      ))}
    </span>
  );
}
