import type { CommanderTrend as Trend } from "../data";
import { formatMoney, formatNumber, t } from "../settings";
import LineChart, { type ChartPoint } from "./LineChart";

// How many decks a commander had each day, and what it cost
export default function CommanderTrend({ trend }: { trend: Trend | undefined }) {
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
  for (const day of trend.history) {
    if (day.price !== null) {
      prices.push({ date: day.date, value: day.price });
    }
    decks.push({ date: day.date, value: day.num_decks, note: t("rankOn", { rank: day.rank }) });
  }

  return (
    <section className="trend">
      <h3>{t("priceAndPopularity")}</h3>
      <p className="muted">{t("commanderTrendHelp")}</p>
      <div className="trend-charts">
        <div>
          <h4>{t("decksOnEdhrec")}</h4>
          <LineChart points={decks} format={formatNumber} />
        </div>
        <div>
          <h4>{t("price")}</h4>
          <LineChart points={prices} format={(value) => formatMoney(value)} />
        </div>
      </div>
    </section>
  );
}
