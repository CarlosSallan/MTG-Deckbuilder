import { useEffect, useId, useState, type KeyboardEvent } from "react";
import { api } from "../api";
import type { Card, SearchResult } from "../data";
import { getErrorText } from "../errors";
import { formatNumber, t } from "../settings";
import { ManaText } from "./Mana";

interface Props {
  label: string;
  placeholder: string;
  filter?: string; // added to what the user types, e.g. "is:commander"
  colors?: string;
  onPick: (card: Card) => void;
  onSeeAll?: (query: string) => void;
}

interface Found extends SearchResult {
  text: string; // what was searched, to not mix it with what is being typed
}

// Text box that suggests cards while typing
export default function CardPicker({ label, placeholder, filter = "", colors = "", onPick, onSeeAll }: Props) {
  const listId = useId();
  const [text, setText] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [active, setActive] = useState(0);
  const [error, setError] = useState("");
  const [isOpen, setIsOpen] = useState(false);

  const query = text.trim();
  let cards: Card[] = [];
  if (found && found.text === query) {
    cards = found.cards;
  }

  useEffect(() => {
    if (query.length < 2) {
      return;
    }
    let ignore = false;
    async function search() {
      let q = query;
      if (filter) {
        q = `${filter} (${query})`;
      }
      const params = new URLSearchParams({ q, colors, sort: "popularity", limit: "8" });
      try {
        const data = await api<SearchResult>("GET", `/cards/search?${params}`);
        if (!ignore) {
          setFound({ ...data, text: query });
          setActive(0);
          setError("");
        }
      } catch (e) {
        if (!ignore) {
          setError(getErrorText(e));
        }
      }
    }
    // Wait until the user stops typing
    const timer = setTimeout(search, 200);
    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [query, filter, colors]);

  function pick(card: Card) {
    onPick(card);
    setText("");
    setFound(null);
  }

  function handleKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      setIsOpen(false);
    }
    if (e.key === "ArrowDown" && cards.length > 0) {
      e.preventDefault();
      setActive((active + 1) % cards.length);
    }
    if (e.key === "ArrowUp" && cards.length > 0) {
      e.preventDefault();
      setActive((active + cards.length - 1) % cards.length);
    }
    if (e.key === "Enter") {
      e.preventDefault();
      if (isOpen && cards[active]) {
        pick(cards[active]);
      }
    }
  }

  const isShown = isOpen && query.length >= 2;
  let activeId;
  if (isShown && cards.length > 0) {
    activeId = `${listId}-${active}`;
  }

  return (
    <div className="picker" onBlur={() => setIsOpen(false)}>
      <input
        role="combobox"
        aria-label={label}
        aria-expanded={isShown}
        aria-controls={listId}
        aria-activedescendant={activeId}
        autoComplete="off"
        placeholder={placeholder}
        maxLength={200}
        value={text}
        onFocus={() => setIsOpen(true)}
        onKeyDown={handleKey}
        onChange={(e) => {
          setText(e.target.value);
          setIsOpen(true);
        }}
      />
      {isShown && (
        // Without preventDefault the input loses the focus before the click
        <div className="picker-list" onMouseDown={(e) => e.preventDefault()}>
          {error && <p className="field-error">{error}</p>}
          {!error && found?.text !== query && <p className="muted">{t("searching")}</p>}
          {!error && found?.text === query && cards.length === 0 && <p className="muted">{t("noSuggestions", { text: query })}</p>}
          <ul id={listId} role="listbox" aria-label={label}>
            {cards.map((card, i) => (
              <li
                key={card.id}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                onMouseEnter={() => setActive(i)}
                onClick={() => pick(card)}
              >
                <img src={card.image_small} alt="" />
                <span>
                  {card.name}
                  <small>{card.type_line}</small>
                </span>
                <span className="cost">
                  <ManaText text={card.mana_cost.split(" // ")[0]} />
                </span>
              </li>
            ))}
          </ul>
          {onSeeAll && cards.length > 0 && (
            <button
              type="button"
              className="link"
              onClick={() => {
                setIsOpen(false);
                onSeeAll(query);
              }}
            >
              {t("seeAll", { total: formatNumber(found!.total) })}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
