import { useEffect, useState } from "react";
import { api } from "../api";
import type { Deck, DeckPrice, PriceDay } from "../data";
import { getErrorText } from "../errors";
import { formatDay, formatMoney, formatPercent, getCurrency, t } from "../settings";
import Notice from "./Notice";

const ONE_DAY = 24 * 3600 * 1000;
const MAX_POINTS = 15; // with more days the points are too close, they only show on hover

function getDayNumber(date: string) {
  return new Date(date).getTime() / ONE_DAY;
}

// The limits are whole numbers, and wide enough so a change of cents looks small
function getLimits(history: PriceDay[]) {
  const prices = history.map((day) => day.price);
  const lowest = Math.min(...prices);
  const highest = Math.max(...prices);
  const space = Math.max(highest * 0.05, (highest - lowest) * 0.1);
  return { bottom: Math.max(0, Math.floor(lowest - space)), top: Math.ceil(highest + space) };
}

// Where each day goes, in % of the chart. The days without data leave a gap
function getPoints(history: PriceDay[]) {
  const { bottom, top } = getLimits(history);
  const firstDay = getDayNumber(history[0].date);
  const totalDays = getDayNumber(history[history.length - 1].date) - firstDay + 1;
  const width = 100 / totalDays;
  const points = history.map((day) => {
    const x = (getDayNumber(day.date) - firstDay + 0.5) * width;
    let height = 0;
    if (top > bottom) {
      height = ((day.price - bottom) / (top - bottom)) * 100;
    }
    // Near the sides the tooltip would go out of the screen
    let side = "";
    if (x < 35) {
      side = "from-left";
    }
    if (x > 65) {
      side = "from-right";
    }
    return { ...day, x, height, side };
  });
  return { points, width, totalDays, labels: [top, (top + bottom) / 2, bottom] };
}

function PriceChart({ history }: { history: PriceDay[] }) {
  const { points, width, totalDays, labels } = getPoints(history);
  let daysClass = "price-days";
  if (totalDays <= MAX_POINTS) {
    daysClass = "price-days with-points";
  }

  return (
    <div className="price-chart">
      <div className="price-labels" aria-hidden="true">
        {labels.map((value) => (
          <span key={value}>{formatMoney(value)}</span>
        ))}
      </div>
      <div className="price-plot">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <polyline points={points.map((point) => `${point.x},${100 - point.height}`).join(" ")} />
        </svg>
        <ol className={daysClass}>
          {points.map((point) => (
            <li
              key={point.date}
              tabIndex={0}
              aria-label={`${formatDay(point.date)}: ${formatMoney(point.price)}`}
              style={{ left: `${point.x - width / 2}%`, width: `${width}%` }}
            >
              <span className="price-point" style={{ bottom: `${point.height}%` }} />
              <span className={`tooltip ${point.side}`}>
                <strong>{formatMoney(point.price)}</strong> {formatDay(point.date)}
                {point.estimated > 0 && <br />}
                {point.estimated > 0 && t("estimatedPrices", { count: point.estimated })}
              </span>
            </li>
          ))}
        </ol>
      </div>
      <div className="price-dates" aria-hidden="true">
        <span>{formatDay(points[0].date)}</span>
        {points.length > 1 && <span>{formatDay(points[points.length - 1].date)}</span>}
      </div>
    </div>
  );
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
      {history.length > 0 && <PriceChart history={history} />}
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
