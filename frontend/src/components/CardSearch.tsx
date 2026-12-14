import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../api";
import { formatPrice, type Card, type SearchResult } from "../data";
import { getErrorText } from "../errors";
import { formatNumber, getCurrency, t } from "../settings";
import CardDialog from "./CardDialog";
import GoesWith from "./GoesWith";
import Notice from "./Notice";
import SyntaxGuide from "./SyntaxGuide";

const PAGE_SIZE = 24;

interface Props {
  query: string;
  onSearch: (query: string) => void;
  colors?: string; // only cards inside this color identity
  actions: (card: Card) => ReactNode;
}

export default function CardSearch({ query, onSearch, colors = "", actions }: Props) {
  const [text, setText] = useState(query);
  const [sort, setSort] = useState("popularity");
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<SearchResult | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [showGuide, setShowGuide] = useState(false);
  const [openCard, setOpenCard] = useState<Card | null>(null);

  // The API has one price for each currency
  let apiSort = sort;
  if (sort === "price") {
    apiSort = `price_${getCurrency()}`;
  }

  // The query can also change from outside: the back button or the quick search
  useEffect(() => {
    setText(query);
    setPage(1);
    setResult(null);
  }, [query]);

  // Nothing is shown until there is something to search
  useEffect(() => {
    if (!query) {
      return;
    }
    let ignore = false; // a slow answer must not replace a newer one
    const params = new URLSearchParams({ q: query, colors, sort: apiSort, page: String(page), limit: String(PAGE_SIZE) });
    setIsLoading(true);
    setError("");
    api<SearchResult>("GET", `/cards/search?${params}`)
      .then((data) => {
        if (!ignore) {
          setResult(data);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e));
        }
      })
      .finally(() => {
        if (!ignore) {
          setIsLoading(false);
        }
      });
    return () => {
      ignore = true;
    };
  }, [query, colors, apiSort, page, attempt]);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    search(text.trim());
  }

  function search(newQuery: string) {
    setShowGuide(false);
    setText(newQuery);
    onSearch(newQuery);
  }

  function changeSort(newSort: string) {
    setSort(newSort);
    setPage(1);
  }

  return (
    <div className="search">
      <form className="search-form" role="search" onSubmit={handleSubmit}>
        <input
          type="search"
          aria-label={t("searchCards")}
          placeholder={'o:"vigilance" colors:ug -art:dragon'}
          maxLength={300}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button>{t("search")}</button>
      </form>
      {(!query || showGuide) && <SyntaxGuide onPick={search} />}
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {query && !error && (
        <Results
          result={result}
          isLoading={isLoading}
          sort={sort}
          page={page}
          onSort={changeSort}
          onPage={setPage}
          showGuide={showGuide}
          onGuide={() => setShowGuide(!showGuide)}
          onOpen={setOpenCard}
          actions={actions}
        />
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
  result: SearchResult | null;
  isLoading: boolean;
  sort: string;
  page: number;
  showGuide: boolean;
  onSort: (sort: string) => void;
  onPage: (page: number) => void;
  onGuide: () => void;
  onOpen: (card: Card) => void;
  actions: (card: Card) => ReactNode;
}

function Results({ result, isLoading, sort, page, showGuide, onSort, onPage, onGuide, onOpen, actions }: ResultsProps) {
  if (!result) {
    return <p className="muted" role="status">{t("searching")}</p>;
  }

  const first = (page - 1) * PAGE_SIZE + 1;
  const last = first + result.cards.length - 1;
  const hasNext = last < result.total;

  let gridClass = "grid";
  if (isLoading) {
    gridClass = "grid loading";
  }

  return (
    <>
      {result.ignored.length > 0 && (
        <Notice>
          {t("ignoredStart")} <code>{result.ignored.join(" ")}</code> {t("ignoredEnd")}
        </Notice>
      )}
      <div className="results-bar">
        {result.total > 0 && (
          <span role="status">
            {t("resultRange", { first: formatNumber(first), last: formatNumber(last), total: formatNumber(result.total) })}
          </span>
        )}
        {result.total === 0 && <span role="status">{t("noResults")}</span>}
        <button type="button" className="link" aria-expanded={showGuide} onClick={onGuide}>
          {t("syntaxGuide")}
        </button>
        <label>
          {t("sortBy")}
          <select value={sort} onChange={(e) => onSort(e.target.value)}>
            <option value="popularity">{t("popularity")}</option>
            <option value="name">{t("name")}</option>
            <option value="cmc">{t("manaValue")}</option>
            <option value="price">{t("price")}</option>
          </select>
        </label>
      </div>
      <div className={gridClass}>
        {result.cards.map((card) => (
          <figure key={card.id}>
            <button type="button" className="card-button" aria-label={t("seeCard", { name: card.name })} onClick={() => onOpen(card)}>
              <img className="card" src={card.image_normal} alt={card.name} loading="lazy" />
            </button>
            <figcaption>
              <span className="price">{formatPrice(card)}</span>
              {actions(card)}
            </figcaption>
          </figure>
        ))}
      </div>
      {result.total > PAGE_SIZE && (
        <div className="pages">
          <button type="button" className="quiet" disabled={page === 1} onClick={() => onPage(page - 1)}>
            {t("previous")}
          </button>
          <button type="button" className="quiet" disabled={!hasNext} onClick={() => onPage(page + 1)}>
            {t("next")}
          </button>
        </div>
      )}
    </>
  );
}
