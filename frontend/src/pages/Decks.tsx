import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api } from "../api";
import Alerts from "../components/Alerts";
import CardPicker from "../components/CardPicker";
import { IdentityStrip } from "../components/Mana";
import Notice from "../components/Notice";
import { DECK_SIZE, type Card, type Deck, type DeckSummary } from "../data";
import { getErrorText } from "../errors";
import { t } from "../settings";

const MAX_NAME = 60;

export default function Decks() {
  const [decks, setDecks] = useState<DeckSummary[] | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setError("");
    api<{ decks: DeckSummary[] }>("GET", "/decks")
      .then((data) => setDecks(data.decks))
      .catch((e) => setError(getErrorText(e)));
  }, [attempt]);

  return (
    <div className="decks-page">
      <section>
        <h1>{t("yourDecks")}</h1>
        {error && (
          <Notice isError onRetry={() => setAttempt(attempt + 1)}>
            {error}
          </Notice>
        )}
        {!decks && !error && <p className="muted">{t("loadingDecks")}</p>}
        {decks?.length === 0 && <p className="muted">{t("noDecks")}</p>}
        {decks && decks.length > 0 && <Alerts />}
        <div className="grid deck-grid">
          {decks?.map((deck) => (
            <Link key={deck.id} to={`/decks/${deck.id}`} className="deck-tile">
              <img className="card" src={deck.image} alt="" loading="lazy" />
              <IdentityStrip colors={deck.color_identity} />
              <strong>{deck.name}</strong>
              <span className="muted">{deck.commander}</span>
              <span className="muted">
                {t("cardCount", { count: deck.total_cards, size: DECK_SIZE })}
              </span>
            </Link>
          ))}
        </div>
      </section>
      <NewDeck />
    </div>
  );
}

function NewDeck() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  // The other pages link here with ?commander=id
  const preselected = params.get("commander");

  const [name, setName] = useState("");
  const [commander, setCommander] = useState<Card | null>(null);
  const [error, setError] = useState("");
  const [isSending, setIsSending] = useState(false);

  useEffect(() => {
    if (preselected) {
      api<Card>("GET", `/cards/${preselected}`)
        .then(setCommander)
        .catch((e) => setError(getErrorText(e, { 404: t("commanderNotFound") })));
    }
  }, [preselected]);

  async function createDeck(e: FormEvent) {
    e.preventDefault();
    if (!commander) {
      setError(t("commanderFirst"));
      return;
    }
    let deckName = name.trim();
    if (!deckName) {
      deckName = commander.name.slice(0, MAX_NAME);
    }

    setIsSending(true);
    try {
      const deck = await api<Deck>("POST", "/decks", { name: deckName, commander_id: commander.id });
      navigate(`/decks/${deck.id}`);
    } catch (e) {
      setError(
        getErrorText(e, {
          400: t("notACommander"),
          409: t("deckNameUsed", { name: deckName }),
        }),
      );
      setIsSending(false);
    }
  }

  function chooseCommander(card: Card | null) {
    setCommander(card);
    setError("");
  }

  return (
    <form className="panel new-deck" onSubmit={createDeck}>
      <h2>{t("newDeck")}</h2>
      {!commander && (
        <div className="field">
          <span>{t("commander")}</span>
          <CardPicker label={t("commander")} placeholder={t("commanderExample")} filter="is:commander" onPick={chooseCommander} />
          <small>
            {t("notSure")} <Link to="/explorer">{t("mostPlayedLink")}</Link>.
          </small>
        </div>
      )}
      {commander && (
        <div className="chosen">
          <img className="card" src={commander.image_normal} alt={commander.name} />
          <button type="button" className="link" onClick={() => chooseCommander(null)}>
            {t("chooseAnother")}
          </button>
        </div>
      )}
      <div className="field">
        <label htmlFor="deck-name">{t("deckName")}</label>
        <input id="deck-name" maxLength={MAX_NAME} value={name} onChange={(e) => setName(e.target.value)} />
        <small>{t("deckNameHint")}</small>
      </div>
      {error && <Notice isError>{error}</Notice>}
      <button type="submit" disabled={isSending}>{t("createDeck")}</button>
    </form>
  );
}
