import { COLORS, isLand, type Card, type DeckCard } from "../data";
import { t } from "../settings";
import { ManaText } from "./Mana";

const LAST_VALUE = 7; // 7 and more go together

function getCurve(cards: DeckCard[]) {
  const columns = [];
  for (let value = 0; value <= LAST_VALUE; value++) {
    const inColumn = cards.filter((c) => !isLand(c) && Math.min(c.cmc, LAST_VALUE) === value);
    let label = String(value);
    if (value === LAST_VALUE) {
      label = `${value}+`;
    }
    let total = 0;
    for (const card of inColumn) {
      total += card.qty;
    }
    columns.push({ label, total, names: inColumn.map((c) => c.name) });
  }
  return columns;
}

// How many times each color appears in the costs. {W/U} counts for both
export function countSymbols(cards: DeckCard[], color: string) {
  let total = 0;
  for (const card of cards) {
    for (const symbol of card.mana_cost.split("}")) {
      if (symbol.includes(color)) {
        total += card.qty;
      }
    }
  }
  return total;
}

export default function DeckStats({ commander, cards }: { commander: Card; cards: DeckCard[] }) {
  const curve = getCurve(cards);
  const highest = Math.max(1, ...curve.map((column) => column.total));

  const symbols = COLORS.filter((color) => commander.color_identity.includes(color)).map((color) => ({
    color,
    total: countSymbols(cards, color),
  }));
  const mostSymbols = Math.max(1, ...symbols.map((s) => s.total));

  return (
    <div className="stats">
      <section>
        <h2>{t("manaCurve")}</h2>
        <p className="muted">{t("manaCurveHelp")}</p>
        <ol className="curve">
          {curve.map((column) => (
            <li key={column.label} tabIndex={0} aria-label={t("curveColumn", { value: column.label, total: column.total })}>
              <span className="curve-total">{column.total}</span>
              {column.total > 0 && (
                <span className="curve-bar" style={{ height: `calc((100% - 52px) * ${column.total / highest})` }} />
              )}
              <span className="curve-label">{column.label}</span>
              {column.names.length > 0 && (
                <span className="tooltip">
                  <strong>{column.total}</strong> {t("curveTooltip", { value: column.label })}
                  <br />
                  {column.names.slice(0, 6).join(", ")}
                  {column.names.length > 6 && <> {t("andMore", { count: column.names.length - 6 })}</>}
                </span>
              )}
            </li>
          ))}
        </ol>
      </section>
      {symbols.length > 0 && (
        <section>
          <h2>{t("costColors")}</h2>
          <p className="muted">{t("costColorsHelp")}</p>
          <ul className="symbols">
            {symbols.map((s) => (
              <li key={s.color}>
                <ManaText text={`{${s.color}}`} />
                <span className="symbols-bar" style={{ width: `${(s.total / mostSymbols) * 100}%` }} />
                <span>{s.total}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
