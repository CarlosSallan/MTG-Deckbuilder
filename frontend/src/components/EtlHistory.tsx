import { useEffect, useState } from "react";
import { api, wait } from "../api";
import { getErrorText } from "../errors";
import { formatDateTime, formatNumber, t } from "../settings";
import type { TextKey } from "../texts";
import Notice from "./Notice";

const PAGE_SIZE = 5;

interface Run {
  id: string;
  status: "running" | "ok" | "partial" | "failed";
  started_at: string;
  finished_at: string | null;
  stored: number;
  errors: string[];
}

interface History {
  total: number;
  runs: Run[];
}

const STATUS: Record<Run["status"], TextKey> = {
  running: "statusRunning",
  ok: "statusOk",
  partial: "statusPartial",
  failed: "statusFailed",
};

function getDuration(run: Run) {
  if (!run.finished_at) {
    return "—";
  }
  const seconds = Math.round((Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000);
  if (seconds < 60) {
    return `${seconds} s`;
  }
  return `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

interface Props {
  source: string;
  title: string;
  help: string;
  canRun?: boolean;
}

// Runs of one ETL, with the button to start it
export default function EtlHistory({ source, title, help, canRun }: Props) {
  const [history, setHistory] = useState<History | null>(null);
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState("");

  const isRunning = history?.runs.some((run) => run.status === "running");

  useEffect(() => {
    let ignore = false;

    // While it is running we come back to see when it ends
    async function load() {
      try {
        while (!ignore) {
          const data = await api<History>("GET", `/etl/${source}/history?page=${page}&limit=${PAGE_SIZE}`);
          if (ignore) {
            return;
          }
          setHistory(data);
          if (!data.runs.some((run) => run.status === "running")) {
            return;
          }
          await wait(3000);
        }
      } catch (e) {
        if (!ignore) {
          setError(getErrorText(e));
        }
      }
    }

    load();
    return () => {
      ignore = true;
    };
  }, [source, page, attempt]);

  function reload() {
    setError("");
    setAttempt(attempt + 1);
  }

  async function start() {
    setIsStarting(true);
    setError("");
    try {
      await api("POST", `/etl/${source}/run`);
    } catch (e) {
      setError(getErrorText(e, { 409: t("alreadyRunning") }));
    }
    setIsStarting(false);
    setPage(1);
    setAttempt(attempt + 1);
  }

  return (
    <section>
      <div className="admin-title">
        <h2>{title}</h2>
        {canRun && (
          <button type="button" disabled={isStarting || isRunning} onClick={start}>
            {isRunning && t("statusRunning")}
            {!isRunning && t("runNow")}
          </button>
        )}
      </div>
      <p className="muted">{help}</p>
      {error && (
        <Notice isError onRetry={reload}>
          {error}
        </Notice>
      )}
      {!history && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {history?.total === 0 && <p className="muted">{t("neverRun")}</p>}
      {history && history.total > 0 && (
        <div className="table-box">
          <table className="admin-table">
            <thead>
              <tr>
                <th scope="col">{t("status")}</th>
                <th scope="col">{t("startedAt")}</th>
                <th scope="col">{t("duration")}</th>
                <th scope="col">{t("stored")}</th>
                <th scope="col">{t("errors")}</th>
              </tr>
            </thead>
            <tbody>
              {history.runs.map((run) => (
                <tr key={run.id}>
                  <td className="run-status" data-status={run.status}>{t(STATUS[run.status])}</td>
                  <td>{formatDateTime(run.started_at)}</td>
                  <td>{getDuration(run)}</td>
                  <td>{formatNumber(run.stored)}</td>
                  <td className="run-errors">
                    {run.errors.length === 0 && "—"}
                    {run.errors.slice(0, 3).join(" · ")}
                    {run.errors.length > 3 && <> {t("andMore", { count: run.errors.length - 3 })}</>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {history && history.total > PAGE_SIZE && (
        <div className="pages">
          <button type="button" className="quiet" disabled={page === 1} onClick={() => setPage(page - 1)}>
            {t("previous")}
          </button>
          <button type="button" className="quiet" disabled={page * PAGE_SIZE >= history.total} onClick={() => setPage(page + 1)}>
            {t("next")}
          </button>
        </div>
      )}
    </section>
  );
}
