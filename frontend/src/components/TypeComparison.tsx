import type { Analysis } from "../data";
import { formatDate, t } from "../settings";

// Cards of each type in the deck and in the average deck of EDHREC
export default function TypeComparison({ analysis }: { analysis: Analysis }) {
  const { sources, missing, pending } = analysis.meta;
  const isMissing = missing.includes("edhrec");
  const types = analysis.data.types.filter((row) => row.deck > 0 || Number(row.average) > 0);
  const highest = Math.max(1, ...types.map((row) => Math.max(row.deck, Number(row.average))));
  const edhrec = sources.find((source) => source.source === "edhrec");

  return (
    <section>
      <h2>{t("averageDeck")}</h2>
      {isMissing && pending > 0 && <p className="muted" role="status">{t("askingCommander")}</p>}
      {isMissing && pending === 0 && <p className="muted" role="status">{t("noRecommendations")}</p>}
      {edhrec?.updated_at && <p className="muted">{t("averageDeckHelp", { date: formatDate(edhrec.updated_at) })}</p>}
      <table className="comparison">
        <thead>
          <tr>
            <th scope="col">{t("type")}</th>
            <td />
            <th scope="col">{t("yourDeck")}</th>
            <th scope="col">{t("average")}</th>
          </tr>
        </thead>
        <tbody>
          {types.map((row) => (
            <tr key={row.type}>
              <th scope="row">{t(row.type)}</th>
              <td className="comparison-bars">
                <span className="average-bar" style={{ width: `${(Number(row.average) / highest) * 100}%` }} />
                <span className="deck-bar" style={{ width: `${(row.deck / highest) * 100}%` }} />
              </td>
              <td>{row.deck}</td>
              <td>
                {row.average !== null && row.average}
                {row.average === null && "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
