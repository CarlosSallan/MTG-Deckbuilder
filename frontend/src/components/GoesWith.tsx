import { useEffect, useState, type ReactNode } from "react";
import { api, wait } from "../api";
import { formatPrice, type Card, type RecommendationResult, type RelatedCard } from "../data";
import { getErrorText } from "../errors";
import { formatNumber, formatPercent, t } from "../settings";
import Notice from "./Notice";

interface Props {
  card: Card;
  colors?: string; // only cards inside this color identity
  actions: (card: Card) => ReactNode;
  onOpen: (card: Card) => void;
}

// The 10 cards that are played the most with this one
export default function GoesWith({ card, colors = "", actions, onOpen }: Props) {
  const [result, setResult] = useState<RecommendationResult<RelatedCard> | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;
    const params = new URLSearchParams({ colors, limit: "10" });

    // The first time the API has to ask EDHREC, so we come back until it has the answer
    async function load() {
      setError("");
      try {
        while (!ignore) {
          const data = await api<RecommendationResult<RelatedCard>>("GET", `/cards/${card.id}/recommendations?${params}`);
          if (ignore) {
            return;
          }
          setResult(data);
          if (data.meta.pending === 0) {
            return;
          }
          await wait(1500);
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
  }, [card.id, colors, attempt]);

  let isEmpty = true;
  let isAsking = true;
  if (result) {
    isEmpty = result.data.length === 0;
    isAsking = result.meta.pending > 0;
  }

  return (
    <section className="goes-with">
      <h2>{t("goesWith")}</h2>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!error && isEmpty && isAsking && <p className="muted" role="status">{t("askingCard")}</p>}
      {!error && result && isEmpty && !isAsking && (
        <p className="muted" role="status">
          {result.meta.missing.length > 0 && t("noGoesWith")}
          {result.meta.missing.length === 0 && t("noGoesWithInColors")}
        </p>
      )}
      <div className="grid">
        {result?.data.map((related) => (
          <figure key={related.id}>
            <button type="button" className="card-button" aria-label={t("seeCard", { name: related.name })} onClick={() => onOpen(related)}>
              <img className="card" src={related.image_normal} alt={related.name} loading="lazy" />
            </button>
            <p className="rec-stats">
              {t("inDecks", { percent: formatPercent(related.inclusion) })}
              <br />
              <span className="muted">{t("lift", { count: formatNumber(Number(related.lift.toFixed(1))) })}</span>
            </p>
            <figcaption>
              <span className="price">{formatPrice(related)}</span>
              {actions(related)}
            </figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}
