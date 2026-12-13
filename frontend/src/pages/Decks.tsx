import { useEffect, useState } from "react";
import { api } from "../api";
import { IdentityStrip } from "../components/Mana";
import Notice from "../components/Notice";
import { DECK_SIZE, type DeckSummary } from "../data";
import { getErrorText } from "../errors";
import { t } from "../settings";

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
    <section>
      <h1>{t("yourDecks")}</h1>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!decks && !error && <p className="muted">{t("loadingDecks")}</p>}
      {decks?.length === 0 && <p className="muted">{t("noDecks")}</p>}
      <div className="grid deck-grid">
        {decks?.map((deck) => (
          <div key={deck.id} className="deck-tile">
            <img className="card" src={deck.image} alt="" loading="lazy" />
            <IdentityStrip colors={deck.color_identity} />
            <strong>{deck.name}</strong>
            <span className="muted">{deck.commander}</span>
            <span className="muted">
              {t("cardCount", { count: deck.total_cards, size: DECK_SIZE })}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
