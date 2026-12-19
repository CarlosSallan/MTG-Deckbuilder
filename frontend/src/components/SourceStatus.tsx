import { useEffect, useState } from "react";
import { api } from "../api";
import { getErrorText } from "../errors";
import { formatDateTime, t } from "../settings";
import type { TextKey } from "../texts";
import Notice from "./Notice";

interface Source {
  status: string;
  last_success: string | null;
  last_error: string | null;
}

interface Health {
  status: string;
  database: string;
  ingestion: string;
  sources: Record<string, Source>;
}

const STATUS: Record<string, TextKey> = {
  ok: "statusOk",
  partial: "statusPartial",
  failed: "statusFailed",
  down: "statusDown",
  "not configured": "statusNotConfigured",
  "never run": "neverRun",
};

const SOURCE_NAMES: Record<string, string> = { scryfall: "Scryfall", edhrec: "EDHREC" };

function StatusText({ status }: { status: string }) {
  let text = status;
  if (STATUS[status]) {
    text = t(STATUS[status]);
  }
  return <span className="run-status" data-status={status}>{text}</span>;
}

// The same as GET /health: the database, the ingestion service and the last load of each source
export default function SourceStatus() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false;
    setError("");
    api<Health>("GET", "/health")
      .then((data) => {
        if (!ignore) {
          setHealth(data);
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
  }, [attempt]);

  return (
    <section>
      <div className="admin-title">
        <h2>{t("platformStatus")}</h2>
        <button type="button" className="quiet" onClick={() => setAttempt(attempt + 1)}>{t("refresh")}</button>
      </div>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!health && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {health && (
        <dl className="status-list">
          <div>
            <dt>{t("database")}</dt>
            <dd>
              <StatusText status={health.database} />
            </dd>
          </div>
          <div>
            <dt>{t("ingestionService")}</dt>
            <dd>
              <StatusText status={health.ingestion} />
            </dd>
          </div>
          {Object.entries(health.sources).map(([name, source]) => (
            <div key={name}>
              <dt>{t("lastLoad", { source: SOURCE_NAMES[name] })}</dt>
              <dd>
                <StatusText status={source.status} />
                {source.last_success && (
                  <span className="muted">{t("lastSuccess", { date: formatDateTime(source.last_success) })}</span>
                )}
                {source.last_error && <span className="run-errors">{source.last_error}</span>}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
