import { useEffect, useState } from "react";
import { api } from "../api";
import { describeCorrelation, type Card, type CardTrend as Trend } from "../data";
import { getErrorText } from "../errors";
import { formatMoney, formatNumber, getCurrency, t } from "../settings";
import LineChart, { type ChartPoint } from "./LineChart";
import Notice from "./Notice";

// The price and the popularity of a card each day, one chart for each
export default function CardTrend({ card }: { card: Card }) {
  const currency = getCurrency();
  const [trend, setTrend] = useState<Trend | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    setError("");
    setTrend(null);
    api<Trend>("GET", `/analytics/cards/${card.id}/trend?currency=${currency}`)
      .then((data) => {
        if (!ignore) {
          setTrend(data);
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
  }, [card.id, currency, attempt]);

  if (error) {
    return (
      <section className="trend">
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      </section>
    );
  }
  if (!trend) {
    return (
      <section className="trend">
        <h3>{t("priceAndPopularity")}</h3>
        <p className="muted" role="status">{t("loadingData")}</p>
      </section>
    );
  }

  const prices: ChartPoint[] = [];
  const decks: ChartPoint[] = [];
  let commanders = 0;
  for (const day of trend.data.history) {
    if (day.price !== null) {
      prices.push({ date: day.date, value: day.price });
    }
    decks.push({ date: day.date, value: day.num_decks });
    commanders = day.of_commanders;
  }

  return (
    <section className="trend">
      <h3>{t("priceAndPopularity")}</h3>
      <p className="muted">{t("cardTrendHelp", { count: commanders })}</p>
      <div className="trend-charts">
        <div>
          <h4>{t("price")}</h4>
          <LineChart points={prices} format={(value) => formatMoney(value)} />
        </div>
        <div>
          <h4>{t("decksWithIt")}</h4>
          <LineChart points={decks} format={formatNumber} />
        </div>
      </div>
      <p>
        {t("cardCorrelation")} {describeCorrelation(trend.data.correlation)}
      </p>
    </section>
  );
}
