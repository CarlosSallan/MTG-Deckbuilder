import { useEffect, useState } from "react";
import { api } from "../api";
import { getErrorText } from "../errors";
import { formatDay, formatNumber, formatPercent, t } from "../settings";
import type { TextKey } from "../texts";
import Dialog from "./Dialog";
import Notice from "./Notice";

interface Collection {
  name: string;
  documents: number;
  size: number; // bytes, with the indexes
  oldest: string | null;
  newest: string | null;
}

interface StoredResult {
  data: { collections: Collection[]; used: number; limit: number };
}

interface OldRecs {
  days: number;
  old: number;
  total: number;
}

const NAMES: Record<string, TextKey> = {
  cards: "dataCards",
  price_snapshots: "dataPrices",
  commanders: "dataRanking",
  commander_recs: "dataCommanderRecs",
  card_recs: "dataCardRecs",
  decks: "dataDecks",
  users: "dataUsers",
  etl_runs: "dataRuns",
  usage: "dataUsage",
};

const DAY_OPTIONS = [3, 7, 14, 30, 90];

function formatSize(bytes: number) {
  const megabytes = Math.round((bytes / 1024 / 1024) * 10) / 10;
  return `${formatNumber(megabytes)} MB`;
}

function formatDates(collection: Collection) {
  if (!collection.oldest || !collection.newest) {
    return "—";
  }
  return `${formatDay(collection.oldest)} – ${formatDay(collection.newest)}`;
}

// What there is in the database and how much of the free plan it uses.
// The card recommendations are only saved when someone asks for them, so the old ones can go
export default function StoredData() {
  const [stored, setStored] = useState<StoredResult | null>(null);
  const [days, setDays] = useState(30);
  const [oldRecs, setOldRecs] = useState<OldRecs | null>(null);
  const [isAsking, setIsAsking] = useState(false);
  const [deleted, setDeleted] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false; // a slow answer must not replace a newer one
    setError("");
    api<StoredResult>("GET", "/admin/data")
      .then((data) => {
        if (!ignore) {
          setStored(data);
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

  // How many would go, before deleting them
  useEffect(() => {
    let ignore = false;
    setOldRecs(null);
    api<OldRecs>("GET", `/admin/card-recs/old?days=${days}`)
      .then((data) => {
        if (!ignore) {
          setOldRecs(data);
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
  }, [days, attempt]);

  async function deleteOld() {
    setIsAsking(false);
    setError("");
    try {
      const result = await api<{ deleted: number }>("DELETE", `/admin/card-recs/old?days=${days}`);
      setDeleted(result.deleted);
      setAttempt(attempt + 1);
    } catch (e) {
      setError(getErrorText(e));
    }
  }

  return (
    <section>
      <div className="admin-title">
        <h2>{t("storedData")}</h2>
        <button type="button" className="quiet" onClick={() => setAttempt(attempt + 1)}>{t("refresh")}</button>
      </div>
      {error && (
        <Notice isError onRetry={() => setAttempt(attempt + 1)}>
          {error}
        </Notice>
      )}
      {!stored && !error && <p className="muted" role="status">{t("loadingData")}</p>}
      {stored && (
        <>
          <p>
            {t("freePlanUse", {
              used: formatSize(stored.data.used),
              limit: formatSize(stored.data.limit),
              percent: formatPercent(stored.data.used / stored.data.limit),
            })}
          </p>
          <div className="storage-bar">
            <span style={{ width: `${Math.min(100, (stored.data.used / stored.data.limit) * 100)}%` }} />
          </div>
          <p className="muted">{t("freePlanHelp")}</p>
          <div className="table-box">
            <table className="admin-table">
              <thead>
                <tr>
                  <th scope="col">{t("dataWhat")}</th>
                  <th scope="col" className="number">{t("documents")}</th>
                  <th scope="col" className="number">{t("size")}</th>
                  <th scope="col">{t("dataDates")}</th>
                </tr>
              </thead>
              <tbody>
                {stored.data.collections.map((collection) => (
                  <tr key={collection.name}>
                    <td>
                      {t(NAMES[collection.name])} <code className="muted">{collection.name}</code>
                    </td>
                    <td className="number">{formatNumber(collection.documents)}</td>
                    <td className="number">{formatSize(collection.size)}</td>
                    <td>{formatDates(collection)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h3>{t("oldCardRecs")}</h3>
      <p className="muted">{t("oldCardRecsHelp")}</p>
      <div className="cleanup">
        <label>
          {t("olderThan")}{" "}
          <select
            value={days}
            onChange={(e) => {
              setDays(Number(e.target.value));
              setDeleted(null);
            }}
          >
            {DAY_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {t("dayCount", { count: value })}
              </option>
            ))}
          </select>
        </label>
        {oldRecs && <span>{t("wouldDelete", { count: formatNumber(oldRecs.old), total: formatNumber(oldRecs.total) })}</span>}
        <button type="button" className="danger" disabled={!oldRecs || oldRecs.old === 0} onClick={() => setIsAsking(true)}>
          {t("deleteOld")}
        </button>
      </div>
      {deleted !== null && <p role="status">{t("deletedRecs", { count: formatNumber(deleted) })}</p>}
      {isAsking && oldRecs && (
        <Dialog label={t("deleteOld")} onClose={() => setIsAsking(false)}>
          <h2>{t("deleteRecsQuestion", { count: formatNumber(oldRecs.old), days })}</h2>
          <p className="muted">{t("deleteRecsWarning")}</p>
          <div className="actions">
            <button type="button" className="danger" onClick={deleteOld}>{t("deleteOld")}</button>
            <button type="button" className="quiet" onClick={() => setIsAsking(false)}>{t("keepThem")}</button>
          </div>
        </Dialog>
      )}
    </section>
  );
}
