import { Link, useSearchParams } from "react-router";
import CardSearch from "../components/CardSearch";
import { canBeCommander, type Card } from "../data";
import { t } from "../settings";

export default function Library() {
  // The search is in the address, so it can be shared and the back button works
  const [params, setParams] = useSearchParams();
  let query = params.get("q");
  if (!query) {
    query = "";
  }

  function search(newQuery: string) {
    if (newQuery) {
      setParams({ q: newQuery });
    } else {
      setParams({});
    }
  }

  function renderActions(card: Card) {
    if (!canBeCommander(card)) {
      return null;
    }
    return <Link to={`/decks?commander=${card.id}`}>{t("buildDeck")}</Link>;
  }

  return (
    <>
      <h1>{t("cards")}</h1>
      <CardSearch query={query} onSearch={search} actions={renderActions} />
    </>
  );
}
