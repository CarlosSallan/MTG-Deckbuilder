import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api } from "../api";
import CardDialog from "../components/CardDialog";
import CardPicker from "../components/CardPicker";
import CardSearch from "../components/CardSearch";
import ColorBar from "../components/ColorBar";
import DeckStats from "../components/DeckStats";
import Dialog from "../components/Dialog";
import GoesWith from "../components/GoesWith";
import { ManaText } from "../components/Mana";
import Notice from "../components/Notice";
import Recommendations from "../components/Recommendations";
import {
  canRepeat, countCards, DECK_SIZE, formatPrice, getDeckPrice, groupCards, isLand,
  type Card, type CardGroup, type Deck, type DeckCard, type GroupBy, type SortBy,
} from "../data";
import { getErrorText } from "../errors";
import { formatMoney, formatNumber, t } from "../settings";

function getGroupTitle(group: CardGroup) {
  return t(group.title, { value: group.value });
}

interface Message {
  text: string;
  isError: boolean;
}

export default function DeckBuilder() {
  const { id } = useParams();
  const [deck, setDeck] = useState<Deck | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setError("");
    api<Deck>("GET", `/decks/${id}`)
      .then(setDeck)
      .catch((e) => setError(getErrorText(e, { 404: t("deckNotFound") })));
  }, [id, attempt]);

  if (error) {
    return (
      <>
        <h1>{t("deckNotOpened")}</h1>
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
        <Link to="/decks">{t("goToDecks")}</Link>
      </>
    );
  }
  if (!deck) {
    return <p className="muted">{t("loadingDeck")}</p>;
  }
  return <Editor deck={deck} onChange={setDeck} />;
}

function Editor({ deck, onChange }: { deck: Deck; onChange: (deck: Deck) => void }) {
  const [view, setView] = useState("list");
  const [groupBy, setGroupBy] = useState<GroupBy>("type");
  const [sortBy, setSortBy] = useState<SortBy>("name");
  const [preview, setPreview] = useState<Card>(deck.commander);
  const [openCard, setOpenCard] = useState<Card | null>(null);
  const [panel, setPanel] = useState(""); // "search", "recommendations" or closed
  const [query, setQuery] = useState("");
  const [message, setMessage] = useState<Message | null>(null);
  const queue = useRef(Promise.resolve());

  const isFull = deck.total_cards >= DECK_SIZE;
  // The commander goes first, in its own group
  const commanderGroup: CardGroup = { title: "commander", value: 0, cards: [{ ...deck.commander, qty: 1 }] };
  const groups = [commanderGroup, ...groupCards(deck.cards, groupBy, sortBy)];

  // "C" asks the API for colorless cards
  let colors = deck.commander.color_identity.join("");
  if (!colors) {
    colors = "C";
  }

  useEffect(() => {
    if (!message) {
      return;
    }
    const timer = setTimeout(() => setMessage(null), 5000);
    return () => clearTimeout(timer);
  }, [message]);

  // The changes go one by one: two quick clicks must not overwrite each other
  function changeDeck(text: string, method: string, path: string, body?: object) {
    queue.current = queue.current.then(async () => {
      try {
        onChange(await api<Deck>(method, `/decks/${deck.id}${path}`, body));
        setMessage({ text, isError: false });
      } catch (e) {
        setMessage({ text: getErrorText(e, { 400: t("cardRejected") }), isError: true });
      }
    });
  }

  function getQty(card: Card) {
    const inDeck = deck.cards.find((c) => c.id === card.id);
    if (inDeck) {
      return inDeck.qty;
    }
    return 0;
  }

  function addCard(card: Card, qty: number) {
    if (card.id === deck.commander.id) {
      setMessage({ text: t("isCommander", { name: card.name }), isError: true });
      return;
    }
    if (getQty(card) > 0 && !canRepeat(card)) {
      setMessage({ text: t("onlyOne", { name: card.name }), isError: true });
      return;
    }
    if (deck.total_cards + qty > DECK_SIZE) {
      setMessage({ text: t("deckFull", { count: deck.total_cards, size: DECK_SIZE }), isError: true });
      return;
    }
    changeDeck(t("added", { name: card.name }), "POST", "/cards", { card_id: card.id, qty });
  }

  function removeCard(card: Card) {
    changeDeck(t("removed", { name: card.name }), "DELETE", `/cards/${card.id}`);
    setPreview(deck.commander);
  }

  function changeQty(card: DeckCard, qty: number) {
    if (qty === 0) {
      removeCard(card);
      return;
    }
    changeDeck(t("newQty", { name: card.name, qty }), "PUT", `/cards/${card.id}`, { qty });
  }

  function openSearch(newQuery: string) {
    setQuery(newQuery);
    setPanel("search");
  }

  function togglePanel(name: string) {
    if (panel === name) {
      setPanel("");
    } else {
      setPanel(name);
    }
  }

  // What can be done with a card in the search and in the recommendations
  function renderActions(card: Card) {
    const qty = getQty(card);
    if (card.id === deck.commander.id) {
      return <span className="in-deck">{t("commander")}</span>;
    }
    if (canRepeat(card)) {
      return (
        <span className="add-many">
          {qty > 0 && <span className="in-deck">{t("countInDeck", { count: qty })}</span>}
          <button type="button" disabled={isFull} onClick={() => addCard(card, 1)}>+1</button>
          <button type="button" disabled={isFull} onClick={() => addCard(card, 10)}>+10</button>
        </span>
      );
    }
    if (qty > 0) {
      return <span className="in-deck">{t("inDeck")}</span>;
    }
    return <button type="button" disabled={isFull} onClick={() => addCard(card, 1)}>{t("add")}</button>;
  }

  function renderQty(card: DeckCard) {
    if (!canRepeat(card)) {
      return <span className="qty">{card.qty}</span>;
    }
    return (
      <span className="qty stepper">
        <button type="button" aria-label={t("oneLess", { name: card.name })} onClick={() => changeQty(card, card.qty - 1)}>−</button>
        {card.qty}
        <button type="button" aria-label={t("oneMore", { name: card.name })} disabled={isFull} onClick={() => changeQty(card, card.qty + 1)}>+</button>
      </span>
    );
  }

  // The commander can't be taken out of the deck
  function renderRemove(card: DeckCard) {
    if (card.id === deck.commander.id) {
      return <span className="no-remove" />;
    }
    return <button type="button" className="remove" aria-label={t("remove", { name: card.name })} onClick={() => removeCard(card)}>×</button>;
  }

  let bodyClass = "editor-body";
  if (panel) {
    bodyClass = "editor-body with-panel";
  }
  let messageClass = "toast";
  if (message?.isError) {
    messageClass = "toast notice-error";
  }

  return (
    <div className="editor">
      <DeckHeader deck={deck} onChange={onChange} />

      <div className="toolbar">
        <CardPicker label={t("addCard")} placeholder={t("addCardExample")} colors={colors} onPick={(card) => addCard(card, 1)} onSeeAll={openSearch} />
        <button type="button" className="quiet" aria-expanded={panel === "search"} onClick={() => togglePanel("search")}>
          {panel !== "search" && t("searchCards")}
          {panel === "search" && t("closeSearch")}
        </button>
        <button type="button" className="quiet" aria-expanded={panel === "recommendations"} onClick={() => togglePanel("recommendations")}>
          {panel !== "recommendations" && t("recommendations")}
          {panel === "recommendations" && t("closeRecommendations")}
        </button>
        <span className="toolbar-space" />
        <div className="segmented">
          <button type="button" aria-pressed={view === "list"} onClick={() => setView("list")}>{t("list")}</button>
          <button type="button" aria-pressed={view === "images"} onClick={() => setView("images")}>{t("images")}</button>
        </div>
        <label>
          {t("groupBy")}
          <select value={groupBy} onChange={(e) => setGroupBy(e.target.value as GroupBy)}>
            <option value="type">{t("type")}</option>
            <option value="cmc">{t("manaValue")}</option>
            <option value="color">{t("color")}</option>
          </select>
        </label>
        <label>
          {t("sortBy")}
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value as SortBy)}>
            <option value="name">{t("name")}</option>
            <option value="cmc">{t("manaValue")}</option>
            <option value="price">{t("price")}</option>
          </select>
        </label>
      </div>

      <div className={bodyClass}>
        <aside className="preview">
          <img className="card" src={preview.image_normal} alt={preview.name} />
          <p className="muted">{formatPrice(preview)}</p>
        </aside>

        <section className="deck-cards" aria-label={t("cardsInDeck")}>
          {view === "list" && (
            <div className="deck-columns">
              {groups.map((group) => (
                <div key={getGroupTitle(group)} className="deck-group">
                  <h2>
                    {getGroupTitle(group)} <span className="muted">{countCards(group.cards)}</span>
                  </h2>
                  <ul>
                    {group.cards.map((card) => (
                      <li key={card.id} className="deck-line" onMouseEnter={() => setPreview(card)} onFocus={() => setPreview(card)}>
                        {renderQty(card)}
                        <button type="button" className="deck-card-name" onClick={() => setOpenCard(card)}>{card.name}</button>
                        <span className="cost">
                          <ManaText text={card.mana_cost.split(" // ")[0]} />
                        </span>
                        <span className="price">{formatPrice(card)}</span>
                        {renderRemove(card)}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}

          {view === "images" &&
            groups.map((group) => (
              <div key={getGroupTitle(group)}>
                <h2>
                  {getGroupTitle(group)} <span className="muted">{countCards(group.cards)}</span>
                </h2>
                <div className="grid">
                  {group.cards.map((card) => (
                    <figure key={card.id}>
                      <button type="button" className="card-button" aria-label={t("seeCard", { name: card.name })} onClick={() => setOpenCard(card)} onMouseEnter={() => setPreview(card)}>
                        <img className="card" src={card.image_normal} alt={card.name} loading="lazy" />
                      </button>
                      <figcaption>
                        {renderQty(card)}
                        <span className="price">{formatPrice(card)}</span>
                        {renderRemove(card)}
                      </figcaption>
                    </figure>
                  ))}
                </div>
              </div>
            ))}

          {deck.cards.length === 0 && (
            <div className="empty">
              <h2>{t("emptyDeck")}</h2>
              <p className="muted">{t("emptyDeckHelp", { name: deck.commander.name })}</p>
              <div className="actions">
                <button type="button" onClick={() => setPanel("recommendations")}>{t("seeRecommendations")}</button>
                <button type="button" className="quiet" onClick={() => setPanel("search")}>{t("searchCards")}</button>
              </div>
            </div>
          )}

          {deck.cards.length > 0 && <DeckStats commander={deck.commander} cards={deck.cards} />}
        </section>

        {panel === "search" && (
          <aside className="side-panel" aria-label={t("searchCards")}>
            <CardSearch query={query} onSearch={setQuery} colors={colors} actions={renderActions} />
          </aside>
        )}
        {panel === "recommendations" && (
          <aside className="side-panel" aria-label={t("recommendations")}>
            <Recommendations deck={deck} colors={colors} actions={renderActions} />
          </aside>
        )}
      </div>

      {openCard && (
        <CardDialog
          key={openCard.id}
          card={openCard}
          onClose={() => setOpenCard(null)}
          related={<GoesWith card={openCard} colors={colors} actions={renderActions} onOpen={setOpenCard} />}
        >
          {renderActions(openCard)}
        </CardDialog>
      )}
      {message && (
        <div className={messageClass} role="status">
          <p>{message.text}</p>
          <button type="button" className="link" onClick={() => setMessage(null)}>{t("dismiss")}</button>
        </div>
      )}
    </div>
  );
}

function DeckHeader({ deck, onChange }: { deck: Deck; onChange: (deck: Deck) => void }) {
  const navigate = useNavigate();
  const [isRenaming, setIsRenaming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [name, setName] = useState(deck.name);
  const [error, setError] = useState("");

  let spells = 0;
  let totalCmc = 0;
  for (const card of deck.cards) {
    if (!isLand(card)) {
      spells += card.qty;
      totalCmc += card.cmc * card.qty;
    }
  }
  const lands = countCards(deck.cards) - spells;
  let averageCmc = "—";
  if (spells > 0) {
    averageCmc = formatNumber(Number((totalCmc / spells).toFixed(2)));
  }

  // The full card, with its artist, is always next to the list
  let art = "none";
  if (deck.commander.image_normal) {
    art = `url(${deck.commander.image_normal.replace("/normal/", "/art_crop/")})`;
  }

  function startRenaming() {
    setName(deck.name);
    setError("");
    setIsRenaming(true);
  }

  async function rename(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setError(t("nameNeeded"));
      return;
    }
    try {
      onChange(await api<Deck>("PUT", `/decks/${deck.id}`, { name: name.trim() }));
      setIsRenaming(false);
    } catch (e) {
      setError(getErrorText(e, { 409: t("nameUsed") }));
    }
  }

  async function deleteDeck() {
    try {
      await api("DELETE", `/decks/${deck.id}`);
      navigate("/decks");
    } catch (e) {
      setError(getErrorText(e));
    }
  }

  return (
    <header className="deck-header">
      <div className="deck-art" style={{ backgroundImage: art }} />
      <div className="deck-title">
        {!isRenaming && <h1>{deck.name}</h1>}
        {isRenaming && (
          <form className="rename" onSubmit={rename}>
            <input aria-label={t("deckName")} maxLength={60} value={name} onChange={(e) => setName(e.target.value)} autoFocus />
            <button type="submit">{t("save")}</button>
            <button type="button" className="quiet" onClick={() => setIsRenaming(false)}>{t("cancel")}</button>
            {error && <p className="field-error" role="alert">{error}</p>}
          </form>
        )}
        <p>{deck.commander.name}</p>
        <dl>
          <div>
            <dt>{t("cards")}</dt>
            <dd>{deck.total_cards}/{DECK_SIZE}</dd>
          </div>
          <div>
            <dt>{t("lands")}</dt>
            <dd>{lands}</dd>
          </div>
          <div>
            <dt>{t("averageManaValue")}</dt>
            <dd>{averageCmc}</dd>
          </div>
          <div>
            <dt>{t("price")}</dt>
            <dd>{formatMoney(getDeckPrice(deck))}</dd>
          </div>
        </dl>
      </div>
      <div className="actions">
        <button type="button" className="quiet" onClick={startRenaming}>{t("rename")}</button>
        <button type="button" className="quiet" onClick={() => setIsDeleting(true)}>{t("delete")}</button>
      </div>
      <ColorBar deck={deck} />
      {isDeleting && (
        <Dialog label={t("deleteDeck")} onClose={() => setIsDeleting(false)}>
          <h2>{t("deleteQuestion", { name: deck.name })}</h2>
          <p className="muted">{t("deleteWarning", { count: deck.total_cards })}</p>
          {error && <Notice isError>{error}</Notice>}
          <div className="actions">
            <button type="button" className="danger" onClick={deleteDeck}>{t("deleteDeck")}</button>
            <button type="button" className="quiet" onClick={() => setIsDeleting(false)}>{t("keepIt")}</button>
          </div>
        </Dialog>
      )}
    </header>
  );
}
