import { useEffect, useState } from "react";
import { api } from "../api";
import type { Deck, DeckPrice, PriceDay } from "../data";
import { getErrorText } from "../errors";
import { formatDay, formatMoney, formatPercent, getCurrency, t } from "../settings";
import LineChart from "./LineChart";
import Notice from "./Notice";

// The estimated days say how many cards used the price of an older day
function toPoints(history: PriceDay[]) {
  return history.map((day) => {
    let note = "";
    if (day.estimated > 0) {
      note = t("estimatedPrices", { count: day.estimated });
    }
    return { date: day.date, value: day.price, note };
  });
}

// What the cards of the deck cost each day, from the prices the API saves daily
export default function PriceHistory({ deck }: { deck: Deck }) {
  const currency = getCurrency();
  const [result, setResult] = useState<DeckPrice | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    setError("");
    api<DeckPrice>("GET", `/decks/${deck.id}/price?currency=${currency}&limit=5`)
      .then((data) => {
        if (!ignore) {
          setResult(data);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e));
        }
      });
    return () => {
      ignore = true;
    };
  }, [deck.id, deck.cards, currency, attempt]);

  if (error) {
    return (
      <section>
        <h2>{t("priceHistory")}</h2>
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      </section>
    );
  }
  // The prices of the other currency must not show with the new symbol
  if (!result || result.data.currency !== currency) {
    return (
      <section>
        <h2>{t("priceHistory")}</h2>
        <p className="muted" role="status">{t("loadingData")}</p>
      </section>
    );
  }

  const { price, change, change_percent, history, cards } = result.data;
  const { missing_days, without_price } = result.meta;

  return (
    <section>
      <h2>{t("priceHistory")}</h2>
      <p className="muted">{t("priceHistoryHelp")}</p>
      {history.length === 0 && <p role="status">{t("noPrices")}</p>}
      {history.length > 0 && (
        <p className="price-now">
          <strong>{formatMoney(price)}</strong>
          {history.length > 1 && (
            <span className="muted">
              {formatMoney(change, true)}
              {change_percent !== null && ` (${formatPercent(change_percent / 100, true, 2)})`}{" "}
              {t("sinceDay", { date: formatDay(history[0].date) })}
            </span>
          )}
        </p>
      )}
      {history.length > 0 && <LineChart points={toPoints(history)} format={(value) => formatMoney(value)} />}
      {history.length > 0 && missing_days.length > 0 && (
        <p className="muted">
          {t("missingDays", { days: missing_days.slice(0, 5).map(formatDay).join(", ") })}
          {missing_days.length > 5 && ` ${t("andMore", { count: missing_days.length - 5 })}`}
        </p>
      )}
      {cards.length > 0 && (
        <table className="price-table">
          <thead>
            <tr>
              <th scope="col">{t("mostExpensive")}</th>
              <th scope="col">{t("price")}</th>
              <th scope="col">{t("priceChange")}</th>
            </tr>
          </thead>
          <tbody>
            {cards.map((card) => (
              <tr key={card.id}>
                <th scope="row">{card.name}</th>
                <td>{formatMoney(card.price)}</td>
                <td>{formatMoney(card.change, true)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {history.length > 0 && without_price.length > 0 && (
        <p className="muted">
          {t("withoutPrice", { names: without_price.slice(0, 5).join(", ") })}
          {without_price.length > 5 && ` ${t("andMore", { count: without_price.length - 5 })}`}
        </p>
      )}
    </section>
  );
}
