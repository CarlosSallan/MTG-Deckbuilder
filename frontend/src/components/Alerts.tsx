import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api";
import type { Alert, AlertResult } from "../data";
import { getErrorText } from "../errors";
import { formatDay, formatMoney, formatPercent, getCurrency, t } from "../settings";
import Notice from "./Notice";

const DAYS = 7;
const THRESHOLDS = [5, 10, 20, 50];

function getTitle(alert: Alert) {
  if (alert.type === "banned") {
    return t("alertBanned");
  }
  // The word already says up or down, so no sign
  const percent = formatPercent(Math.abs(Number(alert.change_percent)) / 100, false, 1);
  if (alert.type === "price_up") {
    return t("alertUp", { percent });
  }
  return t("alertDown", { percent });
}

// Cards of the user's decks that were banned, or whose price changed a lot this week
export default function Alerts() {
  const currency = getCurrency();
  const [threshold, setThreshold] = useState(10);
  const [result, setResult] = useState<AlertResult | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    setError("");
    api<AlertResult>("GET", `/analytics/alerts?days=${DAYS}&threshold=${threshold}&currency=${currency}`)
      .then((data) => {
        if (!ignore) {
          setResult(data);
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e));
        }
      });
    return () => {
      ignore = true;
    };
  }, [threshold, currency, attempt]);

  return (
    <section className="alerts" aria-label={t("alerts")}>
      <div className="admin-title">
        <h2>{t("alerts")}</h2>
        <label>
          {t("alertFrom")}{" "}
          <select value={threshold} onChange={(e) => setThreshold(Number(e.target.value))}>
            {THRESHOLDS.map((value) => (
              <option key={value} value={value}>
                {formatPercent(value / 100)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!result && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {result && result.meta.compared_from && (
        <p className="muted">{t("alertsHelp", { date: formatDay(result.meta.compared_from) })}</p>
      )}
      {result && result.data.length === 0 && (
        <p>{t("noAlerts", { percent: formatPercent(threshold / 100), days: DAYS })}</p>
      )}
      {result && result.data.length > 0 && (
        <ul>
          {result.data.map((alert) => (
            <li key={alert.card.id} className="alert" data-type={alert.type}>
              <span className="alert-title">{getTitle(alert)}</span>
              <strong>{alert.card.name}</strong>
              {alert.type !== "banned" && (
                <span>
                  {formatMoney(Number(alert.old_price))} → {formatMoney(Number(alert.new_price))}
                </span>
              )}
              <span className="muted">
                {t("inDecksNamed")}{" "}
                {alert.decks.map((deck, i) => (
                  <span key={deck.id}>
                    {i > 0 && ", "}
                    <Link to={`/decks/${deck.id}`}>{deck.name}</Link>
                  </span>
                ))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
