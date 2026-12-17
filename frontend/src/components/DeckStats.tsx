import { useEffect, useState } from "react";
import { api, wait } from "../api";
import { COLORS, isLand, type Analysis, type Deck, type DeckCard } from "../data";
import { getErrorText } from "../errors";
import { formatNumber, t } from "../settings";
import { ManaText } from "./Mana";
import Notice from "./Notice";
import PriceHistory from "./PriceHistory";
import TypeComparison from "./TypeComparison";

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

export default function DeckStats({ deck }: { deck: Deck }) {
  const { commander, cards } = deck;
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one

    // If the API has to ask EDHREC for the average deck we come back for it
    async function load() {
      setError("");
      try {
        while (!ignore) {
          const data = await api<Analysis>("GET", `/decks/${deck.id}/analysis`);
          if (ignore) {
            return;
          }
          setAnalysis(data);
          if (data.meta.pending === 0) {
            return;
          }
          await wait(2000);
        }
      } catch (e) {
        if (!ignore) {
          setError(getErrorText(e));
        }
      }
    }

    load();
    return () => {
      ignore = true;
    };
  }, [deck.id, deck.cards, attempt]);

  const curve = getCurve(cards);
  let averages = curve.map(() => 0);
  let averageCmc = null;
  if (analysis) {
    averages = analysis.data.curve.map((column) => Number(column.average));
    averageCmc = analysis.data.average_cmc.average;
  }
  const highest = Math.max(1, ...curve.map((column) => column.total), ...averages);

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
        {averageCmc !== null && (
          <p className="legend">
            <span className="deck-key" /> {t("yourDeck")}
            <span className="average-key" /> {t("averageWithCmc", { value: formatNumber(averageCmc) })}
          </p>
        )}
        <ol className="curve">
          {curve.map((column, i) => (
            <li key={column.label} tabIndex={0} aria-label={t("curveColumn", { value: column.label, total: column.total })}>
              {averages[i] > 0 && (
                <span className="curve-average" style={{ height: `calc((100% - 52px) * ${averages[i] / highest})` }} />
              )}
              <span className="curve-total">{column.total}</span>
              {column.total > 0 && (
                <span className="curve-bar" style={{ height: `calc((100% - 52px) * ${column.total / highest})` }} />
              )}
              <span className="curve-label">{column.label}</span>
              {(column.total > 0 || averages[i] > 0) && (
                <span className="tooltip">
                  <strong>{column.total}</strong> {t("curveTooltip", { value: column.label })}
                  <br />
                  {averageCmc !== null && t("averageHas", { count: averages[i] })}
                  {averageCmc !== null && <br />}
                  {column.names.slice(0, 6).join(", ")}
                  {column.names.length > 6 && <> {t("andMore", { count: column.names.length - 6 })}</>}
                </span>
              )}
            </li>
          ))}
        </ol>
      </section>
      {error && (
        <section>
          <Notice isError onRetry={() => setAttempt(attempt + 1)}>
            {error}
          </Notice>
        </section>
      )}
      {!error && analysis && <TypeComparison analysis={analysis} />}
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
      <PriceHistory deck={deck} />
    </div>
  );
}
