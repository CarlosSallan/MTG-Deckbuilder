import { Navigate } from "react-router";
import { getRole } from "../api";
import EtlHistory from "../components/EtlHistory";
import SourceStatus from "../components/SourceStatus";
import StoredData from "../components/StoredData";
import UsageStats from "../components/UsageStats";
import UserList from "../components/UserList";
import { t } from "../settings";

// The API also checks the role in every call
export default function Admin() {
  if (getRole() !== "admin") {
    return <Navigate to="/decks" replace />;
  }
  return (
    <div className="admin">
      <h1>{t("admin")}</h1>
      <SourceStatus />
      <EtlHistory source="scryfall" title="Scryfall" help={t("scryfallHelp")} canRun />
      <EtlHistory source="edhrec" title="EDHREC" help={t("edhrecHelp")} canRun />
      <EtlHistory source="edhrec_on_demand" title={t("onDemand")} help={t("onDemandHelp")} />
      <StoredData />
      <UsageStats />
      <UserList />
    </div>
  );
}
