import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api";
import CardDialog from "../components/CardDialog";
import CommanderTrend from "../components/CommanderTrend";
import { ManaText } from "../components/Mana";
import Notice from "../components/Notice";
import { COLORS, describeCorrelation, type Commander, type CommanderTrend as Trend, type CommanderTrends } from "../data";
import { getErrorText } from "../errors";
import { formatDate, formatDay, formatNumber, formatPercent, getCurrency, t } from "../settings";

type SortBy = "rank" | "rising" | "falling";

function getRankChange(trend: Trend | undefined) {
  if (!trend) {
    return 0;
  }
  return trend.rank_change;
}

function sortCommanders(commanders: Commander[], trends: Map<string, Trend>, sortBy: SortBy) {
  const sorted = [...commanders];
  sorted.sort((a, b) => {
    let difference = 0;
    if (sortBy === "rising") {
      difference = getRankChange(trends.get(b.id)) - getRankChange(trends.get(a.id));
    }
    if (sortBy === "falling") {
      difference = getRankChange(trends.get(a.id)) - getRankChange(trends.get(b.id));
    }
    if (difference !== 0) {
      return difference;
    }
    return a.rank - b.rank;
  });
  return sorted;
}

function getRankText(change: number) {
  if (change > 0) {
    return t("rankUp", { count: change });
  }
  if (change < 0) {
    return t("rankDown", { count: -change });
  }
  return t("rankSame");
}

// Under each commander: places up or down, and how its decks and price changed
function TrendLine({ trend }: { trend: Trend | undefined }) {
  if (!trend) {
    return null;
  }
  return (
    <p className="trend-line">
      <strong>{getRankText(trend.rank_change)}</strong>
      {trend.decks_change_percent !== null && (
        <span>{t("decksChange", { value: formatPercent(trend.decks_change_percent / 100, true, 1) })}</span>
      )}
      {trend.price_change_percent !== null && (
        <span>{t("priceChangeShort", { value: formatPercent(trend.price_change_percent / 100, true, 1) })}</span>
      )}
    </p>
  );
}

export default function Explorer() {
  const currency = getCurrency();
  const [colors, setColors] = useState<string[]>([]);
  const [sortBy, setSortBy] = useState<SortBy>("rank");
  const [commanders, setCommanders] = useState<Commander[] | null>(null);
  const [trends, setTrends] = useState<CommanderTrends | null>(null);
  const [date, setDate] = useState("");
  const [error, setError] = useState("");
  const [trendError, setTrendError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [openCard, setOpenCard] = useState<Commander | null>(null);

  const filter = colors.join("");

  useEffect(() => {
    let ignore = false;
    setError("");
    api<{ date: string; commanders: Commander[] }>("GET", `/commanders?limit=100&colors=${filter}`)
      .then((data) => {
        if (!ignore) {
          setCommanders(data.commanders);
          setDate(data.date);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e, { 404: t("noRanking") }));
        }
      });
    return () => {
      ignore = true;
    };
  }, [filter, attempt]);

  // The trends come apart because they take longer
  useEffect(() => {
    let ignore = false;
    setTrendError("");
    api<CommanderTrends>("GET", `/analytics/commanders/trends?limit=100&colors=${filter}&currency=${currency}`)
      .then((data) => {
        if (!ignore) {
          setTrends(data);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setTrendError(getErrorText(e));
        }
      });
    return () => {
      ignore = true;
    };
  }, [filter, currency, attempt]);

  function toggleColor(color: string) {
    if (colors.includes(color)) {
      setColors(colors.filter((c) => c !== color));
    } else {
      setColors([...colors, color]);
    }
  }

  const byId = new Map<string, Trend>();
  if (trends) {
    for (const trend of trends.data.commanders) {
      byId.set(trend.id, trend);
    }
  }
  let sorted = commanders;
  if (commanders) {
    sorted = sortCommanders(commanders, byId, sortBy);
  }

  return (
    <>
      <h1>{t("mostPlayed")}</h1>
      <p className="muted">
        {t("mostPlayedSource")} {date && t("updatedOn", { date: formatDate(date) })}
      </p>
      <div className="explorer-filters">
        <div className="color-filter" role="group" aria-label={t("colorFilter")}>
          <span className="muted">{t("colors")}</span>
          {[...COLORS, "C"].map((color) => (
            <button key={color} type="button" aria-pressed={colors.includes(color)} onClick={() => toggleColor(color)}>
              <ManaText text={`{${color}}`} />
            </button>
          ))}
          {colors.length > 0 && (
            <button type="button" className="link" onClick={() => setColors([])}>
              {t("allColors")}
            </button>
          )}
        </div>
        <label>
          {t("sortBy")}{" "}
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value as SortBy)}>
            <option value="rank">{t("sortRank")}</option>
            <option value="rising">{t("sortRising")}</option>
            <option value="falling">{t("sortFalling")}</option>
          </select>
        </label>
      </div>
      {trends && trends.meta.available_from && (
        <div className="correlations">
          <p className="muted">{t("trendsSince", { date: formatDay(trends.meta.available_from) })}</p>
          <p>
            {t("popularVsPrice")} {describeCorrelation(trends.data.correlation.decks_vs_price)}
          </p>
          <p>
            {t("risingVsPrice")} {describeCorrelation(trends.data.correlation.decks_change_vs_price_change)}
          </p>
        </div>
      )}
      {trendError && <p className="muted">{t("noTrends")}</p>}
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!commanders && !error && <p className="muted">{t("loadingRanking")}</p>}
      {commanders?.length === 0 && <Notice>{t("noCommanders")}</Notice>}
      <div className="grid">
        {sorted?.map((c) => (
          <figure key={c.id}>
            <button type="button" className="card-button" aria-label={t("seeCard", { name: c.name })} onClick={() => setOpenCard(c)}>
              <img className="card" src={c.image_normal} alt={c.name} loading="lazy" />
            </button>
            <figcaption className="commander-caption">
              <span>
                <strong>{c.rank}</strong> · {t("deckCount", { count: formatNumber(c.num_decks) })}
              </span>
              <Link className="button build-deck" to={`/decks?commander=${c.id}`}>
                <span aria-hidden="true">+</span> {t("buildDeck")}
              </Link>
            </figcaption>
            <TrendLine trend={byId.get(c.id)} />
          </figure>
        ))}
      </div>
      {openCard && (
        <CardDialog card={openCard} onClose={() => setOpenCard(null)} trend={<CommanderTrend trend={byId.get(openCard.id)} />}>
          <Link className="button build-deck" to={`/decks?commander=${openCard.id}`}>
            <span aria-hidden="true">+</span> {t("buildDeck")}
          </Link>
        </CardDialog>
      )}
    </>
  );
}
