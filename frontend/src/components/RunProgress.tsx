import { useEffect, useState } from "react";
import { watch } from "../api";
import { getErrorText } from "../errors";
import { formatNumber, t } from "../settings";
import Notice from "./Notice";

interface RunEvent {
  status: string;
  fetched: number;
  stored: number;
  total: number; // 0 when the ETL doesn't know it yet
  errors: string[];
  finished: boolean;
}

export function formatSeconds(seconds: number) {
  if (seconds < 60) {
    return `${seconds} s`;
  }
  return `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

interface Props {
  runId: string;
  startedAt: string;
  onEnd: () => void;
}

// What a running ETL has done so far. The ingestion service sends each change (WatchRun) and the API passes it on
export default function RunProgress({ runId, startedAt, onEnd }: Props) {
  const [event, setEvent] = useState<RunEvent | null>(null);
  const [now, setNow] = useState(Date.now());
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false;
    const controller = new AbortController();
    setError("");
    watch<RunEvent>(`/etl/runs/${runId}/watch`, (data) => setEvent(data), controller.signal)
      .then(() => {
        if (!ignore) {
          onEnd();
        }
      })
      .catch((e) => {
        if (!ignore) {
          setError(getErrorText(e));
        }
      });
    return () => {
      ignore = true;
      controller.abort();
    };
    // onEnd is not here on purpose: a new one must not start watching again
  }, [runId, attempt]);

  // The clock goes on even when nothing changes
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const seconds = Math.max(0, Math.round((now - Date.parse(startedAt)) / 1000));
  let done = 0;
  let total = 0;
  if (event) {
    done = event.stored + event.errors.length;
    total = event.total;
  }

  return (
    <div className="run-progress" role="status">
      <p>
        <strong>{t("statusRunning")}</strong> {t("runningFor", { time: formatSeconds(seconds) })}
      </p>
      {total > 0 && (
        <>
          <progress max={total} value={done} aria-label={t("progress")} />
          <span>{t("progressOf", { done: formatNumber(done), total: formatNumber(total) })}</span>
        </>
      )}
      {total === 0 && <progress aria-label={t("progress")} />}
      {event && (
        <p className="muted">
          {t("progressRead", { count: formatNumber(event.fetched) })} · {t("progressSaved", { count: formatNumber(event.stored) })}
          {event.errors.length > 0 && <> · {t("progressErrors", { count: formatNumber(event.errors.length) })}</>}
        </p>
      )}
      {event && event.errors.length > 0 && <p className="run-errors">{event.errors[event.errors.length - 1]}</p>}
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
    </div>
  );
}
