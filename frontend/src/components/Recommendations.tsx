import { useEffect, useState, type ReactNode } from "react";
import { api, wait } from "../api";
import { formatPrice, type Card, type Deck, type Recommendation, type RecommendationResult } from "../data";
import { getErrorText } from "../errors";
import { formatDate, formatMoney, formatPercent, getCurrency, t } from "../settings";
import type { TextKey } from "../texts";
import CardDialog from "./CardDialog";
import GoesWith from "./GoesWith";
import Notice from "./Notice";

type Result = RecommendationResult<Recommendation>;

const PAGE_SIZE = 9;
const PRICES = [1, 2, 5, 10, 25, 50];

// The API uses the same names
const CATEGORIES: TextKey[] = [
  "creatures", "planeswalkers", "battles", "instants", "sorceries", "artifacts", "enchantments", "lands",
];

interface Props {
  deck: Deck;
  colors: string;
  actions: (card: Card) => ReactNode;
}

// Cards that other decks with the same commander play. The ones that go well with the deck are first
export default function Recommendations({ deck, colors, actions }: Props) {
  const [category, setCategory] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isAdjusting, setIsAdjusting] = useState(false);
  const [error, setError] = useState("");
  const [openCard, setOpenCard] = useState<Card | null>(null);
  const currency = getCurrency();

  // It also asks again when the deck changes, because the added cards leave the list
  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    const params = new URLSearchParams({ currency, page: String(page), limit: String(PAGE_SIZE) });
    if (category) {
      params.set("category", category);
    }
    if (maxPrice) {
      params.set("max_price", maxPrice);
    }

    // While the API asks EDHREC about the new cards we come back for a better list.
    // It only changes at the end, so the cards don't move all the time.
    async function load() {
      setIsLoading(true);
      setError("");
      let isShown = false;
      try {
        while (!ignore) {
          const data = await api<Result>("GET", `/decks/${deck.id}/recommendations?${params}`);
          if (ignore) {
            return;
          }
          if (!isShown || data.meta.pending === 0) {
            setResult(data);
            setIsLoading(false);
            isShown = data.meta.missing.length === 0;
          }
          setIsAdjusting(data.meta.pending > 0);
          if (data.data.length === 0 && page > 1) {
            setPage(page - 1);
          }
          if (data.meta.pending === 0) {
            return;
          }
          await wait(2000);
        }
      } catch (e) {
        if (!ignore) {
          setError(getErrorText(e));
          setIsLoading(false);
        }
      }
    }

    load();
    return () => {
      ignore = true;
    };
  }, [deck.id, deck.cards, category, maxPrice, currency, page, attempt]);

  return (
    <div className="recommendations">
      <h2>{t("recommendations")}</h2>
      <p className="muted" role="status">
        {isAdjusting && t("adjusting")}
        {!isAdjusting && t("recommendationsHelp", { name: deck.commander.name })}
      </p>
      <div className="results-bar">
        <label>
          {t("type")}
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("allTypes")}</option>
            {CATEGORIES.map((name) => (
              <option key={name} value={name}>{t(name)}</option>
            ))}
          </select>
        </label>
        <label>
          {t("maxPrice")}
          <select
            value={maxPrice}
            onChange={(e) => {
              setMaxPrice(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("anyPrice")}</option>
            {PRICES.map((price) => (
              <option key={price} value={price}>{formatMoney(price)}</option>
            ))}
          </select>
        </label>
      </div>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!error && !result && <p className="muted" role="status">{t("loadingRecommendations")}</p>}
      {!error && result && (
        <Results result={result} isLoading={isLoading} page={page} onPage={setPage} onOpen={setOpenCard} actions={actions} />
      )}
      {openCard && (
        <CardDialog
          key={openCard.id}
          card={openCard}
          onClose={() => setOpenCard(null)}
          related={<GoesWith card={openCard} colors={colors} actions={actions} onOpen={setOpenCard} />}
        >
          {actions(openCard)}
        </CardDialog>
      )}
    </div>
  );
}

interface ResultsProps {
  result: Result;
  isLoading: boolean;
  page: number;
  onPage: (page: number) => void;
  onOpen: (card: Card) => void;
  actions: (card: Card) => ReactNode;
}

function Results({ result, isLoading, page, onPage, onOpen, actions }: ResultsProps) {
  const { total, sources, missing, pending } = result.meta;

  if (missing.includes("edhrec") && pending > 0) {
    return <p className="muted" role="status">{t("askingCommander")}</p>;
  }
  if (missing.includes("edhrec")) {
    return <Notice>{t("noRecommendations")}</Notice>;
  }

  let gridClass = "grid";
  if (isLoading) {
    gridClass = "grid loading";
  }

  return (
    <>
      {sources.map((source) => {
        if (!source.stale || !source.updated_at) {
          return null;
        }
        return (
          <Notice key={source.source}>
            {t("oldData", { source: source.source.toUpperCase(), date: formatDate(source.updated_at) })}
          </Notice>
        );
      })}
      {total === 0 && <p className="muted" role="status">{t("noMatchingRecommendations")}</p>}
      <div className={gridClass}>
        {result.data.map((card) => (
          <figure key={card.id}>
            <button type="button" className="card-button" aria-label={t("seeCard", { name: card.name })} onClick={() => onOpen(card)}>
              <img className="card" src={card.image_normal} alt={card.name} loading="lazy" />
            </button>
            <p className="rec-stats">
              {t("inDecks", { percent: formatPercent(card.inclusion) })}
              <br />
              <span className="muted">{t("synergy", { percent: formatPercent(card.synergy, true) })}</span>
              <br />
              {card.matches > 0 && t("matches", { count: card.matches })}
            </p>
            <figcaption>
              <span className="price">{formatPrice(card)}</span>
              {actions(card)}
            </figcaption>
          </figure>
        ))}
      </div>
      {total > PAGE_SIZE && (
        <div className="pages">
          <button type="button" className="quiet" disabled={page === 1} onClick={() => onPage(page - 1)}>
            {t("previous")}
          </button>
          <button type="button" className="quiet" disabled={page * PAGE_SIZE >= total} onClick={() => onPage(page + 1)}>
            {t("next")}
          </button>
        </div>
      )}
    </>
  );
}
