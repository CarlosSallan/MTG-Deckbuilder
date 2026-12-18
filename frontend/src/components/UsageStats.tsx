import { useEffect, useState } from "react";
import { api } from "../api";
import type { Usage, UsageRow } from "../data";
import { getErrorText } from "../errors";
import { formatDay, formatNumber, formatPercent, t } from "../settings";
import Notice from "./Notice";

// How many days back each option goes. "all" has no limit
const PERIODS: Record<string, number> = { today: 0, week: 6, month: 29 };

function getFrom(period: string) {
  if (!(period in PERIODS)) {
    return "";
  }
  const day = new Date(Date.now() - PERIODS[period] * 24 * 3600 * 1000);
  return day.toISOString().slice(0, 10); // the API counts the days in UTC
}

function formatMs(value: number) {
  return `${formatNumber(value)} ms`;
}

// The columns that every table shares
function Numbers({ row }: { row: UsageRow }) {
  return (
    <>
      <td className="number">{formatNumber(row.requests)}</td>
      <td className="number">{formatNumber(row.client_errors)}</td>
      <td className="number">{formatNumber(row.server_errors)}</td>
      <td className="number">{formatPercent(row.error_rate, false, 1)}</td>
      <td className="number">{formatMs(row.median_ms)}</td>
      <td className="number">{formatMs(row.p95_ms)}</td>
    </>
  );
}

function NumberTitles() {
  return (
    <>
      <th scope="col" className="number">{t("requests")}</th>
      <th scope="col" className="number" title={t("clientErrorsHelp")}>4xx</th>
      <th scope="col" className="number" title={t("serverErrorsHelp")}>5xx</th>
      <th scope="col" className="number">{t("errorRate")}</th>
      <th scope="col" className="number">{t("median")}</th>
      <th scope="col" className="number">p95</th>
    </>
  );
}

// Requests to the API by route, by user and by day
export default function UsageStats() {
  const [period, setPeriod] = useState("week");
  const [usage, setUsage] = useState<Usage | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    setError("");
    api<Usage>("GET", `/admin/usage?limit=15&from=${getFrom(period)}`)
      .then((data) => {
        if (!ignore) {
          setUsage(data);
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
  }, [period, attempt]);

  const total = usage?.data.total;
  let mostRequests = 1;
  if (usage) {
    for (const day of usage.data.days) {
      mostRequests = Math.max(mostRequests, day.requests);
    }
  }

  return (
    <section>
      <div className="admin-title">
        <h2>{t("usage")}</h2>
        <div className="actions">
          <select aria-label={t("period")} value={period} onChange={(e) => setPeriod(e.target.value)}>
            <option value="today">{t("periodToday")}</option>
            <option value="week">{t("periodWeek")}</option>
            <option value="month">{t("periodMonth")}</option>
            <option value="all">{t("periodAll")}</option>
          </select>
          <button type="button" className="quiet" onClick={() => setAttempt(attempt + 1)}>{t("refresh")}</button>
        </div>
      </div>
      <p className="muted">{t("usageHelp")}</p>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!usage && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {usage && !total && <p>{t("noUsage")}</p>}
      {total && (
        <dl className="usage-total">
          <div>
            <dt>{t("requests")}</dt>
            <dd>{formatNumber(total.requests)}</dd>
          </div>
          <div>
            <dt>{t("errorRate")}</dt>
            <dd>{formatPercent(total.error_rate, false, 1)}</dd>
          </div>
          <div>
            <dt>{t("serverErrors")}</dt>
            <dd>{formatNumber(total.server_errors)}</dd>
          </div>
          <div>
            <dt>{t("median")}</dt>
            <dd>{formatMs(total.median_ms)}</dd>
          </div>
          <div>
            <dt>p95</dt>
            <dd>{formatMs(total.p95_ms)}</dd>
          </div>
        </dl>
      )}
      {total && (
        <>
          <h3>{t("byDay")}</h3>
          <div className="table-box">
            <table className="admin-table">
              <thead>
                <tr>
                  <th scope="col">{t("day")}</th>
                  <td />
                  <NumberTitles />
                </tr>
              </thead>
              <tbody>
                {usage.data.days.map((day) => (
                  <tr key={day.date}>
                    <td>{formatDay(day.date)}</td>
                    <td className="usage-bar-cell">
                      <span className="usage-bar" style={{ width: `${(day.requests / mostRequests) * 100}%` }} />
                    </td>
                    <Numbers row={day} />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>{t("byRoute")}</h3>
          <div className="table-box">
            <table className="admin-table">
              <thead>
                <tr>
                  <th scope="col">{t("route")}</th>
                  <NumberTitles />
                </tr>
              </thead>
              <tbody>
                {usage.data.routes.map((row) => (
                  <tr key={`${row.method} ${row.route}`}>
                    <td>
                      <code>{row.method} {row.route}</code>
                    </td>
                    <Numbers row={row} />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>{t("byUser")}</h3>
          <div className="table-box">
            <table className="admin-table">
              <thead>
                <tr>
                  <th scope="col">{t("userName")}</th>
                  <NumberTitles />
                </tr>
              </thead>
              <tbody>
                {usage.data.users.map((row) => (
                  <tr key={row.user_id}>
                    <td>
                      {row.username}
                      {!row.username && <span className="muted">{t("deletedUser")}</span>}
                    </td>
                    <Numbers row={row} />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
