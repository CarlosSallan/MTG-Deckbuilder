import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api";
import CardDialog from "../components/CardDialog";
import { ManaText } from "../components/Mana";
import Notice from "../components/Notice";
import { COLORS, type Commander } from "../data";
import { getErrorText } from "../errors";
import { formatDate, formatNumber, t } from "../settings";

export default function Explorer() {
  const [colors, setColors] = useState<string[]>([]);
  const [commanders, setCommanders] = useState<Commander[] | null>(null);
  const [date, setDate] = useState("");
  const [error, setError] = useState("");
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

  function toggleColor(color: string) {
    if (colors.includes(color)) {
      setColors(colors.filter((c) => c !== color));
    } else {
      setColors([...colors, color]);
    }
  }

  return (
    <>
      <h1>{t("mostPlayed")}</h1>
      <p className="muted">
        {t("mostPlayedSource")} {date && t("updatedOn", { date: formatDate(date) })}
      </p>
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
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!commanders && !error && <p className="muted">{t("loadingRanking")}</p>}
      {commanders?.length === 0 && <Notice>{t("noCommanders")}</Notice>}
      <div className="grid">
        {commanders?.map((c) => (
          <figure key={c.id}>
            <button type="button" className="card-button" aria-label={t("seeCard", { name: c.name })} onClick={() => setOpenCard(c)}>
              <img className="card" src={c.image_normal} alt={c.name} loading="lazy" />
            </button>
            <figcaption>
              <span>
                <strong>{c.rank}</strong> · {t("deckCount", { count: formatNumber(c.num_decks) })}
              </span>
              <Link to={`/decks?commander=${c.id}`}>{t("buildDeck")}</Link>
            </figcaption>
          </figure>
        ))}
      </div>
      {openCard && (
        <CardDialog card={openCard} onClose={() => setOpenCard(null)}>
          <Link className="button" to={`/decks?commander=${openCard.id}`}>{t("buildDeck")}</Link>
        </CardDialog>
      )}
    </>
  );
}
